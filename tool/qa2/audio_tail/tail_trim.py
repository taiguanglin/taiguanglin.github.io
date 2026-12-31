#!/usr/bin/env python3
"""問答錄2 段落結尾修剪：把每段 end 從「下一段開始」往前收到「答案說完」。

設計見 docs/wenda2-redesign/DESIGN.md §8。本檔只計算候選值，不寫回任何映射檔。

  decode    對抽樣或全部邊界跑字級辨識（Paraformer）＋音量，存成快取（慢，可續跑）
  classify  讀快取套規則，輸出 build/candidates.json（快，調規則時只重跑這步）

  listen    把修剪後的結尾剪出來，用 Whisper 重新聽寫，核對答案是否完整、有沒有混入下一題

用法（需 FunASR 環境；listen 另需 whisper-cli 與 ggml-large-v3）：
  tool/sense_voice/.venv/bin/python tool/qa2/audio_tail/tail_trim.py decode --sample 220 --seed 1
  tool/sense_voice/.venv/bin/python tool/qa2/audio_tail/tail_trim.py classify
  tool/sense_voice/.venv/bin/python tool/qa2/audio_tail/tail_trim.py listen
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import random
import re
import subprocess
import sys
import wave
from collections import Counter
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
BUILD = Path(__file__).resolve().parent / "build"
CACHE = BUILD / "decode"

SR = 16000
HOP = 0.02          # 音量格長（秒）
BEFORE = 14.0       # 窗口：原結尾往前
AFTER = 2.5         # 窗口：原結尾往後（用來辨認跨在邊界上的下一題開頭）
PAD = 0.25          # 答案說完後的留白
FILLER_GAP = 0.35   # 句尾語助詞與前字間隔小於此值 → 視為句子的一部分
STRADDLE = 0.5      # 距原結尾這麼近的零星字屬於下一段
MIN_SILENCE = 0.2
DIP = -20.0         # 沒有靜音時，切點至少要比說話音量低這麼多分貝

FILLERS = set("嗯啊呃哦噢喔唉哎诶欸好那呢吧哈对嘛呀")
_NUM = "一二三四五六七八九十百零两0-9"
STRONG = re.compile(
    rf"下一?个?(?:问题|问|题)|下一?[个位楼]|第[{_NUM}]{{1,6}}(?:个问题|个|楼|问)|[{_NUM}]{{1,6}}楼|(?:下面|后面)(?:的|一个|这个)?问题"
)
WEAK = re.compile(r"^(?:然后|还有|下面|最后|接下来|再|这个|那个|一个)+$")


# ── 資料 ────────────────────────────────────────────────────────────────

def norm(text: str) -> str:
    text = re.sub(r"^\s*Taiguanglin\s*[：:]", "", text or "", flags=re.I)
    return re.sub(r"[^\u3400-\u9fffA-Za-z0-9]", "", text)


def boundaries() -> list[dict]:
    """每個有聲段落最後一個區間的結尾；時間都是該檔案內的秒數。"""
    out = []
    for path in sorted((REPO / "qa2_data/segments").glob("*.json")):
        s = json.loads(path.read_text(encoding="utf-8"))
        length = {f["file"]: f["duration"] for f in s["audio_files"]}
        starts: dict[str, list[tuple[float, str]]] = {}
        for x in s["segments"]:
            for p in x["audio"]["parts"]:
                starts.setdefault(p["file"], []).append((p["start"], x["asker"]["name"]))
        for p in (s.get("closing") or {}).get("parts") or []:
            starts.setdefault(p["file"], []).append((p["start"], ""))
        for x in s["segments"]:
            if not x["audio"]["parts"]:
                continue
            last = x["audio"]["parts"][-1]
            # 下一段＝同一檔案中時間上的下一個起點，不是索引的下一筆
            later = min((v for v in starts[last["file"]] if v[0] > last["start"]), default=None)
            end = (x["audio"]["tail"] or {}).get("original_end", last["end"])
            limit = later[0] if later else length[last["file"]]
            out.append({
                "id": x["id"], "sid": s["session_id"], "index": x["seq"], "source": s["source"],
                "file": last["file"], "start": last["start"],
                "old_end": min(end, limit, length[last["file"]]), "last": later is None,
                "answer": norm(x["verbatim"]["a"])[-40:], "next_name": norm(later[1]) if later else "",
            })
    return out


def cached(b: dict) -> bool:
    """快取存在，且當時的起訖與現在相同。"""
    path = CACHE / f"{b['id']}.json"
    if not path.exists():
        return False
    rec = json.loads(path.read_text(encoding="utf-8"))
    return all(rec.get(k) == b[k] for k in ("file", "start", "old_end")) and not rec.get("offset")


# ── 辨識與音量（慢） ────────────────────────────────────────────────────

def read_audio(fname: str, t0: float, dur: float) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{max(t0, 0):.3f}", "-t", f"{dur:.3f}",
         "-i", str(REPO / "audio" / fname), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def loudness(x: np.ndarray) -> list[float]:
    n = int(HOP * SR)
    m = len(x) // n
    if not m:
        return []
    rms = np.sqrt((x[: m * n].reshape(m, n) ** 2).mean(1)) + 1e-9
    return [round(float(v), 1) for v in 20 * np.log10(rms)]


def load_paraformer():
    from funasr import AutoModel
    return AutoModel(model="paraformer-zh", vad_model="fsmn-vad",
                     vad_kwargs={"max_single_segment_time": 30000},
                     device="cpu", disable_update=True, disable_pbar=True)


def cmd_decode(args) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    items = boundaries()
    if args.sessions:
        want = set(args.sessions.split(","))
        items = [b for b in items if b["sid"] in want]
    if args.sample:
        # 先均勻抽場次再抽段落，避免段數多的場次占滿樣本
        skip = set((args.exclude or "").split(","))
        rng = random.Random(args.seed)
        by_sid: dict[str, list[dict]] = {}
        for b in items:
            if b["sid"] not in skip:
                by_sid.setdefault(b["sid"], []).append(b)
        for v in by_sid.values():
            rng.shuffle(v)
        order, picked = sorted(by_sid), []
        rng.shuffle(order)
        while len(picked) < args.sample and any(by_sid.values()):
            for sid in order:
                if by_sid[sid] and len(picked) < args.sample:
                    picked.append(by_sid[sid].pop())
        items = picked
    k, n = (int(v) for v in args.shard.split("/"))
    todo = [b for i, b in enumerate(items) if i % n == k and not cached(b)]
    print(f"邊界 {len(items)}，本分片待跑 {len(todo)}", flush=True)
    if not todo:
        return
    model = load_paraformer()
    for b in todo:
        t0 = max(b["start"], b["old_end"] - BEFORE)
        x = read_audio(b["file"], t0, b["old_end"] + AFTER - t0)
        res = model.generate(input=x, cache={}, batch_size_s=60) if len(x) > SR // 5 else []
        item = res[0] if res else {}
        tokens = [[c, round(t0 + a / 1000, 3), round(t0 + z / 1000, 3)]
                  for c, (a, z) in zip((item.get("text") or "").split(), item.get("timestamp") or [])]
        rec = {**b, "t0": round(t0, 3), "tokens": tokens, "db": loudness(x), "sample": args.tag}
        tmp = CACHE / f"{b['id']}.tmp"
        tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, CACHE / f"{b['id']}.json")


# ── 規則（快） ──────────────────────────────────────────────────────────

_PY: dict[str, str] = {}


def pinyin(text: str) -> list[str]:
    """逐字無聲調拼音；同音誤辨視為相同。不看前後文，兩邊一致即可。"""
    from pypinyin import lazy_pinyin
    for ch in text:
        if ch not in _PY:
            _PY[ch] = lazy_pinyin(ch)[0].lower()
    return [_PY[ch] for ch in text]


def silences(db: list[float], t0: float) -> list[tuple[float, float]]:
    if not db:
        return []
    arr = np.array(db)
    floor, speech = np.percentile(arr, 5), np.percentile(arr, 90)
    thr = float(np.clip(floor + 0.3 * (speech - floor), -45, -28))   # 門檻隨該窗底噪調整
    out, start = [], None
    for i, q in enumerate(list(arr < thr) + [False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * HOP >= MIN_SILENCE:
                out.append((t0 + start * HOP, t0 + i * HOP))
            start = None
    return out


def dip(rec: dict, a: float, b: float) -> tuple[float, float]:
    """a～b 之間最小聲的一格：回傳（比說話音量低多少分貝, 時間）。"""
    db, t0 = rec["db"], rec["t0"]
    i0 = max(0, int((a - t0) / HOP))
    span = range(i0, max(i0 + 1, min(len(db), int((min(b, a + 0.3) - t0) / HOP) + 1)))
    i = min(span, key=lambda j: db[j])
    return db[i] - float(np.percentile(db, 90)), t0 + (i + 0.5) * HOP


def find_answer_end(answer: str, chars: str) -> int | None:
    """答案最後幾字在辨識結果中「最靠後」的吻合位置（回傳最後一字的索引）。"""
    a, t = pinyin(answer), pinyin(chars)
    for k, need in ((10, .7), (8, .75), (6, .8), (5, .8), (4, 1.0)):
        if len(a) < k:
            continue
        tail, hits = a[-k:], []
        for e in range(k - 2, len(t) + 1):
            if t[e - 1] != tail[-1] and t[e - 1] != tail[-2]:
                continue
            for size in range(max(3, k - 2), k + 4):
                if e - size < 0:
                    continue
                r = difflib.SequenceMatcher(None, tail, t[e - size:e], autojunk=False).ratio()
                if r >= need:
                    hits.append((e - 1, r + (0.05 if t[e - 1] == tail[-1] else 0)))
        if hits:
            best = max(r for _, r in hits)
            return max(i for i, r in hits if r >= best - .12)
    return None


def classify(rec: dict) -> dict:
    E, toks = rec["old_end"], rec["tokens"]
    sil = silences(rec["db"], rec["t0"])
    chars = "".join(c[0][0] for c in toks)
    n = sum(1 for c in toks if c[1] < E - 0.05)
    out = {k: rec[k] for k in ("id", "sid", "index", "source", "file", "start", "old_end",
                               "last", "answer", "next_name", "sample")}

    # 緊貼原結尾的實測靜音：任何級別都可以安全切掉
    quiet = next((u for u, v in sil if v >= E - 0.15 and u < E), None)
    quiet_end = min(E, quiet + PAD) if quiet is not None else E

    m = find_answer_end(rec["answer"], chars[:n]) if n else None
    if m is None:
        return {**out, "tier": "S", "end": round(max(quiet_end, rec["start"] + .3), 3), "suggested": None,
                "why": "辨識文字對不上答案結尾"}

    tail_py = pinyin(rec["answer"][-8:])
    k = m
    while k + 1 < n:
        gap = toks[k + 1][1] - toks[k][2]
        if chars[k + 1] in FILLERS and gap < FILLER_GAP:
            k += 1
            continue
        # 師父重複最後幾個字（「……沒有壽命，有壽命啊」）：仍屬於答案
        rep = next((r for r in range(min(6, n - k - 1), 1, -1)
                    if pinyin(chars[k + 1:k + 1 + r]) == tail_py[-r:]), 0)
        if rep and not STRONG.match(chars[k + 1:]):
            k += rep
            continue
        break

    ce = toks[k][2]
    nxt = toks[k + 1][1] if k + 1 < len(toks) else None
    s = next(((u, v) for u, v in sil if v > ce + 0.05 and u > ce - 0.3), None)
    voice_end = max(ce, s[0]) if s and s[0] - ce < 0.8 else ce
    end = voice_end + PAD
    no_gap = False
    if nxt is not None and nxt < end + 0.03:
        # 下一字緊貼時字級時間可能偏早 0.1～0.3 秒，切點改由音量決定，否則會切掉最後一字
        if s and s[0] - ce < 0.4:
            end = min(voice_end + PAD, max(voice_end, s[1] - 0.03))
        else:
            low, at = dip(rec, ce, nxt + 0.14)
            no_gap = low > DIP
            end = at if not no_gap else E if E - at < 0.3 else at
    end = min(end, E)

    rest = chars[k + 1:n]
    span = chars[k + 1:]
    hit = STRONG.search(span)
    lead = "".join(c for c in span[: hit.start()] if c not in FILLERS) if hit and hit.start() <= len(rest) else None
    far = "".join(c[0][0] for c in toks[k + 1:n] if c[1] < E - STRADDLE)
    far_core = "".join(c for c in far if c not in FILLERS)
    if not far_core:
        tier, why = "A1", "之後只有靜音或語助詞"
    elif lead is not None and (not lead or WEAK.match(lead)):
        tier, why = "A2", "之後是下一題引導語"
    elif WEAK.match(far_core):
        tier, why = "A2", "之後是過渡語"
    else:
        tier, why = "R", f"之後還有其他語音：{rest[:30]}"

    if tier != "R" and no_gap and end < E:
        tier, why = "R", "答案與下一句之間沒有停頓，找不到安全的切點"

    if tier != "R":
        # 沒有 token 不等於靜音：被切掉的部分若有長段聲音卻沒有字，不自動處理
        edges = [end] + [t for u, v in sil if v > end and u < E for t in (max(u, end), min(v, E))] + [E]
        for u, v in zip(edges[::2], edges[1::2]):
            if v - u > 0.8 and not any(c[2] > u and c[1] < v for c in toks):
                tier, why = "R", f"有 {v - u:.1f} 秒聲音但辨識不到文字"
                break

    if tier == "R":
        return {**out, "tier": "R", "end": round(max(quiet_end, end), 3), "suggested": round(end, 3), "why": why}
    return {**out, "tier": tier, "end": round(end, 3), "suggested": None, "why": why}


def cmd_classify(args) -> None:
    rows = [classify(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(CACHE.glob("*.json"))]
    if args.tag:
        rows = [r for r in rows if r["sample"] == args.tag]
    for r in rows:
        assert r["start"] < r["end"] <= r["old_end"] + 1e-6, r
    (BUILD / "candidates.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(rows), "筆", dict(Counter(r["tier"] for r in rows)))
    for t in ("A1", "A2", "S", "R"):
        d = sorted(r["old_end"] - r["end"] for r in rows if r["tier"] == t)
        if d:
            print(f"  {t}: {len(d)} 筆，提前中位 {d[len(d) // 2]:.2f}s，最大 {d[-1]:.2f}s，≥0.5s {sum(x >= .5 for x in d)}")


# ── 機器試聽 ────────────────────────────────────────────────────────────

WHISPER = Path.home() / ".cache/whisper/ggml-large-v3.bin"
LISTEN = 10.0       # 聽修剪後的最後幾秒


def whisper(clips: dict[str, np.ndarray]) -> dict[str, str]:
    """一次載入模型聽完所有片段；片尾補一秒靜音，避免模型在句尾亂補字。"""
    folder = BUILD / "listen"
    folder.mkdir(parents=True, exist_ok=True)
    names = list(clips)
    for name in names:
        pcm = np.concatenate([clips[name], np.zeros(SR, np.float32)])
        with wave.open(str(folder / f"{name}.wav"), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
            w.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
    for i in range(0, len(names), 40):
        batch = [str(folder / f"{n}.wav") for n in names[i:i + 40]]
        subprocess.run(["whisper-cli", "-m", str(WHISPER), "-l", "zh", "-np", "-nt", "-mc", "0", "-otxt",
                        "--prompt", "以下是普通话的句子。", *batch], capture_output=True, check=True)
    text = {n: (folder / f"{n}.wav.txt").read_text(encoding="utf-8", errors="ignore") for n in names}
    for n in names:
        (folder / f"{n}.wav").unlink()
        (folder / f"{n}.wav.txt").unlink()
    return text


def cmd_listen(args) -> None:
    """每 20 段存一次檔，可中斷續跑；起訖沒變的段落不重聽。"""
    rows = json.loads((BUILD / "candidates.json").read_text(encoding="utf-8"))
    path, same = BUILD / "listen.json", ("file", "start", "end", "old_end", "tier", "answer")
    old = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))} if path.exists() else {}
    done = {r["id"]: old[r["id"]] for r in rows
            if r["id"] in old and all(old[r["id"]].get(k) == r[k] for k in same)}
    todo = [r for r in rows if r["id"] not in done]
    print(f"共 {len(rows)} 段，已聽 {len(done)}，待聽 {len(todo)}", flush=True)
    for i in range(0, len(todo), 20):
        for r in hear(todo[i:i + 20]):
            done[r["id"]] = r
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps([done[r["id"]] for r in rows if r["id"] in done],
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
        print(f"  已聽 {min(i + 20, len(todo))}/{len(todo)}", flush=True)
    for tier in ("A1", "A2", "S", "R"):
        print(tier, dict(Counter(r["verdict"] for r in done.values() if r["tier"] == tier)))
    for r in done.values():
        if r["verdict"] == "修剪後少了答案結尾":
            print("不可套用：", r["id"], r["sid"], r["index"], r["tier"])


_PARAFORMER = None


def hear(rows: list[dict]) -> list[dict]:
    global _PARAFORMER
    clips = {}
    for r in rows:
        for tag, end in (("new", r["end"]), ("old", r["old_end"])):
            t0 = max(r["start"], r["end"] - LISTEN)
            clips[f"{r['id']}.{tag}"] = read_audio(r["file"], t0, end - t0)
    text = whisper(clips)
    for r in rows:
        new, old = (norm(text[f"{r['id']}.{t}"]) for t in ("new", "old"))
        m, before = find_answer_end(r["answer"], new), find_answer_end(r["answer"], old)
        after = "".join(c for c in new[m + 1:] if c not in FILLERS) if m is not None else ""
        # 切點前後 60 毫秒的音量：仍在說話代表切在字的中間
        x = read_audio(r["file"], r["end"] - 0.06, 0.12)
        r["cut_db"] = round(float(20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)), 1) if len(x) else -99.0
        r["heard"], r["heard_old"] = new, old
        if m is None or pinyin(r["answer"])[-1:] != pinyin(new[m])[-1:]:
            # 單一模型常漏聽句尾，換另一套再聽一次；兩套都聽不到才算有問題
            _PARAFORMER = _PARAFORMER or load_paraformer()
            x2 = np.concatenate([clips[f"{r['id']}.new"][-6 * SR:], np.zeros(SR // 2, np.float32)])
            r["heard2"] = norm((_PARAFORMER.generate(input=x2, cache={}, batch_size_s=60) or [{}])[0].get("text") or "")
            if m is None and find_answer_end(r["answer"], r["heard2"]) is not None:
                m = len(new) - 1
        if m is None:
            r["verdict"] = "修剪後少了答案結尾" if before is not None else "兩者都對不上，需看文字"
        else:
            r["verdict"] = "結尾多出其他文字" if len(after) > 1 else "通過"
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("decode")
    d.add_argument("--sample", type=int, default=0, help="隨機抽幾個邊界；0＝全部")
    d.add_argument("--seed", type=int, default=1)
    d.add_argument("--sessions", default="", help="只跑這些場次（逗號分隔）")
    d.add_argument("--exclude", default="", help="抽樣時排除的場次")
    d.add_argument("--shard", default="0/1", help="分片，例如 0/4")
    d.add_argument("--tag", default="all", help="樣本名稱，供 classify／verify 篩選")
    d.set_defaults(func=cmd_decode)
    c = sub.add_parser("classify")
    c.add_argument("--tag", default="")
    c.set_defaults(func=cmd_classify)
    sub.add_parser("listen").set_defaults(func=cmd_listen)
    args = ap.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
