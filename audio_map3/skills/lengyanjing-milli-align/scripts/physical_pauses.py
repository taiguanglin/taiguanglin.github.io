#!/usr/bin/env python3
"""物理停頓（silencedetect）取證：輸出 strict/soft 兩檔門檻的靜音事件。

用法（locked venv 不需要 numpy，但用同一 venv 保持一致）：
  tool/sense_voice/.venv/bin/python \
    audio_map3/skills/lengyanjing-milli-align/scripts/physical_pauses.py \
    --audio "/Users/paul/tai/audio/jiangjing/2026年2月4日Tai师父讲经·楞严经(12).opus" \
    --out /tmp/lengyanjing_L12_pauses.json

規則（依 audio-boundary-review SKILL §2）：
  strict = noise -28dB, d=0.30；soft = noise -22dB, d=0.20
  預設輸出原始事件（--merge-gap 0.0）；相鄰事件 gap ≤ 0.10s 的合併由
  boundary_adjudicate.py 內部完成（SKILL §3.5：先合併再量長度與取位）
輸出：{"strict": {...,"events":[...]}, "soft": {...,"events":[...]}, "mean_volume_db": float}
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

START_RE = re.compile(r"silence_start:\s*([0-9.]+)")
END_RE = re.compile(r"silence_end:\s*([0-9.]+)")


def detect(audio: str, noise: str, min_duration: float) -> list[dict]:
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", audio,
        "-af", f"silencedetect=noise={noise}:d={min_duration}",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    text = proc.stderr
    events: list[dict] = []
    pending: float | None = None
    for line in text.splitlines():
        m = START_RE.search(line)
        if m:
            pending = float(m.group(1))
            continue
        m = END_RE.search(line)
        if m and pending is not None:
            end = float(m.group(1))
            events.append({"start": pending, "end": end, "duration": round(end - pending, 6)})
            pending = None
    if pending is not None:
        events.append({"start": pending, "end": events[-1]["end"] if events else pending,
                       "duration": 0.0})
    return events


def merge(events: list[dict], gap: float = 0.10) -> list[dict]:
    merged: list[dict] = []
    for ev in sorted(events, key=lambda e: e["start"]):
        if merged and ev["start"] - merged[-1]["end"] <= gap:
            merged[-1]["end"] = max(merged[-1]["end"], ev["end"])
            merged[-1]["duration"] = round(merged[-1]["end"] - merged[-1]["start"], 6)
        else:
            merged.append(dict(ev))
    return merged


def mean_volume(audio: str) -> float | None:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", audio, "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True)
    m = re.search(r"mean_volume:\s*(-?[0-9.]+) dB", proc.stderr)
    return float(m.group(1)) if m else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--merge-gap", type=float, default=0.0,
                    help="0 = 輸出原始 silencedetect 事件（與 L11 參考檔一致）；"
                         "≤0.10s 的相鄰事件合併由 boundary_adjudicate.py 內部完成（SKILL §3.5）")
    args = ap.parse_args()
    audio = str(Path(args.audio).expanduser())
    strict = merge(detect(audio, "-28dB", 0.30), args.merge_gap)
    soft = merge(detect(audio, "-22dB", 0.20), args.merge_gap)
    payload = {
        "audio": audio,
        "strict": {"noise": "-28dB", "min_duration": 0.30, "events": strict},
        "soft": {"noise": "-22dB", "min_duration": 0.20, "events": soft},
        "mean_volume_db": mean_volume(audio),
        "merge_gap_seconds": args.merge_gap,
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"out": args.out, "strict_events": len(strict), "soft_events": len(soft),
                      "mean_volume_db": payload["mean_volume_db"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
