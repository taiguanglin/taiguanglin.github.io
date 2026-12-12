#!/usr/bin/env python3
"""Parse overlapping ``clip_probe --chars --times`` output into a checked stream.

Each source window keeps only the region nearest its own centre (the central
30 seconds for the usual 40-second / 30-second-step layout). This avoids using
cut-edge words when a neighbouring window contains the same audio nearer its
centre. The report also measures timestamp agreement on identical text in the
overlap; disagreement means the merged stream must not be treated as golden.

The output timestamp END is only the next onset inside the same source clip
(or onset + 0.2 s at a clip tail). It is suitable for onset matching, NOT for
contact-END adjudication. Physical pauses and verified main-dump END values
remain separate evidence.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import statistics
from pathlib import Path

HEADER = re.compile(r"^=====\s*(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\s*=====")
TOKEN = re.compile(r"^(\S)(\d+(?:\.\d+)?)$")


def parse(path: Path) -> list[dict]:
    windows: list[dict] = []
    current = None
    for line in path.read_text(encoding="utf-8").splitlines():
        match = HEADER.match(line.strip())
        if match:
            current = {"start": float(match[1]), "end": float(match[2]), "chars": []}
            windows.append(current)
            continue
        if current is None or not line.startswith("  "):
            continue
        for token in line.strip().split():
            match = TOKEN.match(token)
            if match:
                current["chars"].append({"char": match[1], "onset": float(match[2])})
    if not windows:
        raise ValueError(f"no clip windows parsed from {path}")
    return windows


def overlap_check(left: dict, right: dict) -> dict:
    a = "".join(c["char"] for c in left["chars"])
    b = "".join(c["char"] for c in right["chars"])
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    deltas = []
    for block in matcher.get_matching_blocks():
        if block.size < 4:
            continue
        for k in range(block.size):
            deltas.append(right["chars"][block.b + k]["onset"] - left["chars"][block.a + k]["onset"])
    return {
        "windows": [[left["start"], left["end"]], [right["start"], right["end"]]],
        "identical_chars_in_blocks_ge4": len(deltas),
        "delta_median_seconds": round(statistics.median(deltas), 4) if deltas else None,
        "delta_max_abs_seconds": round(max(map(abs, deltas)), 4) if deltas else None,
        "timebase_agrees_within_0_3s": bool(deltas) and max(map(abs, deltas)) <= 0.3,
    }


def merge(windows: list[dict], duration: float) -> tuple[list[dict], list[dict]]:
    """Return centre-selected chars and seam metadata, preserving source order."""
    windows = sorted(windows, key=lambda w: w["start"])
    selected: list[dict] = []
    seams = []
    for pos, window in enumerate(windows):
        lo = 0.0 if pos == 0 else (window["start"] + windows[pos - 1]["end"]) / 2
        hi = duration if pos == len(windows) - 1 else (window["end"] + windows[pos + 1]["start"]) / 2
        kept = [c for c in window["chars"] if lo <= c["onset"] < hi]
        seams.append({"source_window": [window["start"], window["end"]], "selected_range": [lo, hi], "chars": len(kept)})
        for index, char in enumerate(kept):
            # END is explicitly synthetic; see module docstring.
            end = kept[index + 1]["onset"] if index + 1 < len(kept) else char["onset"] + 0.2
            selected.append({"char": char["char"], "onset": char["onset"], "end": min(end, char["onset"] + 1.0), "source_start": window["start"]})
    selected.sort(key=lambda c: (c["onset"], c["source_start"]))
    return selected, seams


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--duration", required=True, type=float)
    ap.add_argument("--out-dump", required=True, type=Path)
    ap.add_argument("--report", required=True, type=Path)
    args = ap.parse_args()
    windows = parse(args.input)
    selected, seams = merge(windows, args.duration)
    text = "".join(c["char"] for c in selected)
    timestamp = [[round(c["onset"] * 1000), round(c["end"] * 1000)] for c in selected]
    dump = {"basename": args.input.stem, "duration": args.duration, "text": text, "timestamp": timestamp, "sentence_info": []}
    args.out_dump.parent.mkdir(parents=True, exist_ok=True)
    args.out_dump.write_text(json.dumps(dump, ensure_ascii=False), encoding="utf-8")
    overlaps = [overlap_check(windows[i - 1], windows[i]) for i in range(1, len(windows))]
    report = {
        "schema_version": 1,
        "input": str(args.input),
        "window_count": len(windows),
        "selected_chars": len(selected),
        "selection": "nearest-window-centre; cut edges excluded when overlapped",
        "synthetic_end_warning": "END=next onset in same selected clip region (or +0.2s at tail); never use as contact golden",
        "seams": seams,
        "overlaps": overlaps,
        "overlaps_with_lt4_identical_chars": sum(x["identical_chars_in_blocks_ge4"] == 0 for x in overlaps),
        "overlaps_disagreeing_gt_0_3s": sum(x["timebase_agrees_within_0_3s"] is False for x in overlaps),
    }
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("window_count", "selected_chars", "overlaps_with_lt4_identical_chars", "overlaps_disagreeing_gt_0_3s")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
