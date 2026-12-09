#!/usr/bin/env python3
"""Protect golden and verify one Lengyanjing adjudicated lecture.

Compares a baseline SoT with a candidate SoT, checks exact table coverage,
confirmed/reviewed/pid/text protection, non-target canonical identity, finite
monotonic spans, zero consistency and the READ chain. Exits nonzero when any
check fails. This script never modifies either JSON file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canon(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--candidate", default=str(ROOT / "audio_map3/lengyanjing.json"))
    ap.add_argument("--table", required=True)
    ap.add_argument("--lecture", type=int, required=True)
    ap.add_argument("--first", type=int)
    ap.add_argument("--last", type=int)
    ap.add_argument("--out", required=True)
    ap.add_argument("--require-clean", action="store_true")
    args = ap.parse_args()
    before = load(args.baseline)
    after = load(args.candidate)
    table = load(args.table)
    n = str(args.lecture)
    old_lecture = before["lectures"][n]
    new_lecture = after["lectures"][n]
    old_paras = old_lecture["paragraphs"]
    new_paras = new_lecture["paragraphs"]
    indices = [row["i"] for row in table]
    first = 0 if args.first is None else args.first
    last = len(old_paras) - 1 if args.last is None else args.last
    expected = [i for i, p in enumerate(old_paras) if first <= i <= last and not p.get("confirmed")]
    checks = {}
    checks["table_exact_unconfirmed_coverage"] = indices == expected and len(indices) == len(set(indices))
    checks["non_target_canonical_identical"] = all(canon(lecture) == canon(after["lectures"].get(key)) for key, lecture in before["lectures"].items() if key != n)
    checks["pid_text_unchanged"] = all(old["pid"] == new["pid"] and old["text"] == new["text"] for old, new in zip(old_paras, new_paras)) and len(old_paras) == len(new_paras)
    checks["reviewed_unchanged"] = old_lecture.get("reviewed") == new_lecture.get("reviewed")
    confirmed = [i for i, p in enumerate(old_paras) if p.get("confirmed")]
    checks["confirmed_byte_identical"] = all(canon(old_paras[i]) == canon(new_paras[i]) for i in confirmed)
    checks["no_confirmed_added"] = all(not p.get("confirmed") for i, p in enumerate(new_paras) if i not in confirmed)
    checks["all_numbers_finite"] = all(isinstance(p[k], (int, float)) and math.isfinite(p[k]) for p in new_paras for k in ("start", "end", "conf"))
    old_inversions = {i for i in range(1, len(old_paras)) if old_paras[i]["start"] < old_paras[i-1]["start"]}
    new_inversions = {i for i in range(1, len(new_paras)) if new_paras[i]["start"] < new_paras[i-1]["start"]}
    checks["no_new_start_inversions"] = not (new_inversions - old_inversions)
    negative = [i for i, p in enumerate(new_paras) if p["end"] < p["start"]]
    checks["no_negative_spans"] = not negative
    checks["zero_consistent"] = all(p["start"] == p["end"] for p in new_paras if p.get("zero"))
    reads = [i for i, p in enumerate(new_paras) if p["end"] > p["start"]]
    by_i = {row["i"]: row for row in table}
    unlinked = [(a, b) for a, b in zip(reads, reads[1:]) if new_paras[a]["end"] != new_paras[b]["start"] and not by_i.get(a, {}).get("preserve_end")]
    checks["read_chain_linked"] = not unlinked
    checks["last_read_end_duration"] = bool(reads) and new_paras[reads[-1]]["end"] == new_lecture["duration"]
    mismatches = []
    for i, row in by_i.items():
        p = new_paras[i]
        if p["start"] != round(float(row["start"]), 3) or p.get("zero", False) != row["zero"] or p["conf"] != row["conf"] or p["method"] != row["method"]:
            mismatches.append(i)
    checks["table_values_match"] = not mismatches
    checks["confirmed_left_boundary_unchanged"] = all(old_paras[i-1]["end"] == new_paras[i-1]["end"] for i in indices if i > 0 and old_paras[i-1].get("confirmed"))
    short_fat = [i for i, p in enumerate(new_paras) if 0 < p["end"] - p["start"] < 1.5 and len(p["text"]) >= 20]
    report = {
        "schema_version": 1,
        "series": "lengyanjing",
        "lecture": args.lecture,
        "passed": all(checks.values()),
        "baseline": str(args.baseline),
        "candidate": str(args.candidate),
        "baseline_sha256": sha(args.baseline),
        "candidate_sha256": sha(args.candidate),
        "table": str(args.table),
        "table_coverage": len(indices),
        "confirmed_indices": confirmed,
        "checks": checks,
        "negative_spans": negative,
        "unlinked": unlinked,
        "table_mismatches": mismatches,
        "baseline_start_inversions": sorted(old_inversions),
        "start_inversions": sorted(new_inversions),
        "short_fat_spans_for_adjudication": short_fat,
        "review_mode": "root_only_recheck_not_independent_reviewer",
    }
    out = Path(args.out)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "checks": checks, "short_fat_spans_for_adjudication": short_fat, "out": str(out)}, ensure_ascii=False, indent=2))
    if args.require_clean and not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
