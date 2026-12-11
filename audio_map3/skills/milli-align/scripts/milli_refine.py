#!/usr/bin/env python3
"""milli_refine — 套用 adjudication table 到目標講次（milli-align skill §7.4）.

table 格式（JSON list）：每筆 {"i", "start", "end"?, "conf", "method"?, "zero"?, "note"?}
  - start 為本段播放起點（毫秒級）；若系列採 own_first／段前預留制，另在 table
    以 own_first、lead 記錄語義首字與預留，不得把 start 強制解讀為首字 onset。
  - 缺 end → 由鏈推導（end[i] = start[next READ]；末段 = duration）。
  - 音訊證實的插講交疊可加 "preserve_end": true 保留明示 end；須附 note，
    不得用於 zero 或末個 READ。這是例外通道，一般 end 仍由鏈重推。
  - 下一 READ 已前移、上一 READ 卻是 confirmed 時，可在下一 READ 加
    "preserve_confirmed_boundary": true＋音訊 note，保留上一人工 end 與交疊／留縫；
    未明示時照舊 abort，絕不改寫 confirmed 段。
  - 缺 start（null）→ 保留現值，只改 conf/zero。
  - 未列出的段落 → 完全保留現值；鏈 pass 會修其 end。

保護（違反即 abort，不寫檔）：
  1. 目標講次 reviewed=true → 拒跑（golden 講次整講不可侵犯）；
     講內既有 confirmed 段（如 L7 講首 zero 塊）不可被 table 觸及，且寫入前後須 byte-identical。
  2. 寫檔前後：所有「非目標講次」byte-level 不變。
  3. confirmed/reviewed 鍵永不寫入。

用法：
  milli_refine.py --series lengqie --lecture 5 --table <table.json> [--apply]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
AMAP_DIR = ROOT / "audio_map3"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--lecture", required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    path = AMAP_DIR / f"{args.series}.json"
    raw = path.read_text(encoding="utf-8")
    doc = json.loads(raw)
    lec = doc["lectures"][args.lecture]
    paras = lec["paragraphs"]
    dur = lec.get("duration")

    if lec.get("reviewed"):
        print("abort: 目標講次 reviewed —— golden 不可侵犯")
        sys.exit(2)

    table = json.loads(Path(args.table).read_text(encoding="utf-8"))
    by_i = {}
    for e in table:
        if not 0 <= e["i"] < len(paras):
            print(f"abort: table i={e['i']} 超界")
            sys.exit(2)
        by_i[e["i"]] = e

    # READ 身分**只看有無實寬 span**，與 `zero` 標記無關。理由有二：
    #  (a) 變更前必須記錄：相鄰兩段同時改且順序使後段 start 後移時，事後用任何
    #      條件判定都會把先套的那段誤判掉，鏈 pass 便接不上（L18 r2 [48]/[49] 實測）。
    #  (b) **`zero` 標記 + 實寬 span 是資料不一致**（L22 [84]：confirmed + zero:true
    #      卻有 3.85s 實寬）。若照 `zero` 標記排除，它會被踢出 READ 集合，
    #      使前一段的 end 被錯接到再下一段 → 產生鏈破口。實寬優先，並印出警告。
    reads_before = {i for i, p in enumerate(paras) if p["end"] != p["start"]}
    monotonic_before = {i for i in range(1, len(paras))
                        if paras[i]["start"] < paras[i - 1]["start"]}
    inconsistent_zero = [i for i, p in enumerate(paras)
                         if p.get("zero") and p["end"] != p["start"]]
    if inconsistent_zero:
        print(f"warn: 段 {inconsistent_zero} 有 zero 標記卻有實寬 span"
              f"（資料不一致；依實寬當 READ 處理。confirmed 段請人耳裁決後手動修）")

    # confirmed 段（如 L7 講首 4 個 zero 塊）不可被 table 觸及；
    # 其餘未 confirmed 段可改（golden 講次由 reviewed=true 整講擋下）。
    confirmed_before = {
        i: json.dumps(p, ensure_ascii=False, sort_keys=True)
        for i, p in enumerate(paras) if p.get("confirmed")
    }
    for i in by_i:
        if paras[i].get("confirmed"):
            print(f"abort: table 觸及 confirmed 段 [{i}] —— 不可侵犯")
            sys.exit(2)

    changes = []
    for i, e in by_i.items():
        p = paras[i]
        new = dict(p)
        if e.get("start") is not None:
            new["start"] = round(float(e["start"]), 3)
        if e.get("end") is not None:
            new["end"] = round(float(e["end"]), 3)
        if "conf" in e:
            new["conf"] = e["conf"]
        if "method" in e:
            new["method"] = e["method"]
        if "zero" in e:
            if e["zero"]:
                new["zero"] = True
                new["end"] = new["start"]
            else:
                new.pop("zero", None)
        if new != p:
            changes.append((i, p, new, e.get("note", "")))

    print(f"table {len(by_i)} 筆，段落實際變更 {len(changes)}")
    for i, p, new, note in sorted(changes):
        print(f"[{i:3d}] {p['start']:8.2f}-{p['end']:8.2f} conf={p.get('conf')} "
              f"zero={p.get('zero', False)}")
        print(f"  -> {new['start']:8.2f}-{new['end']:8.2f} conf={new.get('conf')} "
              f"zero={new.get('zero', False)}  {note}")

    if not args.apply:
        print("\n(dry-run：加 --apply 寫檔)")
        return

    # 套變更
    for i, _, new, _ in changes:
        new.pop("confirmed", None)
        paras[i] = new

    # 鏈 pass：READ 段依書序，end[i]=start[next READ]；末段 end=duration；
    # zero 段錨在 prev READ end（起訖相等）。confirmed 鍵絕不動。
    # READ 判定：（變更前 READ − table 明示 zero=True）∪ table 明示 zero=False。
    # 不可事後用 `end > start` 判定——夾到 start 之下的段會被誤判為 zero 而脫鏈。
    # 也必須移除 READ→zero 的段；舊版只 union table_read，會把已標 zero 的段
    # 重新鏈成實寬 span，造成 zero:true 與 end>start 的資料矛盾。
    table_read = {i for i, e in by_i.items() if e.get("zero") is False}
    table_zero = {i for i, e in by_i.items() if e.get("zero") is True}
    reads = sorted((reads_before - table_zero) | table_read)
    preserved_ends = {i: float(e["end"]) for i, e in by_i.items()
                      if e.get("preserve_end")}
    preserved_confirmed = set()
    for b, e in by_i.items():
        if not e.get("preserve_confirmed_boundary"):
            continue
        earlier = [a for a in reads if a < b]
        if not earlier:
            print(f"abort: preserve_confirmed_boundary 段 [{b}] 沒有前一 READ")
            sys.exit(2)
        a = earlier[-1]
        if not paras[a].get("confirmed") or paras[b].get("confirmed"):
            print(f"abort: preserve_confirmed_boundary {(a, b)} 必須是 confirmed→未 confirmed")
            sys.exit(2)
        if not e.get("note"):
            print(f"abort: preserve_confirmed_boundary 段 [{b}] 缺少音訊例外 note")
            sys.exit(2)
        preserved_confirmed.add((a, b))
    for i in preserved_ends:
        if by_i[i].get("zero") or by_i[i].get("end") is None:
            print(f"abort: preserve_end 段 [{i}] 必須是有明示 end 的非 zero READ")
            sys.exit(2)
        if not reads or i == reads[-1]:
            print(f"abort: preserve_end 不得用於末個 READ [{i}]")
            sys.exit(2)
        if not by_i[i].get("note"):
            print(f"abort: preserve_end 段 [{i}] 缺少音訊例外 note")
            sys.exit(2)
    for a, b in zip(reads, reads[1:]):
        if (a, b) in preserved_confirmed:
            continue  # 人工 end 不可侵犯；交疊／留縫由下方安全網逐對核准。
        if paras[a].get("confirmed") and paras[a]["end"] != paras[b]["start"]:
            print(f"abort: 鏈接 {(a, b)} 會改寫 confirmed 段 [{a}] 的 end；"
                  f"請在 [{b}] 明示 preserve_confirmed_boundary＋音訊 note，或重裁")
            sys.exit(2)
        if paras[a]["end"] != paras[b]["start"]:
            paras[a]["end"] = paras[b]["start"]
    if reads and dur:
        if paras[reads[-1]]["end"] != dur:
            paras[reads[-1]]["end"] = dur
    for i, end in preserved_ends.items():
        paras[i]["end"] = round(end, 3)

    # 安全網：鏈 pass 後若仍有負長度／未接上的 span，**不寫檔**並明確報出，
    # 免得靜靜把壞資料寫進 SoT（L18 r2 曾因此產生 703.65–703.00）。
    bad_span = [i for i, p in enumerate(paras) if p["end"] < p["start"]]
    if bad_span:
        print(f"abort: 鏈 pass 後出現負長度 span {[paras[i]['start'] for i in bad_span]}"
              f"（段 {bad_span}）—— table 的 start 互相衝突？")
        sys.exit(2)
    unlinked = [(a, b) for a, b in zip(reads, reads[1:])
                if paras[a]["end"] != paras[b]["start"]
                and a not in preserved_ends and (a, b) not in preserved_confirmed]
    if unlinked:
        print(f"abort: 鏈仍有破口 {unlinked}")
        sys.exit(2)
    if preserved_ends or preserved_confirmed:
        print(f"warn: 音訊例外 preserve_end {sorted(preserved_ends)}、"
              f"preserve_confirmed_boundary {sorted(preserved_confirmed)}；"
              "這些交疊／留縫已逐段記錄，不算鏈破口")

    def prev_read_end(i):
        for j in range(i - 1, -1, -1):
            if paras[j]["end"] > paras[j]["start"]:
                return paras[j]["end"]
        return 0.0

    for i, p in enumerate(paras):
        if i in confirmed_before:
            continue  # confirmed 零段錨點絕不動
        if p["end"] <= p["start"] and p.get("zero"):
            p["start"] = p["end"] = prev_read_end(i)

    # zero 錨重排後再驗 start 單調。既有違反可保留並警告（需人耳解除
    # confirmed-zero 鐵錨），但本次套用絕不可新增違反；否則整講不寫檔。
    monotonic_after = {i for i in range(1, len(paras))
                       if paras[i]["start"] < paras[i - 1]["start"]}
    new_inversions = sorted(monotonic_after - monotonic_before)
    if new_inversions:
        print(f"abort: 本次套用新增 start 倒序段 {new_inversions}"
              "（可能受 confirmed-zero 擋路；請重裁，不要硬修鏈）")
        sys.exit(2)
    if monotonic_after:
        print(f"warn: 保留既有 start 倒序段 {sorted(monotonic_after)}；需人工解除鐵錨後重修")

    # 驗證：非目標講次 byte-level 不變
    new_raw = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    doc2 = json.loads(new_raw)
    for n, l2 in doc2["lectures"].items():
        if n == args.lecture:
            continue
        old_raw = json.loads(raw)["lectures"][n]
        if json.dumps(old_raw, ensure_ascii=False, sort_keys=True) != \
                json.dumps(l2, ensure_ascii=False, sort_keys=True):
            print(f"abort: 講次 {n} 被意外變更")
            sys.exit(3)
    for i, p in enumerate(paras):
        if i in confirmed_before:
            assert json.dumps(p, ensure_ascii=False, sort_keys=True) \
                == confirmed_before[i], f"confirmed 段 [{i}] 被變更！"
        else:
            assert not p.get("confirmed"), "confirmed 被寫入！"
    assert not lec.get("reviewed"), "reviewed 被寫入！"

    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(new_raw, encoding="utf-8")
    tmp.replace(path)
    print(f"\n已寫 {path}（{len(changes)} 段變更；confirmed/reviewed 未動）")


if __name__ == "__main__":
    main()
