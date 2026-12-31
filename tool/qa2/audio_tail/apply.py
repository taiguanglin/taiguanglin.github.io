#!/usr/bin/env python3
"""把結尾修剪的候選值寫進 `qa2_data/segments/`，或全部還原。

  apply.py apply    讀 build/candidates.json，寫入新結尾與 `audio.tail`（可重跑）
  apply.py revert   依 `tail.original_end` 全部還原
  apply.py check    驗收：起點不變、結尾只往前收、不越過下一段、分級完整

只改每段最後一個區間的結尾。使用者確認過的（`tail.checked_at` 有值）一律不動。
重跑 `migrate/import_all.py` 會清掉修剪結果，之後再跑一次 apply 即可。
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tool/qa2/schema"))
import canonical  # noqa: E402

SCHEMA = canonical.load_schema("segments")
SEGMENTS = REPO / "qa2_data/segments"
CANDIDATES = Path(__file__).resolve().parent / "build/candidates.json"
LONG = 8.0          # 提前超過這麼多秒的列出複查


def sessions(folder):
    for path in sorted(folder.glob("*.json")):
        yield path, json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.write_text(canonical.dumps(data, SCHEMA), encoding="utf-8")


def apply(folder, rows):
    rows = {r["id"]: r for r in rows}
    count = Counter()
    for path, data in sessions(folder):
        changed = False
        for seg in data["segments"]:
            audio, row = seg["audio"], rows.get(seg["id"])
            if not audio["parts"]:
                continue
            last, tail = audio["parts"][-1], audio["tail"] or {}
            if tail.get("checked_at"):
                count["使用者已確認，略過"] += 1
                continue
            if row is None:
                count["沒有候選值"] += 1
                continue
            original = tail.get("original_end", last["end"])
            if (row["file"], row["start"]) != (last["file"], last["start"]) or row["old_end"] > original + 1e-6:
                count["起訖已改，候選值過期"] += 1
                continue
            last["end"] = min(row["end"], original)
            audio["tail"] = {"original_end": original, "tier": row["tier"],
                             "suggested_end": row["suggested"], "checked_at": None}
            count[row["tier"]] += 1
            changed = True
        if changed:
            save(path, data)
    return count


def revert(folder):
    count = 0
    for path, data in sessions(folder):
        changed = False
        for seg in data["segments"]:
            tail = seg["audio"]["tail"]
            if tail and not tail["checked_at"]:
                seg["audio"]["parts"][-1]["end"] = tail["original_end"]
                seg["audio"]["tail"] = None
                count, changed = count + 1, True
        if changed:
            save(path, data)
    return count


def check(folder, need_all=True):
    errors, long, tiers = [], [], Counter()
    for _, data in sessions(folder):
        starts = {}
        for seg in data["segments"]:
            for part in seg["audio"]["parts"]:
                starts.setdefault(part["file"], []).append(part["start"])
        for seg in data["segments"]:
            parts, tail = seg["audio"]["parts"], seg["audio"]["tail"]
            name = f"{data['session_id']} #{seg['seq']} {seg['id']}"
            if not parts:
                if tail:
                    errors.append(f"{name}：沒有音訊卻有修剪紀錄")
                continue
            if not tail:
                if need_all:
                    errors.append(f"{name}：尚未分級")
                continue
            last = parts[-1]
            tiers[tail["tier"]] += 1
            if not last["start"] < last["end"] <= tail["original_end"] + 1e-6:
                errors.append(f"{name}：結尾不在起點與原結尾之間")
            following = min((s for s in starts[last["file"]] if s > last["start"]), default=None)
            if following is not None and last["end"] > following + 1e-6:
                errors.append(f"{name}：結尾越過下一段起點")
            if tail["original_end"] - last["end"] > LONG:
                long.append(f"{name}：提前 {tail['original_end'] - last['end']:.1f} 秒（{tail['tier']}）")
    return errors, long, tiers


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["apply", "revert", "check"])
    parser.add_argument("--partial", action="store_true", help="check：允許還有段落沒分級")
    args = parser.parse_args()
    if args.command == "apply":
        print(dict(apply(SEGMENTS, json.loads(CANDIDATES.read_text(encoding="utf-8")))))
    elif args.command == "revert":
        print("還原", revert(SEGMENTS), "段")
    else:
        errors, long, tiers = check(SEGMENTS, not args.partial)
        print(dict(tiers), "；提前超過 8 秒", len(long))
        print("\n".join(long + ["錯誤 " + e for e in errors[:50]]))
        print("通過" if not errors else f"未通過 {len(errors)}")
        sys.exit(bool(errors))


if __name__ == "__main__":
    main()
