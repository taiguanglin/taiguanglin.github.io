#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性修正：audio_map2/2024-02.json 的 ``2024-02-15-main`` 場。

1. **#36 答案開頭文字**：``去美国可不可以正常出行？`` → ``去美国可不可以正常修行？``
   依據：提問（移居美國後能否正常修行）＋ 音檔（FunASR 字級：1290.55「去」／
   1290.97「美」／1292.33「修」／1293.07「行」，「出行」零命中）。
   原始 Word（``問答錄2/2024-2025 TAI师父答疑汇总 - 截止2025年7月12日.docx``）
   同一句同步修正（維持簡體）。

2. **#19（覺蓮「老鼠／小孩」題）改為兩段式回答**：同一則回答在音檔中分兩處講，
   中間夾了別的問題：

   * 前半（Word 內 ``Taiguanglin：`` 標記之前）：``[554.82, 575.35]`` → 留在 #19
   * 後半（標記之後的整段故事：殺老鼠／大舅／白蟻／高麗富人／窮和尚因果）：
     首字「還」字級 onset 1833.59（FunASR opus/mp3 1833.59／1833.67），
     依 golden 規則 start = onset − 0.15s = **1833.44**；尾＝收場起點 **2345.45**
     （「說這個故事為什麼…知道吧」結束於 2345.18–2345.54）。

   兩段共用 ``two_part_group``（沿用 2024-03-26 唐偉的先例），注入器會把兩段時間
   併回同一張電子書卡片，播放時前→後連播、跳過中間段落。

用法（先 dry-run 再套用）::

    cd tool/word_audio_map2
    .venv/bin/python fix_2024_02_15_seg19_seg36.py
    .venv/bin/python fix_2024_02_15_seg19_seg36.py --apply
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAP_PATH = REPO / "audio_map2" / "2024-02.json"
SRT_PATH = REPO / "audio" / "srt" / "2024年2月15日Tai師父答疑.srt"
SESSION_ID = "2024-02-15-main"

# 兩段式回答的邊界（皆為雙解碼器字級 onset 校準後的值）
PART2_START = 1833.44        # 「還」onset 1833.59 − lead 0.15
PART2_END = 2345.45          # = closing.start（「說這個故事為什麼…知道吧」之後）
GROUP = "question-50b1ad3f47ed"   # 電子書 block 的 question id（與 #19 相同）

OLD_OP = "去美国可不可以正常出行？"
NEW_OP = "去美国可不可以正常修行？"


def question_id(session_id: str, index: int, q_text: str) -> str:
    """與 build_maps.py 相同的 question id 算法（含 index，故拆段後會變）。"""
    h = hashlib.sha1(f"{session_id}#{index}#{q_text[:80]}".encode()).hexdigest()[:12]
    return f"question-{h}"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def fmt_tc(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="寫回 JSON（預設 dry-run）")
    args = ap.parse_args()

    common = load_module("pdf_common", REPO / "tool" / "pdf_audio_map" / "common.py")
    finalize = load_module("am2_finalize", REPO / "audio_map2" / "tools" / "finalize.py")

    d = json.loads(MAP_PATH.read_text(encoding="utf-8"))
    sess = [s for s in d["sessions"] if s["session_id"] == SESSION_ID][0]
    if any(g.get("two_part_group") == GROUP for g in sess["segments"]):
        print(f"{MAP_PATH} 已套用過本次修正（no-op）。要重跑請先還原到 HEAD。")
        return 0
    segs = sess["segments"]
    by_index = {g["index"]: g for g in segs}

    # ---------- 1. #36 文字修正 ----------
    g36 = by_index[36]
    assert g36["answer_text"].startswith(OLD_OP), g36["answer_text"][:40]
    g36["answer_text"] = g36["answer_text"].replace(OLD_OP, NEW_OP, 1)
    if g36.get("answer_preview"):
        g36["answer_preview"] = g36["answer_preview"].replace(OLD_OP, NEW_OP, 1)
    if g36.get("notes"):
        g36["notes"] = g36["notes"].replace("「去美国可不可以正常出行」", "「去美国可不可以正常修行」")
        g36["notes"] += (
            " | 2026-12-07 text-fix: 答案開頭「去美国可不可以正常出行？」→"
            "「去美国可不可以正常修行？」（依提問語意＋音檔字級 onset：1290.55 去／"
            "1290.97 美／1292.33 修／1293.07 行；「出行」零命中）；"
            "Word 原檔同步修正（簡體）"
        )

    # ---------- 2. #19 兩段式 ----------
    g19 = by_index[19]
    marker = "\n\n\n\n"          # Word 內「Taiguanglin：」標記在 JSON 中留下的空行
    assert marker in g19["answer_text"], "找不到兩段分界"
    head, tail = g19["answer_text"].split(marker, 1)
    head, tail = head.strip(), tail.strip()

    g19["answer_text"] = head
    g19["answer_preview"] = head[:160] + ("…" if len(head) > 160 else "")
    g19["html_verbatim"] = False        # 只含前半，不再與 HTML block 逐字相同
    g19["two_part_group"] = GROUP
    g19["two_part_role"] = "start"
    g19["notes"] = (
        g19.get("notes", "")
        + " | 2026-12-07 two-part: 本段只含「覺蓮老鼠」問答前半"
          "（Word 內 Taiguanglin：標記之前）；後半（故事）另立新段，"
          f"兩段同 two_part_group={GROUP}，播放時前→後連播、跳過中間段落"
    )

    # 新段（後半）：接在音訊序的下一位（#49 之後）
    cues = common.parse_srt_raw(SRT_PATH)
    preview = common.srt_preview(cues, PART2_START, PART2_END)

    new_seg = {
        "questioner": g19["questioner"],
        "question_time": g19["question_time"],
        "q_text": "",
        "answer_text": tail,
        "start": PART2_START,
        "end": PART2_END,
        "start_label": fmt_tc(PART2_START),
        "end_label": fmt_tc(PART2_END),
        "confidence": 0.92,
        "status": "manual",
        "notes": (
            "two-part 後段：承接 #19（覺蓮老鼠題）後半——Word 內 Taiguanglin：標記後的"
            "整段故事（殺老鼠／大舅／白蟻／高麗富人／窮和尚因果）"
            f"｜首字「還」onset 1833.59（FunASR opus/mp3 1833.59/1833.67；lead 0.15s）"
            "→ start 1833.44（≈00:30:32.8 的人工估點，實測稍後）"
            "｜尾＝收場起點 2345.45（「說這個故事為什麼…知道吧」說完 2345.18–2345.54）"
            f"｜與 #19 同 two_part_group={GROUP}，播放時前→後連播、跳過中間段落"
            "｜SRT cue「你就看吧」把停頓併入（1830.91–1838.877），故以字級 onset 校準"
        ),
        "srt_preview": preview,
        "chapter_question_ids": list(g19.get("chapter_question_ids") or []),
        "chapter_indexes": list(g19.get("chapter_indexes") or []),
        "chapter_answer_ids": list(g19.get("chapter_answer_ids") or []),
        "two_part_group": GROUP,
        "two_part_role": "end",
        "html_verbatim": False,
        "meta": {"lastEdited": "2026-12-07 15:45", "lastPlayed": ""},
    }

    # 前一段（#49）尾端接鏈：原 end 1833.011 之後是 0.43s 靜音（#50 首字「還」onset
    # 1833.59），把 #49.end 對齊新段 start，維持「end[i] == start[i+1]」的鏈規則
    # （沿用 2024-04「#18 end 與 #19 start 同步」的先例；只動尾端空白，內容不變）。
    g49 = by_index[49]
    g49["end"] = PART2_START
    g49["end_label"] = fmt_tc(PART2_START)
    g49["notes"] = (
        g49.get("notes", "")
        + " | 2026-12-07 two-part: end 由 1833.011 → 1833.44，與新段 #50 的 start 接鏈"
          "（原 end 之後為 0.43s 靜音，#50 首字「還」onset 1833.59；內容未變）"
    )

    pos = next(i for i, g in enumerate(segs) if g["index"] == 49) + 1
    segs.insert(pos, new_seg)

    # ---------- 3. 重編號（插入點之後）+ 重算 question_id ----------
    # 注意：既有段落的 question_id 多為「凍結值」（文字後修過就不再與公式相符），
    # 因此只重算「索引確實變動」的段落與新段，其餘原樣保留。
    old_index = {id(g): g.get("index") for g in segs}
    for i, g in enumerate(segs, start=1):
        g["index"] = i
        g["stable_key"] = f"{SESSION_ID}#{i}"
        if old_index[id(g)] != i or g is new_seg:
            g["question_id"] = question_id(SESSION_ID, i, g.get("q_text") or "")
    for g in (g19, new_seg):
        qp = g.get("q_text") or ""
        ap = g.get("answer_text") or ""
        g["q_preview"] = qp[:100] + ("…" if len(qp) > 100 else "")
        g["answer_preview"] = ap[:160] + ("…" if len(ap) > 160 else "")

    # ---------- 4. 重算 stats ----------
    d["stats"] = finalize.recompute_stats(d)

    print(f"segments: {len(segs)}（原 51）")
    print(f"stats: {json.dumps(d['stats'], ensure_ascii=False)}")
    print(f"#19  answer_text: {len(head)} 字（前）")
    print(f"新段 answer_text: {len(tail)} 字（後）start={PART2_START} end={PART2_END}")
    print(f"新段 stable_key: {segs[pos]['stable_key']}  question_id: {segs[pos]['question_id']}")

    if args.apply:
        MAP_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", "utf-8")
        print(f"WRITTEN {MAP_PATH}")
    else:
        print("(dry-run；加 --apply 寫回)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
