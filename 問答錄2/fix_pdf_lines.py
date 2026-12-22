#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PDF 錯字修正（整行重建版）。

先例（fix_lengyan_dropped_glyphs.py / 5290e61）允許以系統字型重寫文字層；
本腳本把「含錯字的一行」整行 redact 後以 TextWriter(china-ss) 原位重寫，
使 pdf_parser 的 (y0,x0) 行排序讀到**單一完整行**——不會像逐字插入那樣
讓正字自成一行、打亂段落順序（2026-12-21 實測逐字插入失敗，已 git 還原）。

同一行的多個修正一次完成（例如 p139「气走俩肾，脊柱俩」的兩個 俩）。

用法：
    ../tool/word_audio_map2/.venv/bin/python fix_pdf_lines.py           # dry-run
    ../tool/word_audio_map2/.venv/bin/python fix_pdf_lines.py --apply
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
PDF_JUN = HERE / "2025年6月-9月答疑合并（未分类）.pdf"
PDF_NOV = HERE / "2025年11月-2026年3月答疑合并（未分类）.pdf"

# (page1based, old, new, context_flat_regex)
PDF_FIXES = {
    PDF_JUN.name: [
        (27, "侯", "候", r"有时\s*侯散乱些"),
        (149, "陪養", "培養", r"慢走十小時陪養情緒"),
        (321, "眼晴", "眼睛", r"感觉眼晴发干发涩"),
        (635, "加致", "加至", r"数量加致了一百五十个"),
        (636, "眼晴", "眼睛", r"我眼晴是半闭的"),
        (862, "犹其", "尤其", r"血沫子，犹其是熬腿疼"),
        (1091, "愿因", "原因", r"这是什么愿因"),
    ],
    PDF_NOV.name: [
        (139, "俩", "两", r"气走俩肾"),
        (139, "俩", "两", r"脊柱俩\s*侧经络"),
        (1009, "那立", "那里", r"花钱在那立也可以"),
        (1022, "感观", "观感", r"这样的感观\s*给人的情绪"),
        (1323, "倒底", "到底", r"我倒底要怎么"),
        (1380, "边地遗城", "边地疑城", r"有一个边地遗城"),
        (1479, "边记效应", "边际效应", r"达到边记效应了"),
        (1544, "犹其", "尤其", r"增长，犹其工业革命后"),
        (1555, "速渡", "速度", r"念咒的速渡，看了过往"),
        (1555, "速渡", "速度", r"文字妄想，速渡应该不重要"),
        (1582, "担误冶疗", "耽误治疗", r"导致成癌担误冶疗"),
        (1582, "担误", "耽误", r"还是被担误的病情"),
        # ── 2026-12-22 深度錯字複查（第二輪）──
        (111, "百汇穴这一段", "百会穴这一段", r"玉枕穴-百汇穴这一段"),
        (111, "回到玉枕穴-百汇穴", "回到玉枕穴-百会穴", r"又回到玉枕穴-百汇穴"),
        (112, "百汇玉枕", "百会玉枕", r"从百汇玉枕那来的气"),
        (112, "百汇-玉枕", "百会-玉枕", r"头顶百汇-玉枕这一段"),
        (1387, "饿殛", "饿死", r"直接主动饿殛，挂之前"),
        (186, "做为", "作为", r"李四做为中间人"),
        (247, "俢行", "修行", r"给某个俢行人提供"),
        (281, "既使", "即使", r"既使新冠感染高烧"),
        (542, "烦燥", "烦躁", r"升起一股烦燥导致"),
        (543, "烦燥", "烦躁", r"升起一股烦燥导致"),
        (606, "\x00\x00", "", r"靠自己改变"),
        (628, "对像", "对象", r"报复对像存在于"),
        (669, "二褝", "二禅", r"修到二褝三禅"),
        (741, "自已", "自己", r"担心自已在人间"),
        (893, "打座", "打坐", r"打座就异常的艰难"),
        (954, "做为", "作为", r"你做为子女也可以"),
        (1077, "做为", "作为", r"但做为妈妈"),
        (1097, "自已", "自己", r"发心之人自已按"),
        (1125, "畜牲", "畜生", r"维度的畜牲道的生物"),
        (1235, "打座", "打坐", r"整体来说打座对你"),
        (1248, "当缛子", "当褥子", r"把那狗的皮当缛子"),
        (1267, "畜牲", "畜生", r"天人畜牲见到你"),
        (1729, "这佧", "这个", r"再来人和这佧世界"),
        (1785, "修练", "修炼", r"觉醒，修练，能量"),
    ],
}
PDF_FIXES[PDF_JUN.name].extend([
    # ── 2026-12-22 深度錯字複查（第二輪）──
    (501, "畜牲", "畜生", r"修罗，人，畜牲，鬼道"),
    (501, "畜牲", "畜生", r"为何畜牲类会设置"),
    (520, "既使", "即使", r"既使在荒郊野外"),
    (590, "卤", "囟", r"攻击卤门及百"),
    (590, "汇", "会", r"汇穴，百汇开"),
    (590, "汇", "会", r"汇穴，百汇开"),
    (624, "供俸", "供奉", r"还只供俸这位佛"),
    (739, "松驰", "松弛", r"疏通松驰感"),
    # p935「对像我这样的人」＝對＋像我這樣的人（非錯字），刻意不修。
    (1075, "自已", "自己", r"自已也没那么心急"),
])


def flat(t: str) -> str:
    return t.replace("\n", "").replace(" ", "")


def line_of_char(page, rect):
    """回傳包含 rect 的 rawdict line（dict）。"""
    rd = page.get_text("rawdict")
    best = None
    for bl in rd["blocks"]:
        for ln in bl.get("lines", []):
            lb = fitz.Rect(ln["bbox"])
            if lb.intersects(rect):
                inter = fitz.Rect(lb) & rect
                if best is None or inter.get_area() > best[0]:
                    best = (inter.get_area(), ln)
    return best[1] if best else None


def fix_page(pdf, pno, fixes, apply):
    page = pdf[pno - 1]
    done = 0
    # 逐 fix 找 rawdict line，收集「行 → 該行的所有修正」
    line_fixes = {}  # (bbox key) -> [line, [(old,new,ctx)...]]
    for old, new, ctx in fixes:
        m = re.search(ctx, flat(page.get_text()))
        if not m:
            print(f"  !! p{pno} context 未命中：{ctx}")
            continue
        if "\x00" in old:
            # NUL／亂碼字：search_for 找不到，直接掃 rawdict 行
            rd = page.get_text("rawdict")
            hit_ln = None
            for bl in rd["blocks"]:
                for ln in bl.get("lines", []):
                    t = "".join(ch["c"] for sp in ln["spans"] for ch in sp["chars"])
                    if "\x00" in t:
                        hit_ln = ln
            if hit_ln is None:
                print(f"  !! p{pno} 找不到含 NUL 的行")
                continue
            text = "".join(ch["c"] for sp in hit_ln["spans"] for ch in sp["chars"])
            new_text = text.replace("\x00", "")
            if new_text == text:
                continue
            size = max(sp["size"] for sp in hit_ln["spans"])
            origin = fitz.Point(*hit_ln["spans"][0]["chars"][0]["origin"])
            if apply:
                page.add_redact_annot(fitz.Rect(hit_ln["bbox"]) + (-1, -1, 1, 1))
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
                tw = fitz.TextWriter(page.rect, color=(0, 0, 0))
                tw.append(origin, new_text, font=SHARED_FONT, fontsize=size)
                tw.write_text(page)
            done += 1
            print(f"  {'APPLY' if apply else 'DRY  '} p{pno} NUL 清除：{text[:26]!r} -> {new_text[:26]!r}")
            continue
        rects = page.search_for(old)
        if not rects:
            # 跨行斷字（如 時⏎侯）：逐字搜尋再合併 bbox
            rects = []
            for ch in set(old):
                rects.extend(page.search_for(ch))
            # 保留與 context 前綴相近者：取全部候選中、位於同 y 帶者
        if not rects:
            print(f"  !! p{pno} search_for 失敗：{old}")
            continue
        key = m.group(0)[: m.group(0).index(old)] if old in m.group(0) else m.group(0)
        hit = None
        for r in sorted(rects, key=lambda r: (round(r.y0, 1), r.x0)):
            clip = fitz.Rect(r.x0 - 40, r.y0 - 22, r.x1 + 40, r.y1 + 22)
            around = flat(page.get_text(clip=clip))
            if (key[-8:] and key[-8:] in around) or key[-2:] in around:
                hit = r
                break
        if hit is None:
            # 全寬垂直帶 fallback
            band = flat(page.get_text(clip=fitz.Rect(
                0, rects[0].y0 - 22, page.rect.width, rects[0].y1 + 22)))
            if key[-8:] in band or key[-2:] in band:
                hit = sorted(rects, key=lambda r: (round(r.y0, 1), r.x0))[0]
        if hit is None:
            print(f"  !! p{pno}「{old}」無候選")
            continue
        ln = line_of_char(page, hit)
        if ln is None:
            print(f"  !! p{pno} 找不到所屬行")
            continue
        lb = fitz.Rect(ln["bbox"])
        lkey = (round(lb.x0, 1), round(lb.y0, 1), round(lb.x1, 1), round(lb.y1, 1))
        ent = line_fixes.setdefault(lkey, [ln, []])
        ent[1].append((old, new, ctx))
    # 逐行套用
    for lid, (ln, fx) in line_fixes.items():
        text = "".join(ch["c"] for sp in ln["spans"] for ch in sp["chars"])
        new_text = text
        for old, new, _ctx in fx:
            if old not in new_text:
                print(f"  !! p{pno} 行內找不到「{old}」：{text[:40]}")
                new_text = None
                break
            new_text = new_text.replace(old, new, 1)
        if new_text is None or new_text == text:
            continue
        if DUMP is not None:
            DUMP.append({"page": pno, "new_text": new_text})
        size = max(sp["size"] for sp in ln["spans"])
        origin = fitz.Point(*ln["spans"][0]["chars"][0]["origin"])
        lb = fitz.Rect(ln["bbox"])
        if apply:
            page.add_redact_annot(lb + (-1, -1, 1, 1))
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
            tw = fitz.TextWriter(page.rect, color=(0, 0, 0))
            tw.append(origin, new_text, font=SHARED_FONT, fontsize=size)
            tw.write_text(page)
        done += len(fx)
        print(f"  {'APPLY' if apply else 'DRY  '} p{pno} 行重寫：{text[:26]}… -> {new_text[:26]}…")
    return done


SHARED_FONT = fitz.Font("china-ss")
DUMP = None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dump", default=None, help="輸出改寫行文字 JSON（乾跑收集用）")
    ap.add_argument("--fontfile", default=None, help="以指定字型檔嵌入（預先子集化）")
    args = ap.parse_args()
    if args.fontfile:
        global SHARED_FONT
        SHARED_FONT = fitz.Font(fontfile=args.fontfile)
    global DUMP
    if args.dump:
        DUMP = []
    total = 0
    for name, fixes in PDF_FIXES.items():
        pdf = fitz.open(name)
        by_page = {}
        for pno, old, new, ctx in fixes:
            by_page.setdefault(pno, []).append((old, new, ctx))
        for pno in sorted(by_page):
            total += fix_page(pdf, pno, by_page[pno], args.apply)
        if args.apply:
            tmp = str(name) + ".tmp"
            try:
                pdf.subset_fonts()
            except Exception as e:
                print(f"  (subset_fonts skip: {e})")
            pdf.save(tmp, garbage=4, deflate=True)
            pdf.close()
            Path(tmp).replace(name)
        else:
            pdf.close()
    if args.dump and DUMP is not None:
        import json as _json
        _json.dump(DUMP, open(args.dump, "w"), ensure_ascii=False)
        print(f"dumped {len(DUMP)} lines -> {args.dump}")
    print(f"total line-fixes: {total}")


if __name__ == "__main__":
    main()
