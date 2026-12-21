#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性錯字修正（2026-12-21）：問答錄2 源檔（2×docx + 2×PDF）+ audio_map* JSON。

原則（沿襲 fix_2024_02_15_answer_text.py 與 commit 5290e61）：
* 只改字、不改格式；docx 用 run 級替換（跨 run 時併進第一個命中 run）。
* PDF 用「單字 redact + 同位插入」：全部替換皆等長，故只 redact 錯字本身的
  bbox，再以原 span 的字級／顏色／原點插入正字——版面零位移。
  （PyMuPDF 內建 CJK 字型 china-ss/china-s 與原嵌入字型外觀略有差異，
  與 fix_lengyan_dropped_glyphs.py 先例同級取捨。）
* audio_map/*.json（PDF 月）：改 q_text / q_preview / answer_text / answer_preview，
  不碰 srt_preview（原始 ASR）。question_id 的連動在重建後另行處理
  （見 rebuild 後步驟），本腳本不動 id。
* audio_map2/*.json（Word 月）：同上四欄；內部 question_id 不動
  （注入走 chapter_question_ids，重建後另行同步）。

用法：
    cd 問答錄2
    ../tool/word_audio_map2/.venv/bin/python fix_typos_20261221.py            # dry-run
    ../tool/word_audio_map2/.venv/bin/python fix_typos_20261221.py --apply
"""
from __future__ import annotations

import argparse
import re
import json
import sys
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SCR = Path('/private/var/folders/lb/m5sx7pqs38lbpcy9fqf807j40000gn/T/opencode/typo')

DOCX_ARC = HERE / "2024-2025 TAI师父答疑汇总 - 截止2025年7月12日.docx"
DOCX_MAIN = HERE / "wenda2_250810_截止25年5月17日答疑_含图版.docx"
PDF_JUN = HERE / "2025年6月-9月答疑合并（未分类）.pdf"
PDF_NOV = HERE / "2025年11月-2026年3月答疑合并（未分类）.pdf"

# ---------------------------------------------------------------- docx 修正表
# (para_index, old, new, expected_count)
DOCX_FIXES = {
    DOCX_ARC.name: [
        (57, "时侯", "时候", 1), (6506, "反影", "反映", 1), (7057, "第子", "弟子", 1),
        (11547, "俩侧", "两侧", 1), (12163, "真得", "真的", 1), (12525, "戰筝", "戰爭", 1),
        (15401, "时侯", "时候", 1), (17311, "即然", "既然", 1), (17624, "真得", "真的", 1),
        (18209, "遗经", "遗精", 1), (18242, "倒底", "到底", 1), (18578, "影想", "影响", 1),
        (29402, "按排", "安排", 1), (32354, "只后", "之后", 1), (34456, "俩侧", "两侧", 1),
        (34457, "俩侧", "两侧", 2), (35279, "撑握", "掌握", 1), (40610, "时侯", "时候", 1),
        (41203, "陪養", "培養", 1), (44039, "眼晴", "眼睛", 1), (45309, "加致", "加至", 1),
        (45316, "眼晴", "眼睛", 1), (16278, "真得", "真的", 1),
    ],
    DOCX_MAIN.name: [
        (611, "时侯", "时候", 1), (2940, "真得", "真的", 1), (4778, "按排", "安排", 1),
        (5449, "真得", "真的", 1), (5503, "即然", "既然", 1), (7739, "时侯", "时候", 1),
        (7873, "戰筝", "戰爭", 1), (9224, "第子", "弟子", 1), (11537, "影想", "影响", 1),
        (11895, "遗经", "遗精", 1), (12511, "只后", "之后", 1), (13075, "俩侧", "两侧", 3),
        (13088, "俩侧", "两侧", 1), (13175, "倒底", "到底", 1), (15696, "真得", "真的", 1),
        (17189, "反影", "反映", 1), (17978, "撑握", "掌握", 1),
    ],
}

# ---------------------------------------------------------------- PDF 修正表
# (page1based, old, new, context_flat_regex)
# old/new 等長；context 以「去換行後的頁文本」比對，命中處前後 16 字窗。
PDF_FIXES = {
    PDF_JUN.name: [
        (27, "侯", "候", r"有时\s*侯散乱些"),
        (149, "陪", "培", r"慢走十小時陪養情緒"),
        (321, "晴", "睛", r"感觉眼晴发干发涩"),
        (635, "致", "至", r"数量加致了一百五十个"),
        (636, "晴", "睛", r"我眼晴是半闭的"),
        (862, "犹", "尤", r"血沫子，犹其是熬腿疼"),
        (1091, "愿", "原", r"这是什么愿因"),
    ],
    PDF_NOV.name: [
        (139, "俩", "两", r"气走俩肾"),
        (139, "俩", "两", r"脊柱俩\s*侧经络"),
        (1009, "立", "里", r"花钱在那立也可以"),
        (1022, "感观", "观感", r"这样的感观\s*给人的情绪"),
        (1323, "倒", "到", r"我倒底要怎么"),
        (1380, "遗", "疑", r"有一个边地遗城"),
        (1479, "记", "际", r"达到边记效应了"),
        (1544, "犹", "尤", r"增长，犹其工业革命后"),
        (1555, "渡", "度", r"念咒的速渡，看了过往"),
        (1555, "渡", "度", r"文字妄想，速渡应该不重要"),
        (1582, "担", "耽", r"导致成癌担误冶疗"),
        (1582, "冶", "治", r"[担耽]误冶疗"),
        (1582, "担", "耽", r"还是被担误的病情"),
    ],
}

# ---------------------------------------------------------------- JSON 修正表
# JSON 欄位替換以 (old, new, context_flat_regex) 表示；context 比對該欄位去換行文本。
J = [("时侯", "时候", None), ("陪养", "培养", None), ("眼晴", "眼睛", None),
     ("加致", "加至", None), ("犹其", "尤其", None), ("愿因", "原因", None),
     ("俩肾", "两肾", None), ("俩侧", "两侧", None), ("那立", "那里", None),
     ("倒底", "到底", None), ("边地遗城", "边地疑城", None), ("边记效应", "边际效应", None),
     ("速渡", "速度", None), ("冶疗", "治疗", None), ("担误", "耽误", None),
     ("按排", "安排", None), ("影想", "影响", None), ("遗经", "遗精", None),
     ("只后", "之后", None), ("第子", "弟子", None), ("撑握", "掌握", None),
     ("反影", "反映", None), ("即然", "既然", None),
     ("感观给人", "观感给人", None)]  # 感观察（合法）不含「感观给人」，天然安全

AM1_MONTHS = ["2025-06", "2025-07", "2025-08", "2025-09", "2025-11", "2025-12",
              "2026-01", "2026-02", "2026-03"]
AM2_MONTHS = ["2024-02", "2024-03", "2024-04", "2024-05", "2024-06", "2024-07",
              "2024-08", "2024-09", "2024-10", "2024-11", "2024-12",
              "2025-01", "2025-02", "2025-03", "2025-04", "2025-05"]
FIELDS = ["q_text", "q_preview", "answer_text", "answer_preview"]


def replace_in_paragraph(par, old, new, expected):
    count = par.text.count(old)
    if count != expected:
        return count
    runs = par.runs
    remaining = expected
    for r in runs:
        if old in r.text and remaining > 0:
            n = r.text.count(old)
            r.text = r.text.replace(old, new)
            remaining -= n
    if remaining > 0:  # 跨 run：併進第一個 run
        text = par.text.replace(old, new)
        for r in runs[1:]:
            r.text = ""
        runs[0].text = text
    return count


def fix_docx(path, fixes, apply):
    doc = Document(path)
    paras = doc.paragraphs
    done = 0
    for idx, old, new, expected in fixes:
        if idx >= len(paras):
            print(f"  !! {path.name} para{idx} 超界"); continue
        n = paras[idx].text.count(old)
        if n != expected:
            print(f"  !! {path.name} para{idx}「{old}」出現 {n} 次（預期 {expected}）："
                  f"{paras[idx].text[:60]}")
            continue
        if apply:
            replace_in_paragraph(paras[idx], old, new, expected)
        done += expected
        print(f"  {'APPLY' if apply else 'DRY  '} {path.name} para{idx} {old}->{new} x{expected}")
    if apply:
        doc.save(path)
    return done


def _flat(t):
    return t.replace('\n', '').replace(' ', '')


def fix_pdf(path, fixes, apply):
    pdf = fitz.open(path)
    done = 0
    used = {}  # page_index -> set of rect keys already consumed
    for pno, old, new, ctx in fixes:
        page = pdf[pno - 1]
        used.setdefault(pno - 1, set())
        raw = page.get_text()
        flat = _flat(raw)
        m = re.search(ctx, flat)
        if not m:
            print(f"  !! {path.name} p{pno} context 未命中：{ctx}"); continue
        prefix = m.group(0)
        key = prefix[:prefix.index(old)] if old in prefix else prefix
        hits = page.search_for(old)
        if not hits and len(old) > 1:
            hits = []
            for ch in old:
                hits.extend(page.search_for(ch))
        hits = sorted(hits, key=lambda r: (round(r.y0, 1), r.x0))
        cands = []
        for r in hits:
            if id(r) in used[pno - 1] or (round(r.x0,1), round(r.y0,1)) in used[pno - 1]:
                continue
            clip = fitz.Rect(r.x0 - 30, r.y0 - 20, r.x1 + 30, r.y1 + 20)
            around = _flat(page.get_text(clip=clip))
            if key[-8:] and key[-8:] in around:
                cands.append(r)
        if not cands:  # 寬鬆 A：僅比對 key 尾 2 字
            for r in hits:
                if (round(r.x0,1), round(r.y0,1)) in used[pno - 1]:
                    continue
                clip = fitz.Rect(r.x0 - 30, r.y0 - 20, r.x1 + 30, r.y1 + 20)
                if key[-2:] in _flat(page.get_text(clip=clip)):
                    cands.append(r)
        if not cands:  # 寬鬆 B：全寬垂直帶（錯字在行首、前文在上一行行尾）
            band = _flat(page.get_text(clip=fitz.Rect(0, hits[0].y0 - 22,
                                                      page.rect.width, hits[0].y1 + 22)))
            if key[-8:] and key[-8:] in band:
                cands = [r for r in hits
                         if (round(r.x0,1), round(r.y0,1)) not in used[pno - 1]]
            elif key[-2:] in band:
                cands = [r for r in hits
                         if (round(r.x0,1), round(r.y0,1)) not in used[pno - 1]]
        if len(cands) != 1:
            print(f"  !! {path.name} p{pno}「{old}」候選 {len(cands)} 個，需人工"); continue
        r = cands[0]
        used[pno - 1].add((round(r.x0,1), round(r.y0,1)))
        d = page.get_text("dict", clip=fitz.Rect(r.x0 - 2, r.y0 - 2, r.x1 + 2, r.y1 + 2))
        size, color, origin = 10.5, (0, 0, 0), fitz.Point(r.x0, r.y1 - 1.5)
        for bl in d.get("blocks", []):
            for ln in bl.get("lines", []):
                for sp in ln.get("spans", []):
                    size = sp["size"]; color = sp["color"]
                    origin = fitz.Point(sp["origin"][0], sp["origin"][1])
                    break
        if apply:
            page.add_redact_annot(r)
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
            cname = "china-ss" if _has_cjk(new) else "helv"
            page.insert_text(origin, new, fontsize=size, fontname=cname,
                             color=_int_to_rgb(color))
        done += 1
        print(f"  {'APPLY' if apply else 'DRY  '} {path.name} p{pno} {old}->{new}")
    if apply:
        tmp = path.with_suffix(".tmp.pdf")
        pdf.save(tmp, garbage=3, deflate=True)
        pdf.close()
        tmp.replace(path)
        return done
    pdf.close()
    return done


def _has_cjk(s):
    return any('\u4e00' <= c <= '\u9fff' or '\u3400' <= c <= '\u4dbf' for c in s)


def _int_to_rgb(c):
    return ((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)


def fix_json(fam, months, apply):
    total = 0
    for mo in months:
        sub = "audio_map" if fam == "am1" else "audio_map2"
        path = REPO / sub / f"{mo}.json"
        if not path.exists():
            continue
        data = json.load(open(path))
        segs = ([s for sess in data.get("sessions", []) for s in sess.get("segments", [])]
                if "sessions" in data else data.get("segments", []))
        changed = 0
        for seg in segs:
            for field in FIELDS:
                txt = seg.get(field)
                if not txt:
                    continue
                nt = txt
                for old, new, _ctx in J:
                    nt = nt.replace(old, new)
                if nt != txt:
                    seg[field] = nt
                    changed += 1
        if changed and apply:
            json.dump(data, open(path, "w"), ensure_ascii=False, indent=2)
        if changed:
            total += changed
            print(f"  {'APPLY' if apply else 'DRY  '} {sub}/{mo}.json 欄位修改 {changed}")
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    apply = args.apply
    print(f"== mode: {'APPLY' if apply else 'DRY-RUN'} ==")
    t = 0
    for name, fixes in DOCX_FIXES.items():
        t += fix_docx(HERE / name, fixes, apply)
    for name, fixes in PDF_FIXES.items():
        t += fix_pdf(HERE / name, fixes, apply)
    t += fix_json("am1", AM1_MONTHS, apply)
    t += fix_json("am2", AM2_MONTHS, apply)
    print(f"total fixes: {t}")



if __name__ == "__main__":
    main()
