#!/usr/bin/env python3
"""Per-item durable root/independent review checkpoints.

Uses progress_checkpoint.py atomic writes. A review row contains i, verdict
(accept/replace/note_fix), reason and raw_context_rechecked. replace also
requires start and adjudication_note so the full work table stays consistent.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

from progress_checkpoint import ROOT, load, sha, atomic_json, paths

TZ = timezone(timedelta(hours=8))


def review_paths(series, progress):
    return ROOT / progress["work_table"], ROOT / progress["review_work"]


def inspect(series):
    _, progress_path = paths(series)
    progress = load(progress_path)
    work_path, review_path = review_paths(series, progress)
    review = load(review_path)
    completed = [r["i"] for r in review]
    if completed != progress["review_completed_indices"]:
        raise ValueError("review work and progress completed indices disagree")
    print(json.dumps({
        "series": series,
        "lecture": progress["current_lecture"],
        "status": progress["status"],
        "review_completed": len(completed),
        "review_total": len(progress["review_union_indices"]),
        "review_next_i": progress["review_next_i"],
        "review_pending_indices": progress["review_pending_indices"],
        "work_table_sha256": sha(work_path),
        "review_work_sha256": sha(review_path),
    }, ensure_ascii=False, indent=2))


def commit(args):
    sot_path, progress_path = paths(args.series)
    sot, progress = load(sot_path), load(progress_path)
    work_path, review_path = review_paths(progress=progress, series=args.series)
    work, review = load(work_path), load(review_path)
    row = load(Path(args.record))
    pending = progress["review_pending_indices"]
    if not pending:
        raise ValueError("no pending review item")
    expected = pending[0]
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("inspect", "commit"))
    ap.add_argument("--series", required=True)
    ap.add_argument("--record")
    args = ap.parse_args()
    if args.command == "inspect":
        inspect(args.series)
    else:
        if not args.record:
            ap.error("commit requires --record")
        commit(args)


if __name__ == "__main__":
    main()
