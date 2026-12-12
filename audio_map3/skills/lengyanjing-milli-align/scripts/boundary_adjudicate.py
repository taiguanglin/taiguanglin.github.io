#!/usr/bin/env python3
"""Per-paragraph boundary adjudication evidence for Lengyanjing.

For every paragraph this rebuilds, from the durable ASR char stream and the
physical pause lists:

* ``prev_tail``  — the previous paragraph's last spoken words (matched in the
  ASR stream) and their exact END time.  The SoT chain rewrites
  ``end[i-1] = start[i]``, so the true tail END must come from the ASR stream.
* ``own_first``  — the first actually spoken words of this paragraph (matched
  against the printed head, 6 chars with a 4-char fallback).
* ``transition_pauses`` — strict/soft pauses that sit between the previous
  tail END and this paragraph's own_first, i.e. the real content-transition
  candidates, with the usual relative positions (.374/.560/.650/.780) and
  ``end-0.1``.
* ``classification`` — pause / true contact / cut-previous-tail / late-cut
  candidate, plus the lead (own_first - start) that exposes the 0.3-1.5s
  late-boundary errors seen in the second half of earlier lectures.

Read-only: never modifies audio_map3/*.json.  The tool reports evidence; the
root agent decides the boundary and records it in the adjudication table.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "audio_map3/skills/milli-align/scripts"))
sys.path.insert(0, str(ROOT / "tool/jiangjing_para_map"))
from seq_align import Stream, load_dump  # noqa: E402
from realign_dtw import norm_para, sim_char  # noqa: E402

MERGE_GAP = 0.10
REL = (0.374, 0.560, 0.650, 0.780)
TAIL_LEN = 4
TAIL_FALLBACK = 3
HEAD_LEN = 6
HEAD_FALLBACK = 4
MIN_SCORE = 0.62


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


def _q_range(stream, lo, hi):
    lo_q, hi_q = None, None
    for q in range(len(stream.norm)):
        onset = stream.t_of(q)
        if onset is None:
            continue
        if lo_q is None and onset >= lo:
            lo_q = q
        if onset <= hi:
            hi_q = q
    if lo_q is None:
        lo_q = 0
    if hi_q is None:
        hi_q = len(stream.norm) - 1
    return lo_q, hi_q


def tolerant_match(stream, pattern, lo, hi, gap=3, sim_min=0.8, min_matched=3):
    """Gap-tolerant match of ``pattern`` inside the ASR window.

    ASR 同音錯字與掉字會讓逐字對齊失敗，因此每個印刷字允許在窗內跳過最多
    ``gap`` 個 ASR 字（與 seq_align.tolerant_scan 同一手法）。回傳命中字數、
    首字 onset、末字 END 與逐字時間，方便判定「前段尾 / 本段 own_first」。
    """
    if not pattern:
        return None
    n = len(stream.norm)
    q0, q1 = _q_range(stream, lo, hi)
    best = None
    for j in range(q0, min(q1, n - 1) + 1):
        if sim_char(pattern[0], stream.norm[j]) < sim_min:
            continue
        i, k, matched, chars = 0, j, 0, []
        while i < len(pattern) and k <= q1:
            nk = None
            for kk in range(k, min(q1, k + gap) + 1):
                if sim_char(pattern[i], stream.norm[kk]) >= sim_min:
                    nk = kk
                    break
            if nk is None:
                break
            matched += 1
            chars.append((stream.norm[nk], stream.t_of(nk), stream.t_end_of(nk)))
            i += 1
            k = nk + 1
        if matched < min_matched:
            continue
        if best is None or matched > best["matched"]:
            best = {
                "matched": matched,
                "coverage": round(matched / len(pattern), 3),
                "chars": chars,
            }
    return best


def pause_events(events, lo, hi):
    out = []
    for e in events:
        if e["end"] >= lo and e["start"] <= hi:
            item = {
                "start": round(e["start"], 6),
                "end": round(e["end"], 6),
                "duration": round(e["duration"], 6),
            }
            item["rel"] = {str(r): round(e["start"] + r * e["duration"], 3) for r in REL}
            item["end_minus_0_1"] = round(e["end"] - 0.1, 3)
            out.append(item)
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

    norm_texts = [norm_para(p["text"]) for p in paragraphs]
    last = args.last if args.last is not None else len(paragraphs) - 1
    rows = []
    for i in range(args.first, min(last, len(paragraphs) - 1) + 1):
        para = paragraphs[i]
        start = float(para["start"])
        row = {
            "i": i,
            "pid": para["pid"],
            "text": para["text"],
            "start": start,
            "end": float(para["end"]),
            "confirmed": bool(para.get("confirmed")),
            "zero": bool(para.get("zero")),
        }

        prev_text = norm_texts[i - 1] if i else ""
        tail_pat = prev_text[-TAIL_LEN:] if len(prev_text) >= TAIL_LEN else prev_text[-TAIL_FALLBACK:]
        tail_match = tolerant_match(stream, tail_pat, start - 4.0, start + 1.2) if tail_pat else None
        if tail_match:
            row["prev_tail"] = {
                "pattern": tail_pat,
                "matched": tail_match["matched"],
                "coverage": tail_match["coverage"],
                "chars": [{"char": c, "onset": round(o, 3), "end": round(e, 3)}
                          for c, o, e in tail_match["chars"]],
                "end": round(tail_match["chars"][-1][2], 3),
            }
            prev_tail_end = tail_match["chars"][-1][2]
        else:
            row["prev_tail"] = None
            prev_tail_end = None

        head_text = norm_texts[i]
        head_pat = head_text[:HEAD_LEN] if len(head_text) >= HEAD_LEN else head_text[:HEAD_FALLBACK]
        head_match = tolerant_match(stream, head_pat, start - 3.0, start + 6.0) if head_pat else None
        head_level = 0
        if head_match is None and len(head_text) >= 4:
            alt = tolerant_match(stream, head_text[:4], start - 3.0, start + 6.0, min_matched=3)
            if alt is not None:
                head_match, head_pat, head_level = alt, head_text[:4], 1
        if head_match is None and len(head_text) >= 3:
            alt = tolerant_match(stream, head_text[:3], start - 3.0, start + 6.0, min_matched=2)
            if alt is not None:
                head_match, head_pat, head_level = alt, head_text[:3], 2
        if head_match:
            row["own_first"] = {
                "pattern": head_pat,
                "matched": head_match["matched"],
                "coverage": head_match["coverage"],
                "onset": round(head_match["chars"][0][1], 3),
                "match_level": head_level,
                "chars": [{"char": c, "onset": round(o, 3), "end": round(e, 3)}
                          for c, o, e in head_match["chars"]],
            }
            own_first = head_match["chars"][0][1]
        else:
            row["own_first"] = None
            own_first = None

        lo = prev_tail_end if prev_tail_end is not None else start - 3.0
        hi = own_first if own_first is not None else start + 3.0
        row["transition_pauses"] = {
            "strict": pause_events(strict, lo, hi),
            "soft": pause_events(soft, lo, hi),
        }
        row["pauses_at_start"] = {
            "strict": pause_events(strict, start - 0.05, start + 0.05),
            "soft": pause_events(soft, start - 0.05, start + 0.05),
        }

        flags = []
        lead = None
        if own_first is not None:
            lead = round(own_first - start, 3)
            row["lead_seconds"] = lead
        if row["pauses_at_start"]["strict"]:
            row["basis"] = "strict_pause_at_start"
        elif row["pauses_at_start"]["soft"]:
            row["basis"] = "soft_pause_at_start"
        elif prev_tail_end is not None and abs(start - prev_tail_end) <= 0.08:
            row["basis"] = "contact_prev_tail_end"
        elif prev_tail_end is not None and start < prev_tail_end - 0.08:
            row["basis"] = "cut_prev_tail"
            flags.append("cuts_previous_tail")
        else:
            row["basis"] = "after_prev_tail"
            if lead is not None and lead > 0.3:
                flags.append("late_cut_candidate_lead_gt_0.3")
        if prev_tail_end is not None and own_first is not None:
            gap = own_first - prev_tail_end
            row["tail_to_own_first_gap"] = round(gap, 3)
            if gap > 0.3 and row["transition_pauses"]["strict"]:
                flags.append("transition_pause_exists_before_own_first")
        if head_match and head_match["coverage"] < MIN_SCORE:
            flags.append("weak_own_first_evidence")
        if tail_match and tail_match["coverage"] < MIN_SCORE:
            flags.append("weak_prev_tail_evidence")
        if para.get("confirmed") is True:
            flags.append("confirmed_protected")
        row["flags"] = flags
        rows.append(row)

    summary = {
        "total": len(rows),
        "basis_counts": {},
        "flag_counts": {},
    }
    for r in rows:
        summary["basis_counts"][r["basis"]] = summary["basis_counts"].get(r["basis"], 0) + 1
        for f in r["flags"]:
            summary["flag_counts"][f] = summary["flag_counts"].get(f, 0) + 1
    report = {
        "schema_version": 1,
        "series": args.series,
        "lecture": args.lecture,
        "sot": str(sot_path),
        "pauses": str(pauses_path),
        "dump": str(dump_path),
        "merge_gap_seconds": MERGE_GAP,
        "relative_positions": list(REL),
        "min_score": MIN_SCORE,
        "summary": summary,
        "rows": rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out), "summary": summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
