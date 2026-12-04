#!/usr/bin/env python3
"""Per-item durable root/independent review checkpoints.

Uses progress_checkpoint.py atomic writes. A review row contains i, verdict
(accept/replace/note_fix), reason and raw_context_rechecked. replace also
requires start and adjudication_note so the full work table stays consistent.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone, timedelta
from pathlib import Path

from progress_checkpoint import ROOT, load, sha, atomic_json, paths

TZ = timezone(timedelta(hours=8))


def review_paths(series, progress):
    return ROOT / progress["work_table"], ROOT / progress["review_work"]


def validate_review(sot, progress, review):
    """Validate the durable review prefix and return the next adjudication row."""
    completed = [row.get("i") for row in review]
    union = progress["review_union_indices"]
    if completed != union[:len(review)]:
        raise ValueError("review work is not a gapless prefix of review_union_indices")
    if completed != progress["review_completed_indices"]:
        raise ValueError("review work and progress completed indices disagree")
    if progress["review_pending_indices"] != union[len(review):]:
        raise ValueError("review pending indices disagree with the work table")
    expected_next = union[len(review)] if len(review) < len(union) else None
    if progress["review_next_i"] != expected_next:
        raise ValueError("review_next_i disagrees with the work table")
    if expected_next is None:
        return None
    work = load(ROOT / progress["work_table"])
    by_index = {row["i"]: row for row in work}
    adjudication = by_index.get(expected_next)
    if adjudication is None:
        raise ValueError(f"adjudication work has no paragraph {expected_next}")
    paragraph = sot["lectures"][str(progress["current_lecture"])]["paragraphs"][expected_next]
    if adjudication.get("pid") != paragraph.get("pid"):
        raise ValueError(f"pid mismatch at review paragraph {expected_next}")
    return adjudication, paragraph


def inspect(series):
    sot_path, progress_path = paths(series)
    sot, progress = load(sot_path), load(progress_path)
    work_path, review_path = review_paths(series, progress)
    review = load(review_path)
    result = validate_review(sot, progress, review)
    sot_sha = sha(sot_path)
    output = {
        "series": series,
        "lecture": progress["current_lecture"],
        "status": progress["status"],
        "SoT_sha256": sot_sha,
        "baseline_sha256_matches": sot_sha == progress.get("baseline", {}).get("current_SoT_sha256"),
        "review_completed": len(review),
        "review_total": len(progress["review_union_indices"]),
        "review_next_i": progress["review_next_i"],
        "review_pending_indices": progress["review_pending_indices"],
        "work_table_sha256": sha(work_path),
        "review_work_sha256": sha(review_path),
        "readback_valid": True,
    }
    if result is not None:
        adjudication, paragraph = result
        output["next_paragraph"] = {
            key: paragraph.get(key) for key in ("pid", "text", "start", "end", "zero")
        }
        output["next_adjudication_start"] = adjudication["start"]
    print(json.dumps(output, ensure_ascii=False, indent=2))


def commit(args):
    sot_path, progress_path = paths(args.series)
    sot, progress = load(sot_path), load(progress_path)
    work_path, review_path = review_paths(progress=progress, series=args.series)
    work, review = load(work_path), load(review_path)
    row = load(Path(args.record))
    result = validate_review(sot, progress, review)
    expected_sot_sha = progress.get("baseline", {}).get("current_SoT_sha256")
    if expected_sot_sha and sha(sot_path) != expected_sot_sha:
        raise ValueError("SoT changed since the durable baseline; reconcile pid/text before review")
    pending = progress["review_pending_indices"]
    if not pending or result is None:
        raise ValueError("no pending review item")
    expected = pending[0]
    before = {
        "SoT_sha256": sha(sot_path),
        "baseline_sha256_matches": True,
        "work_table_sha256_before": sha(work_path),
        "review_work_sha256_before": sha(review_path),
        "verified_review_entries": len(review),
        "actual_review_resume_i": expected,
        "actual_resume_pid": result[0]["pid"],
        "sequential": True,
        "pid_match": True,
        "readback_valid": True,
    }
    if row.get("i") != expected:
        raise ValueError(f"review record must be i={expected}")
    verdict = row.get("verdict")
    if verdict not in ("accept", "replace", "note_fix"):
        raise ValueError("invalid verdict")
    if not row.get("reason") or row.get("raw_context_rechecked") is not True:
        raise ValueError("review requires reason and raw_context_rechecked:true")
    row.setdefault("mode", progress["review_mode"])
    by_index = {item["i"]: item for item in work}
    adjudication = by_index.get(expected)
    if adjudication is None:
        raise ValueError(f"adjudication work has no paragraph {expected}")
    amendment = None
    if verdict == "replace":
        if not isinstance(row.get("start"), (int, float)) or not row.get("adjudication_note"):
            raise ValueError("replace requires finite start and adjudication_note")
        duration = sot["lectures"][str(progress["current_lecture"])]["duration"]
        if not 0 <= row["start"] <= duration:
            raise ValueError("replacement start outside duration")
        amendment = {
            "at": datetime.now(TZ).isoformat(), "i": expected,
            "previous_start": adjudication["start"], "new_start": row["start"],
            "source": "root_review" if progress["review_mode"].startswith("root_only") else "independent_review",
        }
        adjudication["start"] = row["start"]
        adjudication["note"] = row["adjudication_note"]
        if "conf" in row:
            adjudication["conf"] = row["conf"]
        atomic_json(work_path, work)
        saved = {item["i"]: item for item in load(work_path)}.get(expected)
        if saved != adjudication:
            raise ValueError("adjudication replacement readback mismatch")
    elif verdict == "note_fix":
        if not row.get("adjudication_note"):
            raise ValueError("note_fix requires adjudication_note")
        adjudication["note"] = row["adjudication_note"]
        atomic_json(work_path, work)
        saved = {item["i"]: item for item in load(work_path)}.get(expected)
        if saved is None or saved["note"] != row["adjudication_note"]:
            raise ValueError("adjudication note fix readback mismatch")

    atomic_json(review_path, review + [row])
    if load(review_path)[-1] != row:
        raise ValueError("review readback mismatch")
    now = datetime.now(TZ).isoformat()
    progress["review_completed_indices"] = progress["review_completed_indices"] + [expected]
    progress["review_pending_indices"] = pending[1:]
    progress["review_next_i"] = pending[1] if len(pending) > 1 else None
    progress["review_work_sha256"] = sha(review_path)
    progress["work_table_sha256"] = sha(work_path)
    progress["updated_at"] = now
    progress["last_reviewed_i"] = expected
    progress["last_checkpoint_at"] = now
    progress["readback_valid"] = True
    if args.resume:
        progress["resumed_at"] = now
        before["work_table_sha256_after"] = sha(work_path)
        before["review_work_sha256_after"] = sha(review_path)
        progress["resume_check"] = before
    if amendment:
        progress.setdefault("amendments", []).append({**amendment, "work_table_sha256": sha(work_path)})
    history = progress.setdefault("review_batch_history", [])
    if history and history[-1].get("count", 0) < 6:
        batch = history[-1]
        batch["count"] += 1
        batch.setdefault("indices", []).append(expected)
    else:
        batch = {"indices": [expected], "count": 1}
        history.append(batch)
    batch[verdict] = batch.get(verdict, 0) + 1
    batch["readback_valid"] = True
    if not pending[1:]:
        progress["review_complete"] = True
        progress["status"] = f"lecture_{progress['current_lecture']}_review_merge_pending"
        progress["next_action"] = "finalize_review_and_adjudication_then_sandbox"
    else:
        progress["next_action"] = f"root_review_i_{pending[1]}"
    atomic_json(progress_path, progress)
    check = load(progress_path)
    if check["review_completed_indices"][-1] != expected or check["review_work_sha256"] != sha(review_path):
        raise ValueError("progress review readback mismatch")
    print(json.dumps({
        "ok": True, "reviewed_i": expected, "verdict": verdict,
        "review_next_i": check["review_next_i"], "review_completed": len(check["review_completed_indices"]),
        "review_total": len(check["review_union_indices"]), "work_table_sha256": sha(work_path),
        "review_work_sha256": sha(review_path), "readback_valid": True,
    }, ensure_ascii=False))


def amend_last(args):
    """Amend only the latest review row, preserving the sequential resume point."""
    sot_path, progress_path = paths(args.series)
    sot, progress = load(sot_path), load(progress_path)
    work_path, review_path = review_paths(progress=progress, series=args.series)
    work, review = load(work_path), load(review_path)
    validate_review(sot, progress, review)
    expected_sot_sha = progress.get("baseline", {}).get("current_SoT_sha256")
    if expected_sot_sha and sha(sot_path) != expected_sot_sha:
        raise ValueError("SoT changed since the durable baseline; reconcile pid/text before amendment")
    if not review:
        raise ValueError("no completed review row to amend")
    row = load(Path(args.record))
    previous_review = review[-1]
    expected = previous_review["i"]
    if row.get("i") != expected or row.get("verdict") != "replace":
        raise ValueError(f"amendment must be a replace record for latest review i={expected}")
    if not row.get("reason") or not row.get("adjudication_note") or row.get("raw_context_rechecked") is not True:
        raise ValueError("amendment requires reason, adjudication_note and raw_context_rechecked:true")
    if not isinstance(row.get("start"), (int, float)) or not math.isfinite(row["start"]):
        raise ValueError("amendment requires a finite start")
    duration = sot["lectures"][str(progress["current_lecture"])]["duration"]
    if not 0 <= row["start"] <= duration:
        raise ValueError("amendment start outside duration")
    by_index = {item["i"]: item for item in work}
    adjudication = by_index.get(expected)
    if adjudication is None:
        raise ValueError(f"adjudication work has no paragraph {expected}")
    previous_start = adjudication["start"]
    adjudication["start"] = row["start"]
    adjudication["note"] = row["adjudication_note"]
    if "conf" in row:
        if not isinstance(row["conf"], (int, float)) or not math.isfinite(row["conf"]):
            raise ValueError("amendment conf must be finite")
        adjudication["conf"] = row["conf"]
    amended_review = dict(previous_review)
    for key in ("verdict", "start", "reason", "adjudication_note", "raw_context_rechecked"):
        amended_review[key] = row[key]
    if "conf" in row:
        amended_review["conf"] = row["conf"]
    amended_review["amended_at"] = datetime.now(TZ).isoformat()
    atomic_json(work_path, work)
    if {item["i"]: item for item in load(work_path)}.get(expected) != adjudication:
        raise ValueError("amended adjudication readback mismatch")
    atomic_json(review_path, review[:-1] + [amended_review])
    if load(review_path)[-1] != amended_review:
        raise ValueError("amended review readback mismatch")
    now = datetime.now(TZ).isoformat()
    progress["work_table_sha256"] = sha(work_path)
    progress["review_work_sha256"] = sha(review_path)
    progress["updated_at"] = now
    progress["last_checkpoint_at"] = now
    progress["readback_valid"] = True
    progress.setdefault("post_validation_amendments", []).append({
        "at": now, "i": expected, "previous_start": previous_start,
        "new_start": row["start"], "reason": row["reason"],
        "work_table_sha256": sha(work_path), "review_work_sha256": sha(review_path),
    })
    atomic_json(progress_path, progress)
    check = load(progress_path)
    if check["work_table_sha256"] != sha(work_path) or check["review_work_sha256"] != sha(review_path):
        raise ValueError("amendment progress readback SHA mismatch")
    print(json.dumps({
        "ok": True, "amended_i": expected, "previous_start": previous_start,
        "new_start": row["start"], "review_next_i": check["review_next_i"],
        "work_table_sha256": sha(work_path), "review_work_sha256": sha(review_path),
        "readback_valid": True,
    }, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("inspect", "commit", "amend"))
    ap.add_argument("--series", required=True)
    ap.add_argument("--record")
    ap.add_argument("--resume", action="store_true", help="record this session's verified review resume point")
    args = ap.parse_args()
    if args.command == "inspect":
        inspect(args.series)
    elif args.command == "commit":
        if not args.record:
            ap.error("commit requires --record")
        commit(args)
    else:
        if not args.record:
            ap.error("amend requires --record")
        amend_last(args)


if __name__ == "__main__":
    main()
