#!/usr/bin/env python3
"""Print one Lengyanjing boundary's original-audio and char-stream evidence.

This tool does not choose a boundary. It rebuilds the evidence window used by
lengyanjing-milli-align so each paragraph can be adjudicated and checkpointed
individually. Run with tool/sense_voice/.venv/bin/python from the repo root.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "audio_map3/skills/milli-align/scripts"))
from seq_align import Stream, load_dump  # noqa: E402


def merge_events(events, max_gap=0.10):
    merged = []
    for event in events:
        event = dict(event)
        if merged and event["start"] - merged[-1]["end"] <= max_gap:
            merged[-1]["end"] = max(merged[-1]["end"], event["end"])
            merged[-1]["duration"] = merged[-1]["end"] - merged[-1]["start"]
        else:
            merged.append(event)
    return merged


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--i", type=int, required=True)
    ap.add_argument("--lecture", type=int, default=3)
    ap.add_argument("--old-table", default=str(ROOT / "tool/jiangjing_para_map/reports/lengyanjing_L3_adjudication_r2.json"))
    ap.add_argument("--window", type=float, default=12.0)
    ap.add_argument("--center", type=float, help="override evidence center (e.g. adjudicated start for root review)")
    ap.add_argument("--compact", action="store_true")
    args = ap.parse_args()
    i = args.i
    sot = json.loads((ROOT / "audio_map3/lengyanjing.json").read_text())
    lecture = sot["lectures"][str(args.lecture)]
    paragraphs = lecture["paragraphs"]
    old_rows = json.loads(Path(args.old_table).read_text())
    old = old_rows[i]
    para = paragraphs[i]
    dump_path = Path(f"/tmp/funasr_cache/lengyanjing/{args.lecture}.json")
    pauses_path = Path(f"/tmp/lengyanjing_L{args.lecture}_pauses.json")
    stream = Stream(load_dump(dump_path))
    pauses = json.loads(pauses_path.read_text())
    center = para["start"] if args.center is None else args.center
    lo = max(0.0, center - args.window)
    hi = min(float(lecture["duration"]), center + 4.0)
    chars = []
    for q in range(len(stream.norm)):
        onset = stream.t_of(q)
        if onset is not None and lo <= onset <= hi:
            chars.append(f"{stream.norm[q]}@{onset:.3f}–{stream.t_end_of(q):.3f}")
    raw_lines = ["  ".join(chars[pos:pos + 8]) for pos in range(0, len(chars), 8)]
    event_groups = {}
    for kind in ("strict", "soft"):
        events = []
        for e in merge_events(pauses[kind]["events"]):
            if e["end"] >= lo and e["start"] <= hi:
                item = {k: round(e[k], 6) for k in ("start", "end", "duration")}
                item["rel_candidates"] = {
                    str(rel): round(e["start"] + rel * e["duration"], 3)
                    for rel in (0.374, 0.56, 0.65, 0.78)
                }
                item["end_minus_0_1"] = round(e["end"] - 0.1, 3)
                events.append(item)
        event_groups[kind] = events
    result = {
        "i": i,
        "pid": para["pid"],
        "current": {"start": para["start"], "end": para["end"], "zero": para.get("zero", False), "confirmed": para.get("confirmed", False), "text": para["text"]},
        "previous": None if i == 0 else {"start": paragraphs[i-1]["start"], "end": paragraphs[i-1]["end"], "confirmed": paragraphs[i-1].get("confirmed", False), "text": paragraphs[i-1]["text"]},
        "next": None if i + 1 >= len(paragraphs) else {"start": paragraphs[i+1]["start"], "text": paragraphs[i+1]["text"]},
        "left_boundary_frozen": bool(i > 0 and paragraphs[i-1].get("confirmed") is True),
        "old_adjudication": old,
        "evidence": {"dump": str(dump_path), "pauses": str(pauses_path), "merge_gap_seconds": 0.10, "window": [lo, hi], "raw_lines": raw_lines, "physical_pauses": event_groups},
    }
    if args.compact:
        print(f"[{i}] {para['pid']} {para['start']:.3f}–{para['end']:.3f} {para['text']}")
        print(f"PREV {paragraphs[i-1]['text'] if i else '<none>'}")
        print(f"OLD {old['note']}")
        print("RAW " + "\n     ".join(raw_lines))
        for kind, events in event_groups.items():
            for e in events:
                print(f"{kind.upper()} {e['start']:.6f}–{e['end']:.6f} g={e['duration']:.6f} rel374={e['rel_candidates']['0.374']:.3f} rel56={e['rel_candidates']['0.56']:.3f} rel65={e['rel_candidates']['0.65']:.3f} rel78={e['rel_candidates']['0.78']:.3f} end-.1={e['end_minus_0_1']:.3f}")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
