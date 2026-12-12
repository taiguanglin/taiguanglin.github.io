#!/usr/bin/env python3
"""Audit each paragraph boundary's *actual* basis (pause midpoint vs contact).

The lengyanjing adjudication notes must state the real reason a boundary sits
where it does.  This tool recomputes that reason from durable evidence:

* merged strict pauses  (-28dB / >=0.30s, adjacent events merged within 0.10s)
* merged soft pauses    (-22dB / >=0.20s, same merge rule)
* the ASR char stream    (previous tail END / this paragraph own_first)

For every paragraph it reports the basis actually supported by the evidence,
the pause interval (if any) that contains the chosen start, the distance to
that pause midpoint, and the own_first characters.  It also flags the
"contact but a real pause sits 0.3-1.5s earlier" pattern that produced the
late-boundary errors (0.3-1.5s) seen in the second half of earlier lectures.

Read-only: never modifies audio_map3/*.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "audio_map3/skills/milli-align/scripts"))
from seq_align import Stream, load_dump  # noqa: E402

MERGE_GAP = 0.10
LATE_WINDOW = (0.30, 1.50)


def merge_events(events, max_gap=MERGE_GAP):
    merged = []
    for event in events:
        event = dict(event)
        if merged and event["start"] - merged[-1]["end"] <= max_gap:
            merged[-1]["end"] = max(merged[-1]["end"], event["end"])
            merged[-1]["duration"] = merged[-1]["end"] - merged[-1]["start"]
        else:
            merged.append(event)
    return merged


def containing(events, t):
    for event in events:
        if event["start"] <= t <= event["end"]:
            return event
    return None


def nearest_before(events, t, limit=3.0):
    before = [e for e in events if e["end"] <= t and t - e["end"] <= limit]
    return before[-1] if before else None


def chars_near(stream, lo, hi):
    out = []
    for q in range(len(stream.norm)):
        onset = stream.t_of(q)
        if onset is None or not (lo <= onset <= hi):
            continue
        out.append({
            "char": stream.norm[q],
            "onset": round(onset, 3),
            "end": round(stream.t_end_of(q), 3),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", default="lengyanjing")
    ap.add_argument("--lecture", required=True)
    ap.add_argument("--sot", default=None)
    ap.add_argument("--pauses", default=None)
    ap.add_argument("--dump", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--last", type=int)
    args = ap.parse_args()

    sot_path = Path(args.sot) if args.sot else ROOT / f"audio_map3/{args.series}.json"
    sot = json.loads(sot_path.read_text(encoding="utf-8"))
    lecture = sot["lectures"][str(args.lecture)]
    paragraphs = lecture["paragraphs"]
    pauses_path = Path(args.pauses) if args.pauses else Path(f"/tmp/{args.series}_L{args.lecture}_pauses.json")
    dump_path = Path(args.dump) if args.dump else Path(f"/tmp/funasr_cache/{args.series}/{args.lecture}.json")
    pauses = json.loads(pauses_path.read_text(encoding="utf-8"))
    stream = Stream(load_dump(dump_path))

    strict = merge_events(pauses["strict"]["events"])
    soft = merge_events(pauses["soft"]["events"])
    last = args.last if args.last is not None else len(paragraphs) - 1

    rows = []
    for i in range(args.first, min(last, len(paragraphs) - 1) + 1):
        para = paragraphs[i]
        start = float(para["start"])
        end = float(para["end"])
        prev = paragraphs[i - 1] if i else None
        s_hit = containing(strict, start)
        f_hit = containing(soft, start)
        prev_end = float(prev["end"]) if prev else None
        contact = bool(prev_end is not None and abs(start - prev_end) < 1e-6)

        if s_hit:
            basis = "strict_pause"
        elif f_hit:
            basis = "soft_pause"
        elif contact:
            basis = "contact_prev_end"
        else:
            basis = "unclassified"

        hit = s_hit or f_hit
        midpoint_delta = round(start - (hit["start"] + hit["end"]) / 2, 3) if hit else None

        tail = chars_near(stream, max(0.0, start - 2.0), start + 0.05)
        prev_tail = [c for c in tail if c["end"] <= start + 0.001][-2:]
        own = chars_near(stream, start - 0.35, start + 3.0)
        own_first = [c for c in own if c["onset"] >= start - 0.05][:12]

        before_strict = nearest_before(strict, start)
        before_soft = nearest_before(soft, start)
        late_candidates = []
        for kind, ev in (("strict", before_strict), ("soft", before_soft)):
            if ev is None:
                continue
            delta = round(start - ev["end"], 3)
            if LATE_WINDOW[0] <= delta <= LATE_WINDOW[1]:
                late_candidates.append({
                    "kind": kind,
                    "pause": [round(ev["start"], 6), round(ev["end"], 6)],
                    "pause_end_minus_start": delta,
                    "midpoint": round((ev["start"] + ev["end"]) / 2, 3),
                })

        flags = []
        if basis == "contact_prev_end" and late_candidates:
            flags.append("contact_but_real_pause_0.3_1.5s_earlier")
        if basis == "unclassified":
            flags.append("start_not_in_any_pause_and_not_contact")
        if para.get("confirmed") is True:
            flags.append("confirmed_protected")
        if para.get("zero"):
            flags.append("zero_segment")

        rows.append({
            "i": i,
            "pid": para["pid"],
            "text": para["text"],
            "start": start,
            "end": end,
            "confirmed": bool(para.get("confirmed")),
            "basis": basis,
            "strict_pause": None if not s_hit else [round(s_hit["start"], 6), round(s_hit["end"], 6)],
            "soft_pause": None if not f_hit else [round(f_hit["start"], 6), round(f_hit["end"], 6)],
            "midpoint_delta": midpoint_delta,
            "prev_end": prev_end,
            "contact": contact,
            "prev_tail_chars": prev_tail,
            "own_first_chars": own_first,
            "late_pause_candidates_0_3_1_5s": late_candidates,
            "flags": flags,
        })

    summary = {
        "total": len(rows),
        "strict_pause": sum(1 for r in rows if r["basis"] == "strict_pause"),
        "soft_pause": sum(1 for r in rows if r["basis"] == "soft_pause"),
        "contact_prev_end": sum(1 for r in rows if r["basis"] == "contact_prev_end"),
        "unclassified": sum(1 for r in rows if r["basis"] == "unclassified"),
        "contact_with_late_pause_candidate": sum(
            1 for r in rows if "contact_but_real_pause_0.3_1.5s_earlier" in r["flags"]),
        "unclassified_indices": [r["i"] for r in rows if r["basis"] == "unclassified"],
        "late_candidate_indices": [
            r["i"] for r in rows if "contact_but_real_pause_0.3_1.5s_earlier" in r["flags"]],
    }
    report = {
        "schema_version": 1,
        "series": args.series,
        "lecture": args.lecture,
        "sot": str(sot_path),
        "pauses": str(pauses_path),
        "dump": str(dump_path),
        "merge_gap_seconds": MERGE_GAP,
        "late_window_seconds": list(LATE_WINDOW),
        "summary": summary,
        "rows": rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out), "summary": summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
