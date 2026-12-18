"""PDF 抽取層：同一視覺行被拆成兩段文字物件時要接回來。

**為什麼這件事會變成內容錯誤**
《楞嚴經》的 docx→PDF 轉檔把 Word 的「修訂標記（新增文字）」排成獨立的
文字物件：新增的字（例：經文「**郁**之象，则纡昏尘」）以斜體排出，且與後文
之間留一截空白。PyMuPDF 因此把**同一個視覺行**回傳成兩個 line 物件。

解析器以「x0 是否縮排」判斷新段落（`parsers._is_indent_start`），續行因為
x0 較大而被誤判成新段落開頭 → 產生**只剩一個字的段落**：
`audio_map3/lengyanjing.json` 第 14 期第 78 段的「郁」就是這樣來的，
書裡其他八處同型斷句也一併受害。

處置在**抽取層**（`extract._merge_baseline_fragments`）：同一個 block 內、
同一基線、水平間隙小於 1.8 倍字級的片段接回同一行。文字與順序完全不變，
只是把被轉檔打斷的視覺行接回去。跨欄／頁眉／表格的片段分屬不同 block，
間隙也遠大於門檻，不會被誤併。
"""

import json
import re

from extract import _BASELINE_GAP_FACTOR, _merge_baseline_fragments


def _frag(text, x0, x1, baseline=300.0, size=13.9, font="KaiTi"):
    return {
        "text": text, "size": size, "font": font, "fonts": (font,),
        "x0": x0, "x1": x1, "y0": baseline - 13.7, "baseline": baseline,
        "span_info": ((text, font, size),),
    }


def test_same_baseline_adjacent_fragments_are_merged():
    frags = [_frag("郁", 118.6, 132.5), _frag("之象，则纡昏尘；", 155.4, 272.6)]
    merged = _merge_baseline_fragments(frags)
    assert len(merged) == 1
    assert merged[0]["text"] == "郁之象，则纡昏尘；"
    assert merged[0]["x0"] == 118.6          # 仍以縮排起頭 → 段落起點不變
    assert merged[0]["x1"] == 272.6


def test_different_baseline_is_not_merged():
    """換行（下一視覺行）不是同一行，不得併。"""
    frags = [_frag("遍是空性；郁", 90.0, 177.3, baseline=690.8),
             _frag("之象，则纡昏尘；", 90.0, 272.6, baseline=716.8)]
    assert len(_merge_baseline_fragments(frags)) == 2


def test_large_gap_is_not_merged():
    """跨欄／頁眉的間隙遠大於門檻，不得併。"""
    gap = _BASELINE_GAP_FACTOR * 13.9 + 1
    frags = [_frag("左欄", 90.0, 160.0), _frag("右欄", 160.0 + gap, 230.0 + gap)]
    assert len(_merge_baseline_fragments(frags)) == 2


def test_merged_text_order_is_preserved():
    frags = [_frag("甲", 90.0, 104.0), _frag("乙", 110.0, 124.0),
             _frag("丙", 130.0, 144.0)]
    merged = _merge_baseline_fragments(frags)
    assert [f["text"] for f in merged] == ["甲乙丙"]


def _book_text(ebook_dir, book):
    path = ebook_dir / ("%s.html" % book)
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def test_lengyanjing_has_no_one_character_paragraph(ebook_dir):
    """《楞嚴經》不得再出現只剩一個字的段落（2026-12 修：PDF 抽取接回視覺行）。"""
    html = _book_text(ebook_dir, "10")
    if html is None:
        return
    blocks = re.findall(
        r'<(?:div|p) class="[^"]*para-block[^"]*" id="p-[0-9a-z]+"[^>]*>(.*?)</(?:div|p)>',
        html, re.S)
    one_char = []
    for b in blocks:
        text = re.sub(r"<[^>]+>", "", b).strip()
        if len(text) == 1:
            one_char.append(text)
    assert not one_char, "只剩一個字的段落：%r" % (one_char[:5],)


def test_lengyanjing_sutra_quote_is_one_paragraph(ebook_dir):
    """第 14 期重引的經文必須是完整一段：「郁孛之象，则纡昏尘；澄霁敛氛，又观清净。」

    「郁孛」的正典用字（2026-12 修：原 PDF 轉檔把「孛」點陣化，文字層少字，
    電子書成了「郁之象」；修法見 tool/books2ebook/fix_lengyan_dropped_glyphs.py）。
    """
    html = _book_text(ebook_dir, "10")
    if html is None:
        return
    assert "郁孛之象，则纡昏尘；澄霁敛氛，又观清净。" in html
    assert ">郁</div>" not in html
    # 舊的缺字版不得再出現
    assert "郁之象" not in html


def test_audio_map_has_no_one_character_lengyanjing_paragraph(audio_map3_dir):
    """音校 SoT 也不得再有單字段落（重建後 pid 會跟著段落切分更新）。"""
    path = audio_map3_dir / "lengyanjing.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    bad = []
    for num, lec in data.get("lectures", {}).items():
        for p in lec.get("paragraphs") or []:
            text = (p.get("text") or "").strip()
            if len(text) == 1:
                bad.append((num, text))
    assert not bad, "單字段落：%r" % (bad[:5],)
