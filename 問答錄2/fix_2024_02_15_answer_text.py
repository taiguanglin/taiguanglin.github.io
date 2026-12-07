#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性修正：原始 Word 檔中「妙莲思」答案開頭的錯字。

``去美国可不可以正常出行？`` → ``去美国可不可以正常修行？``

依據：
* 提問語意（移居美國後能否正常修行）；
* 音檔字級 onset（FunASR：1290.55「去」／1290.97「美」／1292.33「修」／1293.07「行」，
  「出行」零命中）。

只改字、不改格式（該段為單一 run，直接改 ``run.text``）；存檔後逐段比對全文，
確認全文只有這一處一字之差、其餘段落與圖片／關聯完全保留。

用法::

    cd 問答錄2
    ../tool/word_audio_map2/.venv/bin/python fix_2024_02_15_answer_text.py            # dry-run
    ../tool/word_audio_map2/.venv/bin/python fix_2024_02_15_answer_text.py --apply
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from docx import Document

HERE = Path(__file__).resolve().parent
DOCX = HERE / "2024-2025 TAI师父答疑汇总 - 截止2025年7月12日.docx"

OLD = "去美国可不可以正常出行？"
NEW = "去美国可不可以正常修行？"


def replace_in_paragraph(par) -> int:
    """把 OLD 換成 NEW（跨 run 時合併到第一個命中的 run）。回傳替換次數。"""
    text = par.text
    if OLD not in text:
        return 0
    count = text.count(OLD)
    if count != 1:
        raise SystemExit(f"段落內出現 {count} 次，請人工確認：{text[:60]}")
    runs = par.runs
    hit = None
    for i, r in enumerate(runs):
        if OLD in r.text:
            hit = i
            break
    if hit is None:                       # 跨 run：把整段文字併進第一個 run
        for r in runs[1:]:
            r.text = ""
        runs[0].text = text.replace(OLD, NEW)
        return count
    r = runs[hit]
    r.text = r.text.replace(OLD, NEW)
    # 若 OLD 橫跨後面的 run，把那些 run 清空（保留第一個 run 的格式）
    rest = text.split(OLD, 1)[1]
    consumed = len(r.text) - len(r.text.replace(OLD, NEW))
    tail = rest
    for r2 in runs[hit + 1:]:
        if not tail:
            break
        if len(r2.text) <= len(tail):
            tail = tail[len(r2.text):]
            r2.text = ""
        else:
            r2.text = r2.text[len(tail):]
            tail = ""
    return count


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    doc = Document(DOCX)
    paras = doc.paragraphs
    targets = [p for p in paras if OLD in p.text]
    print(f"文件：{DOCX}")
    print(f"段落數：{len(paras)}；命中「{OLD}」的段落：{len(targets)}")
    if len(targets) != 1:
        print("命中數量異常，未修改。")
        return 1
    par = targets[0]
    idx = paras.index(par)
    print(f"段落 index：{idx}")
    print(f"原文開頭：{par.text[:40]}")
    print(f"run 數：{len(par.runs)}；run[0].bold={par.runs[0].bold if par.runs else None}")

    if not args.apply:
        print("(dry-run；加 --apply 寫回)")
        return 0

    before = [p.text for p in paras]
    n = replace_in_paragraph(par)
    if n != 1:
        print("替換次數異常，未存檔。")
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="docxfix_")) / DOCX.name
    doc.save(tmp)

    # 驗證：逐段文字比對、套件成員／圖片數量
    doc2 = Document(tmp)
    after = [p.text for p in doc2.paragraphs]
    diffs = [(i, before[i], after[i]) for i in range(len(before)) if before[i] != after[i]]
    z_before = zipfile.ZipFile(DOCX)
    z_after = zipfile.ZipFile(tmp)
    names_before = z_before.namelist()
    names_after = z_after.namelist()
    media_before = [n for n in names_before if n.startswith("word/media/")]
    media_after = [n for n in names_after if n.startswith("word/media/")]
    print(f"逐段比對：{len(diffs)} 段有差異")
    for i, b, a in diffs:
        print(f"  #{i}: {b[:34]} → {a[:34]}")
    print(f"套件成員：{len(names_before)} → {len(names_after)}；media："
          f"{len(media_before)} → {len(media_after)}；"
          f"inline_shapes：{len(doc.inline_shapes)} → {len(doc2.inline_shapes)}")
    same_members = names_before == names_after
    print(f"成員清單一致：{same_members}")
    if len(diffs) != 1 or diffs[0][0] != idx or not media_before == media_after \
            or not same_members or len(doc.inline_shapes) != len(doc2.inline_shapes):
        print("驗證未通過，未覆蓋原檔。")
        shutil.rmtree(tmp.parent, ignore_errors=True)
        return 1

    shutil.copy2(tmp, DOCX)
    shutil.rmtree(tmp.parent, ignore_errors=True)
    print(f"已寫回：{DOCX}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
