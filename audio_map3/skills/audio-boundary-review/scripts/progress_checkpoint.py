#!/usr/bin/env python3
"""Durable per-paragraph checkpoints for audio-boundary-review.

Run from any directory. `inspect` validates the durable resume point. `commit`
appends exactly one adjudication row, atomically writes work + progress, and
reads both back. A crash between the two writes is recoverable from the work
table, as documented in SKILL.md §0.1.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[4]
TZ = timezone(timedelta(hours=8))
STAGE_KEYS = [
    "review_work_sha256", "review_batch_history", "review_summary", "amendments",
    "review_complete", "final_review", "final_review_sha256", "final_table_sha256",
    "structural", "sandbox", "earcheck", "sandbox_rejections", "sandbox_sha256",
    "structural_sha256", "review_union_indices", "last_reviewed_i",
]


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        mode = (path.stat().st_mode & 0o777) if path.exists() else 0o644
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, path)
        dir_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def paths(series: str):
    reports = ROOT / "tool/jiangjing_para_map/reports"
    return (
        ROOT / f"audio_map3/{series}.json",
        reports / f"{series}_audio_boundary_progress.json",
    )


def adjustable_indices(lecture, progress):
    """Return actual paragraph indices in their required adjudication order."""
    paragraphs = lecture["paragraphs"]
    bounds = progress.get("adjustable_range")
    first = bounds["first"] if bounds else 0
    last = bounds["last"] if bounds else len(paragraphs) - 1
    return [
        i for i in range(first, last + 1)
        if paragraphs[i].get("confirmed") is not True
    ]


def validate_work(sot, progress, work):
    lecture_n = progress["current_lecture"]
    lecture = sot["lectures"][str(lecture_n)]
    paragraphs = lecture["paragraphs"]
    eligible = adjustable_indices(lecture, progress)
    if len(work) > len(eligible):
        raise ValueError("work has more rows than adjustable paragraphs")
    indices = [row.get("i") for row in work]
    expected_prefix = eligible[:len(work)]
    if indices != expected_prefix:
        raise ValueError(
            f"work indices are not a gapless adjustable prefix: {indices}; "
            f"expected {expected_prefix}"
        )
    for pos, row in enumerate(work):
        i = row["i"]
        para = paragraphs[i]
        if row.get("pid") != para["pid"]:
            raise ValueError(f"pid mismatch at work[{pos}] (paragraph {i})")
        if para.get("confirmed") is True:
            raise ValueError(f"confirmed paragraph was adjudicated: {i}")
        for key in ("start", "zero", "conf", "method", "note"):
            if key not in row:
                raise ValueError(f"work[{pos}] lacks {key}")
        if not isinstance(row["zero"], bool):
            raise ValueError(f"work[{pos}].zero is not boolean")
        for key in ("start", "conf"):
            if not isinstance(row[key], (int, float)) or not math.isfinite(row[key]):
                raise ValueError(f"work[{pos}].{key} is not finite")
        if "old_start" in row and row["old_start"] != para.get("start"):
            raise ValueError(f"old_start mismatch at paragraph {i}")
    next_i = eligible[len(work)] if len(work) < len(eligible) else None
    return lecture, next_i


def inspect(series: str):
    sot_path, progress_path = paths(series)
    sot, progress = load(sot_path), load(progress_path)
    work_path = ROOT / progress["work_table"]
    work = load(work_path)
    lecture, next_i = validate_work(sot, progress, work)
    expected = [row["i"] for row in work]
    if progress.get("completed_indices") != expected or progress.get("next_i") != next_i:
        raise ValueError("progress pointer disagrees with gapless adjustable work table; repair from work table")
    sot_sha = sha(sot_path)
    result = {
        "series": series,
        "lecture": progress["current_lecture"],
        "audio": lecture["audio"],
        "SoT_sha256": sot_sha,
        "baseline_sha256": progress.get("baseline", {}).get("sha256"),
        "baseline_sha256_matches": sot_sha == progress.get("baseline", {}).get("current_SoT_sha256"),
        "work_table": str(work_path.relative_to(ROOT)),
        "work_table_sha256": sha(work_path),
        "verified_entries": len(work),
        "adjustable_total": len(adjustable_indices(lecture, progress)),
        "paragraph_count": len(lecture["paragraphs"]),
        "next_i": next_i,
    }
    if next_i is not None:
        p = lecture["paragraphs"][next_i]
        result["next_paragraph"] = {k: p.get(k) for k in ("pid", "text", "start", "end", "zero")}
    print(json.dumps(result, ensure_ascii=False, indent=2))


def commit(args):
    sot_path, progress_path = paths(args.series)
    sot, progress = load(sot_path), load(progress_path)
    work_path = ROOT / progress["work_table"]
    work = load(work_path)
    lecture, next_i = validate_work(sot, progress, work)
    if next_i is None:
        raise ValueError("lecture initial adjudication is already complete")
    expected_sot_sha = progress.get("baseline", {}).get("current_SoT_sha256")
    if expected_sot_sha and sha(sot_path) != expected_sot_sha:
        raise ValueError("SoT changed since the durable baseline; reconcile pid/text before committing")
    row = load(Path(args.record))
    para = lecture["paragraphs"][next_i]
    if row.get("i") != next_i or row.get("pid") != para["pid"]:
        raise ValueError(f"record must be i={next_i}, pid={para['pid']}")
    if para.get("confirmed") is True:
        raise ValueError("refusing to adjudicate confirmed paragraph")
    candidate = work + [row]
    validate_work(sot, progress, candidate)
    if not (0 <= row["start"] <= lecture["duration"]):
        raise ValueError("start outside audio duration")

    before = {
        "SoT_sha256": sha(sot_path),
        "work_table_sha256_before": sha(work_path),
        "verified_entries": len(work),
        "actual_resume_i": next_i,
        "actual_resume_pid": para["pid"],
        "sequential": True,
        "pid_match": True,
        "readback_valid": True,
    }
    if args.reset_stale_review:
        if progress.get("review_completed_indices"):
            raise ValueError("refusing to clear non-empty review progress")
        progress["progress_repair"] = {
            "at": datetime.now(TZ).isoformat(),
            "reason": "Removed previous lecture's stale top-level review fields; lecture_history is unchanged.",
            "cleared_fields": STAGE_KEYS + ["review_criteria"],
        }
        for key in STAGE_KEYS + ["review_criteria"]:
            progress.pop(key, None)
        progress["review_pending_indices"] = []
        progress["review_next_i"] = None

    atomic_json(work_path, candidate)
    work_after = load(work_path)
    validate_work(sot, progress, work_after)
    if work_after[-1] != row:
        raise ValueError("work readback does not equal committed row")

    now = datetime.now(TZ).isoformat()
    eligible = adjustable_indices(lecture, progress)
    following_i = eligible[len(candidate)] if len(candidate) < len(eligible) else None
    progress["next_i"] = following_i
    progress["completed_indices"] = [r["i"] for r in candidate]
    progress["current_paragraph_count"] = len(lecture["paragraphs"])
    progress["last_completed_i"] = next_i
    progress["last_checkpoint_at"] = now
    progress["updated_at"] = now
    progress["readback_valid"] = True
    progress["work_table_sha256"] = sha(work_path)
    progress["next_action"] = (
        f"adjudicate_paragraph_{following_i}" if following_i is not None
        else "initial_adjudication_complete_start_root_review"
    )
    if args.resume:
        progress["resumed_at"] = now
        before["work_table_sha256_after"] = sha(work_path)
        progress["resume_check"] = before

    batches = progress.setdefault("batch_history", [])
    if batches and batches[-1].get("count", 0) < 6 and batches[-1].get("hi") == next_i - 1:
        batch = batches[-1]
        batch["hi"] = next_i
        batch["count"] += 1
    else:
        batch = {"lo": next_i, "hi": next_i, "count": 1}
        batches.append(batch)
    batch["readback_valid"] = True
    if args.high_risk:
        flagged = batch.setdefault("high_risk", [])
        if next_i not in flagged:
            flagged.append(next_i)
            flagged.sort()

    atomic_json(progress_path, progress)
    check = load(progress_path)
    if check["next_i"] != following_i or check["completed_indices"] != [r["i"] for r in candidate]:
        raise ValueError("progress readback pointer mismatch")
    if check["work_table_sha256"] != sha(work_path):
        raise ValueError("progress readback work SHA mismatch")
    print(json.dumps({
        "ok": True, "lecture": progress["current_lecture"], "committed_i": next_i,
        "next_i": following_i, "work_table_sha256": sha(work_path),
        "progress_sha256": sha(progress_path), "readback_valid": True,
    }, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("inspect", "commit"))
    ap.add_argument("--series", required=True)
    ap.add_argument("--record", help="JSON file containing exactly one new adjudication row")
    ap.add_argument("--high-risk", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--reset-stale-review", action="store_true")
    args = ap.parse_args()
    if args.command == "inspect":
        inspect(args.series)
    else:
        if not args.record:
            ap.error("commit requires --record")
        commit(args)


if __name__ == "__main__":
    main()
