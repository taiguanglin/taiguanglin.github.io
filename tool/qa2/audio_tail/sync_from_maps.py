#!/usr/bin/env python3
"""把手動微調的 `audio_map/`、`audio_map2/` 起訖時間同步回 `qa2_data/`。

用法（repo 根目錄）：

    $PY tool/qa2/audio_tail/sync_from_maps.py            # 只預覽
    $PY tool/qa2/audio_tail/sync_from_maps.py --apply    # 寫入 qa2_data/

只改段落音訊的 start／end（最後一個 part 的 end），不改書稿、校對、目錄、標籤。
舊 map 與 qa2 的切分不同（qa2 拆分／合併段，或 qa2 有多個 parts）會列出並跳過，
不會用舊 map 覆蓋 qa2 的切分結果。套用後請重建 wenda2_ebook 與 qa2，見 HANDOFF。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tool/qa2/schema"))
import canonical  # noqa: E402

SCHEMA = canonical.load_schema("segments")
DATA = REPO / "qa2_data"
MAP_DIRS = (REPO / "audio_map", REPO / "audio_map2")
# 這些段在 qa2 已依 wenda2 問題邊界重切，與舊 map 的 end 不同；不可自動同步。
SPLIT_DIFF = {
    "question-21d6bb0c8205",
    "question-d66f8ef6710f",
    "question-afdc5decfa2c",
    "question-8e039fad65cb",
    "question-6b4d4b0d19da",
    "question-f9d222ae15c3",
    "question-adece2c8513c",
}


def load_maps(map_dirs: tuple[Path, ...]) -> dict[str, tuple[dict, dict, dict]]:
    entries: dict[str, tuple[dict, dict, dict]] = {}
    for folder in map_dirs:
        for path in sorted(folder.glob("*.json")):
            if path.name in ("qid_to_sep_chapter.json", "toc.json"):
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or "sessions" not in data:
                continue
            for session in data["sessions"]:
                for seg in session.get("segments", []):
                    qid = seg.get("question_id")
                    if qid:
                        entries[qid] = (session, seg, data)
    return entries


def local_range(session: dict, seg: dict, part_file: str) -> tuple[float, float] | None:
    """舊 map 的 start/end（可能為多檔合併時間軸）換算成 qa2 單一音檔內秒數。"""
    if seg.get("start") is None or seg.get("end") is None or "parts" in seg:
        return None
    media = session.get("media_parts") or []
    if len(media) <= 1:
        if media and media[0].get("audio_file") != part_file:
            return None
        offset = 0.0
    else:
        idx = next((i for i, m in enumerate(media) if m.get("audio_file") == part_file), None)
        if idx is None:
            return None
        if any(m.get("duration_est") is None for m in media[:idx]):
            return None
        offset = sum(float(m["duration_est"]) for m in media[:idx])
    return round(float(seg["start"]) - offset, 3), round(float(seg["end"]) - offset, 3)


def sync(data_dir: Path = DATA, map_dirs: tuple[Path, ...] = MAP_DIRS, *, apply: bool = False) -> dict:
    maps = load_maps(map_dirs)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    stats: Counter = Counter()
    changed: list[str] = []
    skipped: list[str] = []
    for path in sorted((data_dir / "segments").glob("*.json")):
        session = json.loads(path.read_text(encoding="utf-8"))
        touched = False
        for seg in session["segments"]:
            parts = seg["audio"]["parts"]
            if not parts:
                stats["no_audio"] += 1
                continue
            cid = seg["id"]
            if cid not in maps:
                stats["no_old_entry"] += 1
                continue
            if len(parts) > 1 or cid in SPLIT_DIFF:
                stats["skipped_split"] += 1
                skipped.append(cid)
                continue
            old_session, old_seg, _ = maps[cid]
            part = parts[0]
            converted = local_range(old_session, old_seg, part["file"])
            if converted is None:
                stats["skipped_compat"] += 1
                skipped.append(cid)
                continue
            start, end = converted
            if not (0 <= start < end):
                stats["skipped_invalid"] += 1
                skipped.append(cid)
                continue
            stats["checked"] += 1
            if abs(part["start"] - start) < 1e-6 and abs(part["end"] - end) < 1e-6:
                stats["unchanged"] += 1
                continue
            stats["changed"] += 1
            changed.append(cid)
            if apply:
                old_end = part["end"]
                part["start"] = start
                part["end"] = end
                tail = seg["audio"]["tail"]
                if tail is not None and abs(old_end - end) > 1e-6:
                    tail["checked_at"] = stamp
                    tail["suggested_end"] = None
                    if end > tail["original_end"]:
                        tail["original_end"] = end
                touched = True
        if apply and touched:
            path.write_text(canonical.dumps(session, SCHEMA), encoding="utf-8")
    return {"stats": stats, "changed": changed, "skipped": sentinel_sorted(skipped)}


def sentinel_sorted(values: list[str]) -> list[str]:
    return sorted(set(values))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="寫入 qa2_data/；未加時只預覽")
    args = parser.parse_args()
    result = sync(apply=args.apply)
    stats = result["stats"]
    print(f"可對照 {stats['checked']} 段；已一致 {stats['unchanged']}；"
          f"{'已更新' if args.apply else '待更新'} {stats['changed']} 段")
    if result["changed"] and not args.apply:
        print("預覽變更：", "、".join(result["changed"][:20]) + ("…" if len(result["changed"]) > 20 else ""))
    if result["skipped"]:
        print(f"跳過 {len(result['skipped'])} 段（qa2 切分與舊 map 不同，需另處理）：")
        print("\n".join("  " + x for x in result["skipped"]))
    if not args.apply and result["changed"]:
        print("加 --apply 才會寫入 qa2_data/。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
