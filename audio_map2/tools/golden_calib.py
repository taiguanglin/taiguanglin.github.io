#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""依人工 golden（2024-03-29／2024-03-30）學到的規則做毫秒級起點校準。

規則（`SKILL.md` §2，以 101 個 golden 邊界實測）：
    start = onset(答案文字第一個「唸出的」詞) − lead
    lead  = min(0.15, 0.5 × (onset − 前一個字的 onset))      # 前字貼得越近、lead 越小
    絕不晚於 onset；人名被 ASR 唸歪時，以「答案正文」定位後往回走到同一口氣的起點。

子命令（需 funasr 環境：`cd tool/sense_voice && .venv/bin/python …`）:
    learn    --month M --sessions S1,S2 [--cache DIR]
             用 golden session 的 batch_anchor 快取重算 start，與人工值比對（規則自我驗證）
    propose  --month M --session S [--full F] [--out P]
             對未 review 段：整場轉錄粗定位 → 雙解碼器短窗字級 onset → 套 lead，輸出候選
    apply    --month M --session S --proposals P [--skip i,j] [--set i=秒 ...] [--inplace]
             寫回 start（end 由 start 鏈反推）、label、confidence、status、notes；
             null 段（非 zero）只有 --set 才補時間；
             **不寫 `meta.lastPlayed`**（那是人工實聽的完成閘門）。
"""
import argparse
import json
import os
import re
import statistics
import sys
from difflib import SequenceMatcher
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'audio_map2' / 'tools'))

try:
    from pypinyin import lazy_pinyin, Style
except ImportError:                                                    # pragma: no cover
    lazy_pinyin = None

LEAD_MAX = 0.15     # golden 中位數 0.13s、p90 0.24s
LEAD_FRAC = 0.5     # 前字 onset 與首字 onset 間距的一半（前字貼近時 lead→0）
PAUSE = 0.45        # 字間停頓 ≥ 此值視為換氣邊界（人名前幾乎都有）
NAME_SPAN = 3.0     # 人名那一口氣最長秒數
NAME_FAR = 12.0     # 人名可在正文前這麼遠（中間唸回題幹；golden 03-30 #2 #18 #44）
PUNCT = re.compile(r'[\s　。，、；：？！…—～「」『』“”"\'（）()《》〈〉,.!?:;_丶·]+')


# ---------------------------------------------------------------- 文字與比對
def clean(t):
    t = re.sub(r'^(?:[（(][^）)]*[）)])+', '', (t or '').strip())
    return PUNCT.sub('', t)


DIGIT = dict(zip('0123456789', ['ling', 'yi', 'er', 'san', 'si', 'wu', 'liu', 'qi', 'ba', 'jiu']))
FILLER = set('啊呀嗯呃哎哈吧呢哦噢')


def fold(p):
    """師父口音／ASR 常混的音：zh/z ch/c sh/s、-ng/-n、n/l。"""
    p = re.sub(r'^([zcs])h', r'\1', p)
    p = re.sub(r'ng$', 'n', p)
    return re.sub(r'^l', 'n', p)


def syl1(ch):
    if ch in DIGIT:
        return fold(DIGIT[ch])
    if ch == '幺':
        return 'yi'
    if re.match(r'[A-Za-z]', ch):
        return ch.lower()
    if lazy_pinyin is None:
        return ch
    p = lazy_pinyin(ch, style=Style.NORMAL, errors=lambda x: x)
    return fold(p[0]) if p else ch


def syls(s):
    return [syl1(c) for c in s]


def split_name(answer, questioner):
    """答案若以「稱呼，」開頭 → (稱呼, 正文)；否則 ('', 答案)。"""
    a = (answer or '').strip()
    m = re.match(r'^([^，,。？！\n]{1,14})[，,]', a)
    if not m:
        return '', a
    head = m.group(1)
    q = clean(questioner or '')
    hc = clean(head)
    if not hc:
        return '', a
    looks_name = (q and (hc in q or q in hc
                         or SequenceMatcher(None, hc.lower(), q.lower()).ratio() >= 0.5))
    # 短稱呼（≤6 字、非常見起首語）即使與 questioner 不同也當人名（同一人換暱稱常見）
    common = ('还有', '第二个问题', '第一个问题', '第三个问题', '对', '所以', '可以', '其实')
    if looks_name or (len(hc) <= 6 and hc not in common and not hc.startswith(common)):
        return head, a[m.end():]
    return '', a


def match_probe(chars, probe, t_lo, t_hi, min_score=0.6):
    """在 chars（[(t,ch),…]）的 [t_lo,t_hi] 內找 probe 的最佳拼音對齊。

    回傳 (score, idx)：idx 是**第一個真正對上的字**（修掉「了东风」這種多吃一字的窗）。
    同分取最早。"""
    q = syls(probe)
    if not q:
        return None
    L = len(q)
    idxs = [i for i, (t, _c) in enumerate(chars) if t_lo <= t <= t_hi]
    best = None
    for i in idxs:
        w = chars[i:i + L + 2]
        ws = [syl1(c) for _t, c in w]
        sm = SequenceMatcher(None, q, ws, autojunk=False)
        blocks = [b for b in sm.get_matching_blocks() if b.size]
        if not blocks:
            continue
        hit = sum(b.size for b in blocks)
        span = blocks[-1].b + blocks[-1].size - blocks[0].b
        sc = hit / L * (0.6 + 0.4 * hit / max(span, 1))   # 命中越分散越不可信
        j = i + blocks[0].b
        # 對上的第一個字必須是 probe 前 2 個音節之一，否則等於從中段起算
        if blocks[0].a > 1:
            sc *= 0.8
        if w and chars[min(j + L - 1, len(chars) - 1)][0] - chars[j][0] > 0.6 * L + 2.0:
            continue
        if sc >= min_score and (best is None or sc > best[0] + 1e-9):
            best = (round(sc, 3), j)
    return best


def prev_onset(chars, j):
    return chars[j - 1][0] if j > 0 else None


def find_name(chars, j, name):
    """正文在 chars[j]；在它前面幾個字裡找人名（ASR 常唸歪），回傳 (idx, score, how)。

    1. 模糊比對：chars[k:j]（略去語氣字）與人名的拼音相似度最高、且 k 前有停頓者。
    2. 比不到：取正文前「緊鄰的一口短氣」（golden：人名前後幾乎都有換氣停頓）。
    都不成立 → (j, 0, 'none')，即以正文起點當錨點。"""
    nm_syl = syls(clean(name))
    nm = ''.join(nm_syl)
    n = max(len(nm_syl), 1)
    best = None
    lo_k = j
    while lo_k > 0 and chars[j][0] - chars[lo_k - 1][0] <= NAME_FAR and j - lo_k < 60:
        lo_k -= 1
    for k in range(lo_k, j):
        if chars[k][1] in FILLER:
            continue
        # 人名窗＝k 起、同一口氣內、長度約等於人名（略去語氣字）
        w, t_end = [], chars[k][0]
        for t, c in chars[k:j]:
            if c in FILLER:
                continue
            if len(w) >= n + 1 or t - t_end > PAUSE:
                break
            w.append(syl1(c))
            t_end = t
        if not w:
            continue
        ws = ''.join(w[:n])
        sc = max(SequenceMatcher(None, nm, ws, autojunk=False).ratio(),
                 SequenceMatcher(None, nm, ''.join(w), autojunk=False).ratio())
        if syl1(chars[k][1])[:1] != nm[:1] and sc < 0.75:
            sc *= 0.85      # 首音不同 → 多半多吃了上一段的尾字
        near = j - k <= n + 5
        need = 0.5 if near else 0.62
        if n == 1:
            need = 0.85 if near else 0.95    # 單字名太容易撞到正文
        pause = k == 0 or chars[k][0] - chars[k - 1][0] >= 0.3
        if sc < need:
            continue
        key = sc + (0.08 if pause else 0.0)
        if best is None or key > best[0] + 0.02 or (abs(key - best[0]) <= 0.02 and k < best[1]):
            best = (key, k, sc)
    if best:
        return best[1], round(best[2], 2), 'name'
    # 退路：正文前一口短氣
    k = j
    while k > 0 and chars[j][0] - chars[k - 1][0] <= NAME_SPAN \
            and j - (k - 1) <= n + 3:
        gap = chars[k][0] - chars[k - 1][0]
        if gap >= PAUSE and k < j:
            break
        k -= 1
    if k < j and (k == 0 or chars[k][0] - chars[k - 1][0] >= PAUSE):
        return k, 0.0, 'burst'
    return j, 0.0, 'none'


def locate(chars, answer, questioner, t_lo, t_hi):
    """回傳 dict(onset, prev, idx, method, score, text) 或 None。"""
    name, body = split_name(answer, questioner)
    full = clean(answer)
    bodyc = clean(body)
    res = None
    # 1) 整段開頭（含人名）直接對得上 → 最可靠
    for L in (8, 6, 5):
        if len(full) >= L:
            m = match_probe(chars, full[:L], t_lo, t_hi, 0.75)
            if m:
                res = dict(idx=m[1], score=m[0], method=f'head{L}')
                break
    # 2) 有人名：先定位正文，再往回走到同一口氣的起點（人名常被 ASR 唸歪）
    if name and bodyc:
        for L in (8, 6, 5, 4):
            if len(bodyc) >= L:
                m = match_probe(chars, bodyc[:L], t_lo, t_hi, 0.7)
                if m:
                    k, nsc, how = find_name(chars, m[1], name)
                    cand = dict(idx=k, score=m[0], method=f'body{L}+{how}',
                                body_idx=m[1], name_score=nsc)
                    # 正文定位比 head 更早或 head 落在正文之後 → 用正文版
                    if res is None or chars[k][0] < chars[res['idx']][0] - 0.05 \
                            and chars[res["idx"]][0] - chars[k][0] < NAME_FAR:
                        res = cand
                    break
    if res is None and not name:
        for L in (4, 3):
            if len(full) >= L:
                m = match_probe(chars, full[:L], t_lo, t_hi, 0.75)
                if m:
                    res = dict(idx=m[1], score=m[0], method=f'head{L}')
                    break
    if res is None:
        return None
    j = res['idx']
    res.update(onset=chars[j][0], prev=prev_onset(chars, j),
               text=''.join(c for _t, c in chars[max(0, j - 4):j]) + '«'
               + ''.join(c for _t, c in chars[j:j + 10]))
    return res


def lead_for(onset, prev):
    if prev is None:
        return LEAD_MAX
    return min(LEAD_MAX, max(0.0, LEAD_FRAC * (onset - prev)))


def combine(per):
    """per = {'opus': loc|None, 'mp3': loc|None} → (onset, prev, flag, picked)。"""
    got = {k: v for k, v in per.items() if v}
    if not got:
        return None
    if len(got) == 2:
        a, b = got['opus'], got['mp3']
        if abs(a['onset'] - b['onset']) <= 0.3:
            x = a if a['onset'] <= b['onset'] else b
            return x['onset'], x['prev'], 'agree', x
        x = max((a, b), key=lambda z: (z['score'], -z['onset']))
        return x['onset'], x['prev'], 'XDEC', x
    x = next(iter(got.values()))
    return x['onset'], x['prev'], 'single', x


# ---------------------------------------------------------------- learn
def cmd_learn(args):
    cache = Path(args.cache or f'/tmp/am2_{args.month}')
    data = json.load(open(REPO / 'audio_map2' / f'{args.month}.json'))
    errs, rows = [], []
    for sid in args.sessions.split(','):
        s = next(x for x in data['sessions'] if x['session_id'] == sid)
        for g in s['segments']:
            if g.get('start') is None:
                continue
            f = cache / f"{sid}__{g['index']}.json"
            if not f.exists():
                continue
            rec = json.load(open(f))
            st = g['start']
            per = {t: locate(rec.get(t, {}).get('chars') or [], g['answer_text'],
                             g.get('questioner'), st - 4, st + 6) for t in ('opus', 'mp3')}
            c = combine(per)
            if not c:
                rows.append((sid, g['index'], st, None, 'NOHIT', ''))
                continue
            pred = round(c[0] - lead_for(c[0], c[1]), 3)
            errs.append(pred - st)
            rows.append((sid, g['index'], st, pred, c[2] + ':' + c[3]['method'], c[3]['text']))
    for sid, i, st, pred, how, txt in rows:
        e = '' if pred is None else f'{pred - st:+.2f}'
        flag = '' if pred is not None and abs(pred - st) <= 0.3 else '  <<'
        print(f'{sid} #{i:<3} gold {st:9.3f} pred {pred!s:>9} err {e:>6} {how:<18} {txt}{flag}')
    ae = [abs(e) for e in errs]
    if ae:
        print(f'\nn={len(ae)} median|err|={statistics.median(ae):.3f}s '
              f'≤0.1s {sum(a <= 0.1 for a in ae)}  ≤0.3s {sum(a <= 0.3 for a in ae)}  '
              f'>1s {sum(a > 1 for a in ae)}  late(>+0.05) {sum(e > 0.05 for e in errs)}  '
              f'nohit {sum(1 for r in rows if r[3] is None)}')


# ---------------------------------------------------------------- propose
def cmd_propose(args):
    from batch_anchor import decode_window, chars_from_model
    data = json.load(open(REPO / 'audio_map2' / f'{args.month}.json'))
    s = next(x for x in data['sessions'] if x['session_id'] == args.session)
    full_path = Path(args.full or f'/tmp/am2_{args.month}/full/{args.session}.json')
    fullc = [tuple(x) for x in json.load(open(full_path))['chars']]
    cache = Path(f'/tmp/am2_{args.month}/calib')
    cache.mkdir(parents=True, exist_ok=True)
    part = s['media_parts'][0]
    if len(s['media_parts']) != 1:
        sys.exit('propose 目前只支援單檔 session（雙檔請先手動處理 offset）')

    model = None
    out, prev_new = [], 0.0
    for g in s['segments']:
        st = g.get('start')
        rec = dict(index=g['index'], old=st, questioner=g.get('questioner'),
                   head=(g.get('answer_text') or '')[:24].replace('\n', ' '))
        if st is None or g.get('zero'):
            rec['skip'] = 'null/zero'
            out.append(rec)
            continue
        # 粗定位：整場轉錄（有 ±數秒 VAD 漂移，只用來找「大概在哪」）
        lo = max(prev_new + 0.5, st - args.back)
        coarse = locate(fullc, g['answer_text'], g.get('questioner'), lo, st + args.fwd)
        center = coarse['onset'] if coarse else st
        rec['coarse'] = None if not coarse else round(coarse['onset'], 2)
        # 精定位：雙解碼器短窗 [center-6, center+6]
        per = {}
        for tag, key in (('opus', 'opus_path'), ('mp3', 'mp3_path')):
            t0 = max(0.0, center - 6.0)
            cf = cache / f"{args.session}__{g['index']}__{tag}__{t0:.2f}.json"
            if cf.exists():
                cs = [tuple(x) for x in json.load(open(cf))]
            else:
                if model is None:
                    from funasr import AutoModel
                    model = AutoModel(
                        model='paraformer-zh', vad_model='fsmn-vad',
                        vad_kwargs={'max_single_segment_time': 30000},
                        device='cpu', disable_update=True,
                        punc_model='iic/punc_ct-transformer_zh-cn-common-vocab272727-pytorch')
                raw = decode_window(part[key], t0, 12.0)
                cs = chars_from_model(model, raw, t0) if raw else []
                cf.write_text(json.dumps(cs, ensure_ascii=False))
            rec[f'{tag}_win'] = ''.join(c for _t, c in cs)
            per[tag] = locate(cs, g['answer_text'], g.get('questioner'),
                              max(prev_new + 0.3, center - 5.5), center + 5.5)
        c = combine(per)
        if c:
            onset, prev, flag, pick = c
            new = round(onset - lead_for(onset, prev), 3)
            rec.update(new=new, onset=round(onset, 3), prev=prev, flag=flag,
                       method=pick['method'], score=pick['score'], text=pick['text'],
                       opus=None if not per['opus'] else per['opus']['onset'],
                       mp3=None if not per['mp3'] else per['mp3']['onset'])
            rec['weak'] = (flag != 'agree' or pick['score'] < 0.8
                           or pick['method'].endswith(('+burst', '+none'))
                           or pick['method'] in ('head3', 'head4')
                           or abs(new - st) > 3.0)
            prev_new = new
        else:
            rec.update(new=None, weak=True, flag='NOHIT')
            prev_new = st
        out.append(rec)
        d = '' if rec.get('new') is None else f"{rec['new'] - st:+7.2f}"
        print(f"#{g['index']:<3} old {st:9.3f} new {rec.get('new')!s:>9} Δ{d} "
              f"{rec.get('flag', ''):<6} {rec.get('method', ''):<12} "
              f"{'WEAK ' if rec['weak'] else ''}{rec.get('text', '')}  | {rec['head'][:14]}",
              flush=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'-> {args.out}')


# ---------------------------------------------------------------- apply
def label(t):
    if t is None:
        return ''
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    sec, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{sec:02d}.{ms:03d}'


def cmd_apply(args):
    path = REPO / 'audio_map2' / f'{args.month}.json'
    data = json.load(open(path))
    s = next(x for x in data['sessions'] if x['session_id'] == args.session)
    props = {p['index']: p for p in json.load(open(args.proposals))}
    skip = {int(x) for x in args.skip.split(',') if x}
    manual = {}
    for kv in args.set or []:
        k, v = kv.split('=', 1)
        manual[int(k)] = float(v)
    stamp = args.stamp
    changed = 0
    for g in s['segments']:
        i = g['index']
        if g.get('zero') or i in skip:
            continue
        if g.get('start') is None and i not in manual:
            continue
        p = props.get(i, {})
        new = manual.get(i, p.get('new'))
        if new is None:
            continue
        old = g['start']
        if old is None or abs(new - old) >= 0.0005:
            changed += 1
        g['start'] = round(new, 3)
        how = 'manual-set' if i in manual else f"{p.get('flag')}/{p.get('method')}"
        ev = (f"opus/mp3 {p.get('opus')}/{p.get('mp3')}" if i not in manual
              else 'onset 人工判讀')
        old_s = 'null' if old is None else f'{old:.3f}'
        g['notes'] = (g.get('notes') or '').rstrip(' |') + \
            f" | {stamp} golden-calib: {old_s}→{g['start']:.3f}（{how}；{ev}；lead≤{LEAD_MAX}s）"
        g['status'] = 'manual'
        if i in manual:
            g['confidence'] = max(float(g.get('confidence') or 0), 0.85)
        elif p.get('flag') == 'agree' and (p.get('score') or 0) >= 0.8:
            g['confidence'] = max(float(g.get('confidence') or 0), 0.92)
        else:
            g['confidence'] = max(float(g.get('confidence') or 0), 0.85)
    # end 由 start 鏈反推（跳過 null／無音訊段）
    live = [g for g in s['segments'] if g.get('start') is not None and not g.get('zero')]
    for a, b in zip(live, live[1:]):
        if b['start'] <= a['start']:
            sys.exit(f"非嚴格遞增：#{a['index']} {a['start']} ≥ #{b['index']} {b['start']}")
        a['end'] = b['start']
    if args.closing_start is not None and s.get('closing'):
        s['closing']['start'] = round(args.closing_start, 3)
    if args.closing_end is not None and s.get('closing'):
        s['closing']['end'] = round(args.closing_end, 3)
    if live:
        if s.get('opening'):
            s['opening']['end'] = live[0]['start']
            s['opening']['end_label'] = label(live[0]['start'])
        if s.get('closing'):
            live[-1]['end'] = s['closing']['start']
            s['closing']['start_label'] = label(s['closing']['start'])
            s['closing']['end_label'] = label(s['closing']['end'])
    for g in s['segments']:
        g['start_label'] = label(g.get('start'))
        g['end_label'] = label(g.get('end'))
    print(f'{args.session}: 改動 start {changed} 段')
    if args.inplace:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'-> {path}')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('learn')
    a.add_argument('--month', required=True)
    a.add_argument('--sessions', required=True)
    a.add_argument('--cache', default='')
    b = sub.add_parser('propose')
    b.add_argument('--month', required=True)
    b.add_argument('--session', required=True)
    b.add_argument('--full', default='')
    b.add_argument('--back', type=float, default=60.0, help='粗定位往前搜尋秒數')
    b.add_argument('--fwd', type=float, default=20.0, help='粗定位往後搜尋秒數')
    b.add_argument('--out', default='/tmp/golden_calib_proposals.json')
    c = sub.add_parser('apply')
    c.add_argument('--month', required=True)
    c.add_argument('--session', required=True)
    c.add_argument('--proposals', required=True)
    c.add_argument('--skip', default='')
    c.add_argument('--set', action='append', help='index=秒（人工判讀覆寫）')
    c.add_argument('--closing-start', type=float, default=None)
    c.add_argument('--closing-end', type=float, default=None)
    c.add_argument('--stamp', default='')
    c.add_argument('--inplace', action='store_true')
    args = ap.parse_args()
    return {'learn': cmd_learn, 'propose': cmd_propose, 'apply': cmd_apply}[args.cmd](args)


if __name__ == '__main__':
    raise SystemExit(main())
