#!/usr/bin/env python3
"""把手動微調的 `audio_map/`、`audio_map2/` 起訖時間同步回 `qa2_data/`。

用法（repo 根目錄）：

    $PY tool/qa2/audio_tail/sync_from_maps.py            # 只預覽
    $PY tool/qa2/audio_tail/sync_from_maps.py --apply    # 寫入 qa2_data/

只改段落音訊的 start／end（最後一個 part 的 end），不改書稿、校對、目錄、標籤。
支援：
* 舊 map 的 `parts`（同一卡多段播放）；
* 跨多個音檔的舊時間軸 → 換算回各音檔內秒數；
* 舊 map 兩段合併成 qa2 一段（`legacy_redirects.json` 的 `merged`）→ 依序對應 parts；
* 舊 map 一段、qa2 依 wenda2 問題邊界拆成多段（`SPLIT_GROUPS`）→ 只同步最外圈
  start（第一段）與 end（最後一段），中間切點維持 qa2 的切法。

套用後請重建 wenda2_ebook 與 qa2，見 HANDOFF §4.1。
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

# 舊 map 仍是一張卡（一個連續範圍），qa2 已依 wenda2 問題邊界拆成兩段。
# 這裡記舊 map 的 question_id → qa2 的 [第一段, 第二段]。
# sync 會把舊卡的 start 寫到第一段開頭、end 寫到第二段結尾；兩段中間的切點不動。
SPLIT_GROUPS = {
    "question-d66f8ef6710f": ["question-d66f8ef6710f", "question-a8ff2ac83f25"],
    "question-afdc5decfa2c": ["question-afdc5decfa2c", "question-8cff82ff186d-2"],
    "question-8e039fad65cb": ["question-8e039fad65cb", "question-01d8bc9d7a2f"],
    "question-6b4d4b0d19da": ["question-6b4d4b0d19da", "question-2d1611c48721"],
    "question-f9d222ae15c3": ["question-f9d222ae15c3", "question-32424d9a0a63"],
    "question-adece2c8513c": ["question-adece2c8513c", "question-a0951a205496"],
}
SPLIT_MEMBERS = {qid for group in SPLIT_GROUPS.values() for qid in group}


def load_maps(map_dirs: tuple[Path, ...]) -> dict[str, dict]:
    entries: dict[str, dict] = {}
    for folder in map_dirs:
        for path in sorted(folder.glob("*.json")):
            if path.name in ("qid_to_sep_chapter.json", "toc.json"):
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or "sessions" not in data:
                continue
            for session in data["sessions"]:
                for order, seg in enumerate(session.get("segments", [])):
                    qid = seg.get("question_id")
                    if qid:
                        entries[qid] = {
                            "session": session,
                            "seg": seg,
                            "data": data,
                            "order": order,
                        }
    return entries


def load_merged(data_dir: Path) -> dict[str, str]:
    path = data_dir / "legacy_redirects.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("merged", {})


def convert_parts(old_session: dict, old_seg: dict, durations: dict[str, float]) -> list[dict] | None:
    """舊 map 的 start/end/parts（可能是多檔合併時間軸）→ 各音檔內的 parts。

    與 `tool/qa2/migrate/import_all.py::Importer.parts` 同一套換算規則：
    分檔場次以舊 map 的 `media_parts[].duration_est` 接時間軸，但跨到下一檔的
    前一檔結尾用實際音檔長度（qa2_data 的 `audio_files[].duration`）。
    """
    spans = old_seg.get("parts")
    if not spans:
        start, end = old_seg.get("start"), old_seg.get("end")
        if start is None or end is None:
            return None
        spans = [(start, end)]
    try:
        spans = [(round(float(a), 3), round(float(b), 3)) for a, b in spans]
    except (TypeError, ValueError):
        return None
    media = old_session.get("media_parts") or []
    if len(media) <= 1:
        name = old_session.get("audio_file") or (media[0].get("audio_file") if media else None)
        if not name:
            return None
        return [{"file": name, "start": a, "end": b} for a, b in spans]
    spans_meta = []
    for item in media:
        est = item.get("duration_est")
        if est is None:
            return None
        spans_meta.append({"file": item.get("audio_file"), "span": float(est)})
    out: list[dict] = []
    for a, b in spans:
        base = 0.0
        for i, item in enumerate(spans_meta):
            last = i == len(spans_meta) - 1
            lo, hi = max(a, base), (b if last else min(b, base + item["span"]))
            if hi - lo > 0.05:
                if not last and b > base + item["span"]:
                    end = durations.get(item["file"], item["span"])
                else:
                    end = hi - base
                out.append({"file": item["file"], "start": round(lo - base, 3), "end": round(end, 3)})
            base += item["span"]
    return out


def mark_tail(seg: dict, old_end: float, new_end: float, stamp: str) -> None:
    if abs(old_end - new_end) <= 1e-6:
        return
    tail = seg["audio"]["tail"]
    if tail is not None:
        tail["checked_at"] = stamp
        tail["suggested_end"] = None
        if new_end > tail["original_end"]:
            tail["original_end"] = new_end


def sync(data_dir: Path = DATA, map_dirs: tuple[Path, ...] = MAP_DIRS, *, apply: bool = False) -> dict:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    stats: Counter = Counter()
    changed: list[str] = []
    skipped: list[str] = []
    maps = load_maps(map_dirs)
    merged = load_merged(data_dir)

    sessions = []          # (path, session)
    qa_by_id: dict[str, tuple[Path, dict, dict]] = {}
    for path in sorted((data_dir / "segments").glob("*.json")):
        session = json.loads(path.read_text(encoding="utf-8"))
        sessions.append((path, session))
        for seg in session["segments"]:
            qa_by_id[seg["id"]] = (path, session, seg)

    # 舊 map 的每張卡要對到哪個 qa2 段落（含 legacy_redirects.merged 合併的舊卡）
    target_members: dict[str, list[dict]] = {}
    for qid, entry in maps.items():
        target = qid if qid in qa_by_id else merged.get(qid)
        if target not in qa_by_id:
            continue
        target_members.setdefault(target, []).append(entry)
    for members in target_members.values():
        members.sort(key=lambda e: e["order"])

    touched: set[Path] = set()

    def apply_parts(seg: dict, converted: list[dict], path: Path, cid: str) -> None:
        parts = seg["audio"]["parts"]
        if len(converted) != len(parts):
            stats["skipped_part_count"] += 1
            skipped.append(cid)
            return
        if any(c["file"] != p["file"] for c, p in zip(converted, parts)):
            stats["skipped_file"] += 1
            skipped.append(cid)
            return
        if any(not (0 <= c["start"] < c["end"]) for c in converted):
            stats["skipped_invalid"] += 1
            skipped.append(cid)
            return
        stats["checked"] += 1
        diff = any(
            abs(c["start"] - p["start"]) > 1e-6 or abs(c["end"] - p["end"]) > 1e-6
            for c, p in zip(converted, parts)
        )
        if not diff:
            stats["unchanged"] += 1
            return
        stats["changed"] += 1
        changed.append(cid)
        if apply:
            for i, (c, p) in enumerate(zip(converted, parts)):
                old_end = p["end"]
                p["start"], p["end"] = c["start"], c["end"]
                if i == len(parts) - 1:
                    mark_tail(seg, old_end, c["end"], stamp)
            touched.add(path)

    seen_split_first: set[str] = set()
    for path, session in sessions:
        durations = {f["file"]: float(f["duration"]) for f in session["audio_files"]}
        for seg in session["segments"]:
            parts = seg["audio"]["parts"]
            if not parts:
                stats["no_audio"] += 1
                continue
            cid = seg["id"]
            if cid in SPLIT_GROUPS:
                seen_split_first.add(cid)
                group = SPLIT_GROUPS[cid]
                if any(g not in qa_by_id for g in group):
                    stats["skipped_missing"] += 1
                    skipped.extend(group)
                    continue
                old = maps.get(cid)
                if old is None:
                    stats["skipped_missing"] += 1
                    skipped.extend(group)
                    continue
                converted = convert_parts(old["session"], old["seg"], durations)
                if not converted or len(converted) != 1:
                    stats["skipped_compat"] += 1
                    skipped.extend(group)
                    continue
                outer_start, outer_end = converted[0]["start"], converted[0]["end"]
                first = qa_by_id[group[0]][2]
                last = qa_by_id[group[-1]]
                first_parts, last_parts = first["audio"]["parts"], last[2]["audio"]["parts"]
                if converted[0]["file"] != first_parts[0]["file"] or converted[0]["file"] != last_parts[-1]["file"]:
                    stats["skipped_file"] += 1
                    skipped.extend(group)
                    continue
                if not (outer_start < first_parts[0]["end"] and
                        outer_end > last_parts[-1]["start"] and outer_start < outer_end):
                    stats["skipped_invalid"] += 1
                    skipped.extend(group)
                    continue
                stats["checked"] += len(group)
                first_changed = abs(outer_start - first_parts[0]["start"]) > 1e-6
                last_changed = abs(outer_end - last_parts[-1]["end"]) > 1e-6
                if not first_changed and not last_changed:
                    stats["unchanged"] += len(group)
                    continue
                if first_changed:
                    stats["changed"] += 1
                    changed.append(group[0])
                    if apply:
                        first_parts[0]["start"] = outer_start
                        touched.add(qa_by_id[group[0]][0])
                else:
                    stats["unchanged"] += 1
                if last_changed:
                    stats["changed"] += 1
                    changed.append(group[-1])
                    if apply:
                        old_end = last_parts[-1]["end"]
                        last_parts[-1]["end"] = outer_end
                        mark_tail(last[2], old_end, outer_end, stamp)
                        touched.add(last[0])
                else:
                    stats["unchanged"] += 1
                continue
            if cid in SPLIT_MEMBERS:
                # 非第一段由上面的 SPLIT_GROUPS 一起處理
                continue
            members = target_members.get(cid)
            if not members:
                stats["no_old_entry"] += 1
                continue
            converted: list[dict] = []
            ok = True
            for entry in members:
                out = convert_parts(entry["session"], entry["seg"], durations)
                if not out:
                    ok = False
                    break
                converted.extend(out)
            if not ok:
                stats["skipped_compat"] += 1
                skipped.append(cid)
                continue
            apply_parts(seg, converted, path, cid)

    if apply:
        for path, session in sessions:
            if path in touched:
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
        print(f"跳過 {len(result['skipped'])} 段（格式或切分無法自動對應）：")
        print("\n".join("  " + x for x in result["skipped"]))
    if not args.apply and result["changed"]:
        print("加 --apply 才會寫入 qa2_data/。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
