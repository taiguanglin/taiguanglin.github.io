"""「圖形字」掃描器的守門測試。

背景
----
《楞嚴經》docx→PDF 轉檔把 Word「修訂標記（新增文字）」排成**點陣影像**
（35×33 px）→ PDF「看得到」字，**文字層沒有它**（正典「郁孛之象」成「郁之象」）。
修法見 `tool/books2ebook/fix_lengyan_dropped_glyphs.py`；本測試守的是
**偵測器本身**與**其餘各書**：

1. 合成一個「文字—點陣圖—文字」的小 PDF → 掃描器必須抓到（陽性對照；
   2026-12 曾因只看第一個重疊文字行而漏報，修過一次）。
2. `books/` 底下所有 PDF → 掃描器必須 0 命中（字都在文字層）。
"""

import glob
import os

import pymupdf

import check_dropped_glyphs as scanner

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
BOOKS = os.path.join(ROOT, "books")


def _synthetic_pdf(tmp_path):
    """做一個「郁 □ 之象」的頁面：□ 是點陣影像（文字層沒有它）。"""
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=200)
    # fontname="china-s"：PyMuPDF 內建的簡中 CJK 字型（Helvetica 沒有中文字）
    page.insert_text((30, 60), "郁", fontsize=14, fontname="china-s")
    page.insert_text((70, 60), "之象", fontsize=14, fontname="china-s")
    # 14pt 的方塊圖，落在「郁」與「之象」之間
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 14, 14))
    pix.set_rect(pix.irect, (0, 0, 0))     # 塗黑（空白影像存檔時可能被丟棄）
    page.insert_image(pymupdf.Rect(45, 47, 59, 61),
                      pixmap=pix)
    path = str(tmp_path / "synthetic.pdf")
    doc.save(path)
    doc.close()
    return path


def test_detector_catches_an_inline_raster_glyph(tmp_path):
    """陽性對照：字被圖片取代時，掃描器必須報出來。"""
    path = _synthetic_pdf(tmp_path)
    hits = scanner.scan_book(path)
    assert len(hits) == 1, "應抓到 1 處圖形字，實得 %d：%r" % (len(hits), hits)
    assert hits[0]["kind"] == "raster"
    assert hits[0]["left"] == "郁" and hits[0]["right"] == "之"


def test_no_book_has_graphical_glyphs():
    """books/ 底下所有 PDF 皆不得有圖形字（字都必須在文字層）。"""
    paths = sorted(glob.glob(os.path.join(BOOKS, "*.pdf")))
    # ⚠️ 找不到書目＝失敗（不可靜默 return：會變成沒有守門的空測試）
    assert paths, "找不到任何原檔 PDF：%s" % BOOKS
    for path in paths:
        hits = scanner.scan_book(path)
        assert hits == [], "%s 有疑似圖形字：%r" % (os.path.basename(path), hits[:5])
