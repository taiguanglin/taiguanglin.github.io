#!/usr/bin/env python3
"""掃描 `books/*.pdf`：有沒有「圖形字」（字看得見、文字層卻沒有）。

背景
----
《楞嚴經》的 docx→PDF 轉檔把 Word「修訂標記（新增文字）」排成**點陣影像**
（35×33 px）→ PDF「看得到」字，**文字層沒有它** → 電子書整段少一個字
（正典「郁孛之象」成「郁之象」）。已用 `fix_lengyan_dropped_glyphs.py` 修回。

同類缺陷可能出現在任何一本書（字被圖片化、或被轉成向量路徑），故本工具
把「圖形字」的判斷做成**可重複執行的掃描**：

1. **點陣字**：頁面上有一張小圖（≤60pt），且落在文字行的高度帶內、
   左右兩側都有文字 → 疑似字被圖片取代。
2. **向量字**：頁面上有一塊「形狀複雜的填色路徑」（≥20 個控制點，字級大小
   4–30pt），且落在文字行的高度帶內、左右兩側都有文字 → 疑似字被轉成
   向量圖形。

⚠️ 判定「左右兩側都有文字」時，要看**同一水平帶上的所有文字行**，不可只看
第一行：掉字的點陣影像常常落在「前一個字」（如「郁」自成一行）與「後文」
（如「之象，则纡昏尘…」）兩行之間，只看第一行會漏報（2026-12 實測）。

刻意**不算**的情況（皆已人工確認，屬版面元素而非字）：

- 整頁掃描／照片、頁面邊欄的固定位置裝飾（如《坐禪之問答錄》左右側的長條、
  《次世代版終極佛法》的右邊章戳）；
- **修訂標記的高亮矩形**（黃色／白色、4 個控制點的矩形）與圖表用的虛線
  （線段／曲線）——前者是 Word 修訂的底色、後者是圖表的 leader 線。

用法
----
    tool/word_audio_map2/.venv/bin/python tool/books2ebook/check_dropped_glyphs.py
    tool/word_audio_map2/.venv/bin/python tool/books2ebook/check_dropped_glyphs.py --json

有疑似圖形字 → exit 1（並印出頁碼與上下文）；全部乾淨 → exit 0。
"""

import argparse
import glob
import json
import os
import sys
import unicodedata

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BOOKS = os.path.join(ROOT, "books")

# 判定門檻
MAX_IMG_PT = 60.0        # 小於此尺寸的圖才可能是「一個字」
GLYPH_MIN_PT = 4.0       # 向量字形的最小邊
GLYPH_MAX_PT = 30.0      # 向量字形的最大邊（≈ 字級 26pt）
MIN_PATH_POINTS = 20     # 向量字形會有數十個控制點；矩形只有 4 點


def _has_cjk(text):
    """字串是否含中日韓統一表意文字（用來排除「點點點」leader 線的誤報）。"""
    for ch in text:
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            return True
    return False


def _line_bands(page):
    """頁面上的文字行：(bbox, 文字, [(字元 bbox, 字)])。"""
    out = []
    for block in page.get_text("rawdict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            txt = "".join(c["c"] for s in line["spans"] for c in s["chars"])
            if not txt.strip():
                continue
            chars = [(c["bbox"], c["c"]) for s in line["spans"] for c in s["chars"]]
            out.append((line["bbox"], txt, chars))
    return out


def _context(bands, rect):
    """回傳 (同一水平帶上的文字行, 左邊最近字, 右邊最近字, 兩側間距)。

    把**所有**與影像垂直重疊的文字行的字元一起收集：左邊＝影像左側的字、
    右邊＝影像右側的字。掉字的點陣影像常落在「前一個字」與「後文」兩行之
    間，只看第一行會誤判成「右邊沒字」而漏報。

    只取**最近**的一個字（並附間距）：圖表裡的「點點點」leader 線兩側最近
    的字是「.」，不是中文 → 可藉此排除那類版面裝飾（否則會大量誤報）。
    """
    left_chars, right_chars, texts = [], [], []
    for bbox, txt, chars in bands:
        if not (rect[1] < bbox[3] and rect[3] > rect[1]):
            continue
        texts.append(txt)
        for cb, c in chars:
            if cb[2] <= rect[0] + 1.0:
                left_chars.append((cb[2], c))
            if cb[0] >= rect[2] - 1.0:
                right_chars.append((cb[0], c))
    left_char = left_gap = right_char = right_gap = None
    if left_chars:
        x, c = max(left_chars)
        left_char, left_gap = c, rect[0] - x
    if right_chars:
        x, c = min(right_chars)
        right_char, right_gap = c, x - rect[2]
    return (" / ".join(texts[:2]), left_char, left_gap, right_char, right_gap)


MAX_NEIGHBOUR_GAP = 30.0   # 掉字的左右鄰字與圖形的間距應在一兩個字寬內


def scan_page(page):
    """回傳此頁的疑似圖形字清單。"""
    hits = []
    bands = _line_bands(page)
    if not bands:
        return hits

    # 1) 點陣字
    for info in page.get_image_info():
        bb = info["bbox"]
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        if w > MAX_IMG_PT or h > MAX_IMG_PT:
            continue
        txt, left, lgap, right, rgap = _context(bands, bb)
        if not txt:
            continue
        if not (left and right and _has_cjk(left) and _has_cjk(right)):
            continue
        if lgap > MAX_NEIGHBOUR_GAP or rgap > MAX_NEIGHBOUR_GAP:
            continue
        hits.append({"kind": "raster", "bbox": [round(v, 1) for v in bb],
                     "size": [round(w, 1), round(h, 1)],
                     "page_text": txt[:60], "left": left, "right": right})

    # 2) 向量字（複雜路徑；矩形＝修訂高亮、線段＝圖表虛線 → 不算）
    for item in page.get_drawings():
        r = item.get("rect")
        if r is None or item.get("fill") is None:
            continue
        w, h = r.width, r.height
        if not (GLYPH_MIN_PT <= w <= GLYPH_MAX_PT
                and GLYPH_MIN_PT <= h <= GLYPH_MAX_PT):
            continue
        points = sum(len(it[1]) for it in item["items"])
        kinds = set(it[0] for it in item["items"])
        if points < MIN_PATH_POINTS or kinds <= {"re"}:
            continue
        txt, left, lgap, right, rgap = _context(bands, (r.x0, r.y0, r.x1, r.y1))
        if not txt or not (left and right and _has_cjk(left) and _has_cjk(right)):
            continue
        if lgap > MAX_NEIGHBOUR_GAP or rgap > MAX_NEIGHBOUR_GAP:
            continue
        hits.append({"kind": "vector", "bbox": [round(r.x0, 1), round(r.y0, 1),
                                                round(r.x1, 1), round(r.y1, 1)],
                     "size": [round(w, 1), round(h, 1)], "points": points,
                     "page_text": txt[:60], "left": left, "right": right})
    return hits


def scan_book(path):
    doc = pymupdf.open(path)
    try:
        out = []
        for i, page in enumerate(doc):
            for hit in scan_page(page):
                hit["page"] = i + 1
                out.append(hit)
        return out
    finally:
        doc.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--books-dir", default=BOOKS)
    ap.add_argument("--json", action="store_true", help="輸出 JSON")
    args = ap.parse_args()

    paths = sorted(glob.glob(os.path.join(args.books_dir, "*.pdf")))
    if not paths:
        print("找不到 PDF：%s" % args.books_dir)
        return 1

    report = {}
    total = 0
    for path in paths:
        hits = scan_book(path)
        report[os.path.basename(path)] = hits
        total += len(hits)
        if not args.json:
            print("%-52s %s" % (os.path.basename(path),
                                "OK（無圖形字）" if not hits
                                else "⚠ %d 處疑似圖形字" % len(hits)))
            for h in hits:
                print("   p%-5d [%s] %s×%s  左「%s」右「%s」  行：%s"
                      % (h["page"], h["kind"], h["size"][0], h["size"][1],
                         h["left"], h["right"], h["page_text"]))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    if total:
        print("\n共 %d 處疑似圖形字，需人工確認。" % total)
        return 1
    print("\n全部 %d 本：未發現圖形字（字皆在文字層）。" % len(paths))
    return 0


if __name__ == "__main__":
    sys.exit(main())
