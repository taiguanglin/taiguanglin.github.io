#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性修正：audio_map2/2024-02.json 的 ``2024-02-13-main`` 場 #38 段落拆分。

**問題**：#38（竹子問「死後入淨土…」）的 ``answer_text`` 尾端黏了另一則**獨立**的
問答——Word 彙總裡是三段：

    435  去净土，跟着净土西方极乐世界的菩萨学习呗，…（#38 的答案）
    436  （空行）
    437  问题缺失                    ← 獨立問題（題幹遺失）
    438  Taiguanglin：
    439  大悲咒伤害其他道的众生，这是有可能做得到的。…   ← 該題的回答

JSON 把 437–439 全塞進 #38 的答案欄尾端，使「問題缺失」看起來像 #38 的一部分。
實查兩份 Word（``問答錄2/2024-2025 TAI师父答疑汇总 - 截止2025年7月12日.docx``
paragraph 437–439；``問答錄2/wenda2_250810_截止25年5月17日答疑_含图版.docx``
paragraph 9802–9803）該段**沒有任何題幹文字、也沒有內嵌圖片** → 題幹確實遺失，
不是解析器漏抓。

**處置**：拆成兩段

* **#38** 只留淨土題的回答；``end`` 由 1089.91 → **1060.89**；章節連結收斂為
  chapter 4（``question-885260ea47f7`` / ``answer-b94204e107a7``）。
* **新 #39** = 獨立的「问题缺失」題：``q_text``「问题缺失」、``answer_text`` 為大悲咒
  傷害其他道眾生的完整回答；時間窗 **[1060.89, 1089.91]**；章節連結走
  ``chapter_answer_ids`` = ``answer-491b3b909738``、``chapter_indexes`` = [7]
  （**不放** ``chapter_question_ids``：這是「題目佔位／圖片題」規則，見
  ``audio_map2/AGENTS.md``「圖片題 block」）。

**邊界依據**（FunASR 字級 onset，opus＋mp3 雙解碼器，``onset_at.py`` @1058.3）：

    1055.35 嗯 1055.67 世 1055.87 界 … 1058.05 時 1058.17 候 1058.27 講
    1058.49 這 1058.63 個 1058.75 哈  ← 淨土題答案最後的「講這個哈」
    1061.04 千 1061.22 年 1061.46 寶 1061.68 蓮 1062.66 大 1062.86 悲 1063.02 咒
                                    ← 下一題開頭（師父唸回遺失題目）

⇒ 新段 start = 1061.04 − lead 0.15 = **1060.89**（golden 規則 §2.1：start 絕不晚於
首詞 onset）；``end`` = 下一段（azcaty）起點 **1089.91**，維持 ``end[i] == start[i+1]``。

**對應 HTML**（既有電子書本來就已是獨立 block，不需改）：
``wenda2_ebook/07.html`` / ``07_trad.html`` → ``question-orphan-491b3b909738``
（question-text「（問題缺失)」）＋ ``answer-491b3b909738``（chapter 7）。

**連帶**：#39 之後同 session 的 index／stable_key／question_id 全部 +1；
``audio_map2/tools/2024-02_overrides.json`` 的 ``2024-02-13-main|#N``（N ≥ 39）
一併 +1，並為新 #39 補上人工校準值 1060.89（避免日後重跑
``apply_alignment --overrides`` 把新段起點洗掉）。

用法（先 dry-run 再套用）::

    cd tool/word_audio_map2
    .venv/bin/python fix_2024_02_13_seg38_split.py
    .venv/bin/python fix_2024_02_13_seg38_split.py --apply
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAP_PATH = REPO / "audio_map2" / "2024-02.json"
OVERRIDES_PATH = REPO / "audio_map2" / "tools" / "2024-02_overrides.json"
SRT_PATH = REPO / "audio" / "srt" / "2024年2月13日Tai師父答疑.srt"
SESSION_ID = "2024-02-13-main"

OLD_INDEX = 38
MARKER = "\n\n问题缺失\n\n"

NEW_START = 1060.89        # 1061.04（首字「千」）− lead 0.15
NEW_END = 1089.91          # = 下一段（azcaty）起點，原本 #38 的 end

KEEP_QID = "question-885260ea47f7"   # chapter 4（淨土題）— 留在 #38
KEEP_AID = "answer-b94204e107a7"     # chapter 4 答案 id — 留在 #38
NEW_AID = "answer-491b3b909738"      # chapter 7 答案 id — 掛到新 #39
KEEP_CH = 4
NEW_CH = 7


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
    segs = sess["segments"]
    g38 = next(g for g in segs if g["index"] == OLD_INDEX)

    if any(g.get("questioner") == "" and g.get("q_text") == "问题缺失"
           and NEW_AID in (g.get("chapter_answer_ids") or []) for g in segs):
        print("已套用過本次拆分（no-op）。要重跑請先還原到 HEAD。")
        return 0

    assert MARKER in g38["answer_text"], "找不到「问题缺失」分界"
    head, tail = [x.strip() for x in g38["answer_text"].split(MARKER, 1)]
    assert tail.startswith("大悲咒伤害其他道的众生"), tail[:30]

    # ---------- 1. #38 只留淨土題 ----------
    old_end = g38["end"]
    g38["answer_text"] = head
    g38["end"] = NEW_START
    g38["end_label"] = fmt_tc(NEW_START)
    g38["chapter_question_ids"] = [KEEP_QID]
    g38["chapter_indexes"] = [KEEP_CH]
    g38["chapter_answer_ids"] = [KEEP_AID]
    g38["answer_preview"] = head[:160] + ("…" if len(head) > 160 else "")
    g38["html_verbatim"] = False        # HTML 該 block 的題幹黏了倒立子題，非逐字
    g38["notes"] = (
        g38.get("notes", "")
        + " | 2026-12-07 split: 原 #38 答案欄尾端黏了另一則獨立問答——Word 彙總"
          "paragraph 437「问题缺失」＋438「Taiguanglin：」＋439「大悲咒伤害其他道的众生…」"
          "（兩份 Word 同樣只有佔位字，該段無題幹文字、無內嵌圖片 → 題幹確實遺失）；"
          f"已拆為新段 #39（大悲咒題，chapter 7 answer-{NEW_AID[7:]}）。"
          f"本段 end {old_end} → {NEW_START}（末字「講這個哈」onset 1058.27/1058.47 之后），"
          "章節連結由 [4,7] 收斂為 [4]，chapter_answer_ids 只留本章答案 id"
    )

    # ---------- 2. 新段：獨立的「问题缺失」題 ----------
    cues = common.parse_srt_raw(SRT_PATH)
    preview = common.srt_preview(cues, NEW_START, NEW_END)

    new_seg = {
        "questioner": "",
        "question_time": "",
        "q_text": "问题缺失",
        "answer_text": tail,
        "start": NEW_START,
        "end": NEW_END,
        "confidence": 0.92,
        "status": "manual",
        "notes": (
            "split from #38：Word 彙總（2024-2025 TAI师父答疑汇总 - 截止2025年7月12日.docx"
            " paragraph 437–439；wenda2_250810_截止25年5月17日答疑_含图版.docx paragraph "
            "9802–9803）此處是獨立的一問一答，題幹為佔位字「问题缺失」，無文字、無內嵌圖片"
            "｜首字「千年宝莲大悲咒」onset 1061.04（FunASR opus/mp3 1061.04/1061.04；"
            "lead 0.15s）→ start 1060.89；前一題末字「講這個哈」onset 1058.27/1058.47"
            "｜尾＝下一段（azcaty 子宮肌瘤）起點 1089.91"
            "｜音檔中師父唸回遺失題目「千年宝莲大悲咒伤害其他道的众生」"
            f"｜對應電子書 block：wenda2_ebook/07.html（繁體 07_trad.html）"
            "question-orphan-491b3b909738 / answer-491b3b909738（chapter 7）；"
            "佔位題不掛 chapter_question_ids，只掛 chapter_answer_ids（見 audio_map2/AGENTS.md）"
            "｜meta.lastPlayed 沿用原 #38 的 2026-12-07 18:46（該次播放已涵蓋本段音檔範圍）"
        ),
        "srt_preview": preview,
        "chapter_indexes": [NEW_CH],
        "start_label": fmt_tc(NEW_START),
        "end_label": fmt_tc(NEW_END),
        "index": OLD_INDEX + 1,
        "stable_key": f"{SESSION_ID}#{OLD_INDEX + 1}",
        "q_preview": "问题缺失",
        "answer_preview": tail[:160] + ("…" if len(tail) > 160 else ""),
        "chapter_answer_ids": [NEW_AID],
        "html_verbatim": False,
        "meta": {
            "lastPlayed": "2026-12-07 18:46",
            "lastEdited": "2026-12-07 20:50",
        },
    }

    pos = next(i for i, g in enumerate(segs) if g["index"] == OLD_INDEX) + 1
    segs.insert(pos, new_seg)

    # ---------- 3. 重編號（插入點之後）+ 重算 question_id ----------
    # 既有段落的 question_id 多為「凍結值」（文字後修過就不再與公式相符），
    # 因此只重算「索引確實變動」的段落與新段，其餘原樣保留。
    old_index = {id(g): g.get("index") for g in segs}
    for i, g in enumerate(segs, start=1):
        g["index"] = i
        g["stable_key"] = f"{SESSION_ID}#{i}"
        if old_index[id(g)] != i or g is new_seg:
            g["question_id"] = question_id(SESSION_ID, i, g.get("q_text") or "")
    for g in (g38, new_seg):
        qp = g.get("q_text") or ""
        ap_ = g.get("answer_text") or ""
        g["q_preview"] = qp[:100] + ("…" if len(qp) > 100 else "")
        g["answer_preview"] = ap_[:160] + ("…" if len(ap_) > 160 else "")

    # ---------- 4. 重算 stats ----------
    d["stats"] = finalize.recompute_stats(d)

    # ---------- 5. overrides 重對映（插入點之後 +1，並補新段的人工值）----------
    # ⚠️ 先取快照再寫回：直接 ``ov[n+1] = ov.pop(n)`` 會在 n+1 仍存在時互相覆寫
    # （AGENTS「全庫結構重切批次」教訓 4）。
    ov = json.loads(OVERRIDES_PATH.read_text(encoding="utf-8"))
    pat = re.compile(rf"^{re.escape(SESSION_ID)}\|#(\d+)$")
    snapshot = {int(pat.match(k).group(1)): v for k, v in ov.items() if pat.match(k)}
    out: dict = {}
    remapped = []
    for key, value in ov.items():
        m = pat.match(key)
        if not m:
            out[key] = value
            continue
        n = int(m.group(1))
        if n < OLD_INDEX + 1:
            out[key] = value
            continue
        if n == OLD_INDEX + 1:
            out[f"{SESSION_ID}|#{n}"] = NEW_START      # 新段的人工校準值
        out[f"{SESSION_ID}|#{n + 1}"] = snapshot[n]    # 舊 #N 的值搬去新 #N+1
        remapped.append((n, n + 1))
    ov = out

    print(f"segments: {len(segs)}（原 {len(segs) - 1}）")
    print(f"stats: {json.dumps(d['stats'], ensure_ascii=False)}")
    print(f"#38 answer_text: {len(head)} 字；end {old_end} → {NEW_START}")
    print(f"新 #39: {len(tail)} 字；start={NEW_START} end={NEW_END}")
    print(f"新 #39 stable_key: {new_seg['stable_key']}  question_id: {new_seg['question_id']}")
    print(f"overrides 重對映: {len(remapped)} 筆（#{OLD_INDEX + 1}… → +1）"
          f"；新補 {SESSION_ID}|#{OLD_INDEX + 1} = {NEW_START}")

    if args.apply:
        MAP_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", "utf-8")
        OVERRIDES_PATH.write_text(json.dumps(ov, ensure_ascii=False, indent=2) + "\n", "utf-8")
        print(f"WRITTEN {MAP_PATH}")
        print(f"WRITTEN {OVERRIDES_PATH}")
    else:
        print("(dry-run；加 --apply 寫回)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
