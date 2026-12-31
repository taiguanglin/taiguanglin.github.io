"""《楞嚴經》原檔 PDF：docx→PDF 轉檔把「修訂新增字」點陣化，文字層少字。

**為什麼要修原檔**
師父的 Word 用修訂標記排《楞嚴經》，docx→PDF 轉檔時把新增字轉成**點陣影像**
（35×33 px）放進修訂框 → PDF「看得到」字，**文字層卻沒有它**。結果電子書少字：

- 正典「郁**孛**之象，則紆昏塵；澄霽斂氛，又觀清淨」少了「孛」（全書 10 處）；
- 第 8 期章首經文「猶恃**憫**憐」少了「憫」（1 處）。

修法見 `tool/books2ebook/fix_lengyan_dropped_glyphs.py`：把點陣影像換成**真
文字**（同字型、同字級、插在原字後方 → 抽出順序與版面一致）。

本測試守門兩件事：
1. 原檔 PDF 的**文字層**確實含「孛 ×11、犹恃㤭怜」（不是只有圖）；
2. 全書再沒有「被圖片化的掉字」（修補工具冪等，找不到要修的框）。
"""

import os

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
PDF = os.path.join(ROOT, "books", "09 Tai师父讲《楞严经》(未完).pdf")


def _pdf_text():
    # ⚠️ **不可用「檔案不存在就 return」**：本測試曾因 ROOT 少算一層
    # （tests→books2ebook→tool，應再到 repo 根）而**整個靜默跳過**，
    # 等於沒有守門。找不到原檔＝失敗，必須讓它跳出來。
    assert os.path.exists(PDF), "找不到原檔 PDF：%s" % PDF
    doc = pymupdf.open(PDF)
    try:
        return "".join(page.get_text() for page in doc)
    finally:
        doc.close()


def test_lengyanjing_pdf_text_layer_has_the_dropped_glyphs():
    """文字層必須有「孛 ×11、犹恃㤭怜」——原本只有點陣影像，抽不出來。"""
    text = _pdf_text()
    # 原有 10 處，加上第 14 期注文「尘飞为孛」（2026-12-31 由「微薄」改正）。
    assert text.count("孛") == 11, "「孛」應有 11 處，實得 %d" % text.count("孛")
    # 補回的「憫」2026-12-31 依原典（猶恃憍憐）與同講另兩處改為「㤭」。
    assert text.count("犹恃㤭怜") >= 2, "「犹恃㤭怜」應至少 2 處，實得 %d" % text.count("犹恃㤭怜")
    for phrase in ("郁孛之象", "郁孛还尘"):
        assert phrase in text, "缺少「%s」" % phrase


def test_lengyanjing_pdf_has_no_rasterised_dropped_glyph():
    """全書不得再有「圖片化的掉字」（修補工具跑 --check 應顯示無須修正）。"""
    assert os.path.exists(PDF), "找不到原檔 PDF：%s" % PDF
    import fix_lengyan_dropped_glyphs as fixer
    doc = pymupdf.open(PDF)
    try:
        assert fixer.plan(doc) == [], "仍有未被補回的点陣掉字"
    finally:
        doc.close()
