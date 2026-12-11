#!/usr/bin/env python3
"""Validate semantic onset versus playback start in a Liuzutanjing table.

The L17 human golden showed that contact=previous-character-END systematically
cuts 0.3–1.5 seconds from the next paragraph's audible lead-in.  Every new
adjudication table must therefore carry structured onset/lead evidence.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

REQUIRED = ("i", "start", "own_first", "boundary_mode", "lead")
MODES = {"contact", "pause"}


def _number(entry: dict, key: str) -> float | None:
    value = entry.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def audit_table(table: list[dict]) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []
    rows: list[dict] = []
    seen: set[int] = set()

    def issue(bucket: list[dict], i: int, kind: str, detail: str) -> None:
        bucket.append({"i": i, "kind": kind, "detail": detail})

    for pos, entry in enumerate(table):
        i = entry.get("i", f"row:{pos}")
        if not isinstance(i, int) or isinstance(i, bool):
            issue(errors, i, "index", "i must be an integer")
            continue
        if i in seen:
            issue(errors, i, "duplicate", "duplicate paragraph index")
        seen.add(i)
        missing = [key for key in REQUIRED if key not in entry]
        if missing:
            issue(errors, i, "schema", f"missing={missing}")
            continue
        start, onset, recorded_lead = (_number(entry, key) for key in ("start", "own_first", "lead"))
        mode = entry.get("boundary_mode")
        if start is None or onset is None or recorded_lead is None:
            issue(errors, i, "number", "start/own_first/lead must be finite numbers")
            continue
        if mode not in MODES:
            issue(errors, i, "mode", f"boundary_mode must be one of {sorted(MODES)}")
            continue
        lead = round(onset - start, 3)
        if abs(lead - recorded_lead) > 0.0015:
            issue(errors, i, "lead-arithmetic", f"computed={lead} recorded={recorded_lead}")
        exception = entry.get("pre_roll_exception")
        has_exception = isinstance(exception, str) and bool(exception.strip())
        if has_exception:
            if entry.get("review_required") is not True:
                issue(errors, i, "exception-review", "exception requires review_required:true")
            conf = _number(entry, "conf")
            if conf is None or conf > 0.75:
                issue(errors, i, "exception-confidence", "exception requires conf<=0.75")
        row = {"i": i, "mode": mode, "start": start, "own_first": onset,
               "lead": lead, "exception": has_exception}
        rows.append(row)

        if lead < -0.0015:
            issue(errors, i, "late-cut", f"start is after own_first by {-lead:.3f}s")
        if mode == "contact" and lead < 0.3:
            bucket = warnings if has_exception else errors
            issue(bucket, i, "short-contact-lead", f"lead={lead:.3f}s; expected>=0.300s")
        limit = 1.8 if mode == "contact" else 2.5
        if lead > limit:
            bucket = warnings if has_exception else errors
            issue(bucket, i, "long-lead", f"lead={lead:.3f}s; expected<={limit:.3f}s")
        if mode == "pause" and lead < 0.1:
            bucket = warnings if has_exception else errors
            issue(bucket, i, "short-pause-lead", f"lead={lead:.3f}s; review pause/onset identity")

    contacts = [r for r in rows if r["mode"] == "contact"]
    short_exceptions = [r for r in contacts if r["lead"] < 0.3 and r["exception"]]
    short_rate = len(short_exceptions) / len(contacts) if contacts else 0.0
    if len(short_exceptions) > 1 and short_rate > 0.10 + 1e-9:
        issue(errors, -1, "exception-rate",
              f"short-contact exceptions={len(short_exceptions)}/{len(contacts)} "
              f"({short_rate:.1%}) exceed 10%; this is systematic late-cutting, not an exception")

    def group(mode: str) -> dict:
        values = [r["lead"] for r in rows if r["mode"] == mode]
        return {"n": len(values), "median_lead": round(statistics.median(values), 3) if values else None,
                "short_03": sum(v < 0.3 for v in values), "negative": sum(v < 0 for v in values)}

    return {"ok": not errors, "entries": len(table), "groups": {m: group(m) for m in sorted(MODES)},
            "short_contact_exception_rate": round(short_rate, 6),
            "errors": errors, "warnings": warnings, "rows": rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    table = json.loads(args.table.read_text(encoding="utf-8"))
    if not isinstance(table, list):
        print("FATAL: table must be a JSON list")
        return 2
    report = audit_table(table)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    for mode, group in report["groups"].items():
        print(f"{mode}: n={group['n']} median_lead={group['median_lead']} "
              f"short<0.3={group['short_03']} negative={group['negative']}")
    print(f"errors={len(report['errors'])} warnings={len(report['warnings'])} "
          f"short_contact_exception_rate={report['short_contact_exception_rate']:.1%}")
    print(f"VERDICT: {'PASS' if report['ok'] else 'FAIL'}")
    if args.out:
        print(f"report → {args.out}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
