"""PDF 文字擷取：把每頁拆成帶字型資訊的行，並偵測目錄頁與插圖。"""

import re

try:
    import pymupdf
except ImportError:  # PyMuPDF < 1.24 only exposes the legacy module name.
    import fitz as pymupdf

# 目錄頁的虛線引導（例如 「第01节 终极佛法.........................13」）
_DOT_LEADER_RE = re.compile(r"\.{5,}\s*\d{0,4}\s*$")
# 頁碼行：純數字，通常用西文字型
_PAGE_NUM_RE = re.compile(r"^\s*\d{1,4}\s*$")


class Line:
    """PDF 上的一個視覺行。

    ``font`` 是首個 span 的字型（多數解析器只需要它）；``fonts`` 保留整行用
    到的所有字型，供需要分辨「整行同一字型」與「行內換字型」的解析器使用
    （例如《金刚经》解析裡的重引經文 vs 名相注釋詞頭）。
    """

    __slots__ = ("text", "size", "font", "fonts", "page", "x0", "y0",
                 "block_id", "spans")

    def __init__(self, text, size, font, page, x0=0.0, y0=0.0, block_id=0,
                 fonts=None, spans=None):
        self.text = text
        self.size = size
        self.font = font
        self.fonts = tuple(fonts) if fonts else (font,)
        self.page = page
        self.x0 = x0
        self.y0 = y0
        self.block_id = block_id
        # 各 span 的 (text, font, size)；用於行內楷/黑混排拆分（楞嚴）。
        self.spans = tuple(spans) if spans else ((text, font, size),)

    @property
    def is_page_number(self):
        return _PAGE_NUM_RE.match(self.text) and self.font.startswith(
            ("Helvetica", "Arial")
        )

    def __repr__(self):  # pragma: no cover - debug helper
        return "Line(p%d %.1f %s %r)" % (self.page, self.size, self.font, self.text[:30])


# 「同一視覺行被拆成兩段文字物件」的合併門檻：
#   基線誤差（pt）：同一行的字元 origin y 應相同（docx→PDF 偶爾差 0.1–3pt）
#   水平間隙（倍字級）：允許併接的最大空白（實測被併者為 1.2–1.7 倍字級
#     ＝docx 的一個全形空白／定位停頓；跨欄、頁眉、表格的間隙遠大於此）
_BASELINE_TOL = 1.5
_BASELINE_GAP_FACTOR = 1.8


def _merge_baseline_fragments(frags):
    """把同一個 block 內「同基線、水平相鄰」的文字片段接回同一行。

    docx→PDF 轉檔偶爾把一行拆成兩個文字物件，中間留一截空白。解析器以
    「x0 是否縮排」判斷新段落，續行因 x0 較大而被誤判成新段落開頭，於是
    出現只剩一個字的段落（《楞嚴經》第 14 期「郁」即此例）。這裡先把
    同一視覺行接回來，文字與順序完全不變。

    只在同一個 block 內合併：跨 block 的片段多半是不同欄位／頁眉／表格，
    不可併。間隙上限 1.8 倍字級：跨欄與頁眉的間隙遠大於此，不會被誤併。
    """
    merged = []
    for f in frags:
        if merged:
            prev = merged[-1]
            gap = f["x0"] - prev["x1"]
            if (abs(prev["baseline"] - f["baseline"]) <= _BASELINE_TOL
                    and f["x0"] >= prev["x1"] - 1.0
                    and gap <= _BASELINE_GAP_FACTOR * max(prev["size"], f["size"])):
                prev["text"] += f["text"]
                prev["x1"] = max(prev["x1"], f["x1"])
                prev["size"] = max(prev["size"], f["size"])
                prev["fonts"] = tuple(dict.fromkeys(prev["fonts"] + f["fonts"]))
                prev["span_info"] = prev["span_info"] + f["span_info"]
                continue
        merged.append(f)
    return merged


def extract_lines(pdf_path, skip_pages=0):
    """回傳 (lines_by_page, images_by_page)。

    lines_by_page : {page_no: [Line, ...]}（page_no 從 1 起）
    images_by_page: {page_no: [(xref, w, h), ...]} 已去除封面/側欄裝飾
    """
    doc = pymupdf.open(pdf_path)
    lines = {}
    images = {}
    for i, page in enumerate(doc):
        pno = i + 1
        if pno <= skip_pages:
            continue
        page_lines = []
        raw = page.get_text("dict")
        for b_idx, block in enumerate(raw["blocks"]):
            if block.get("type") != 0:
                continue
            # docx→PDF 轉檔偶爾把「同一個視覺行」拆成兩段文字物件，中間
            # 留一截空白（楞嚴經 L14「郁」被拆成單字一塊即是此例）。若不
            # 先接回，解析器會把續行當成「縮排新段落」，產生只剩一個字
            # 的段落（音校 JSON 第 78 段 =「郁」）。故在同一個 block 內，
            # 把「同基線、水平相鄰、間隙小於 1.8 倍字級」的片段接回一行。
            frags = []
            for ln in block["lines"]:
                spans = [s for s in ln["spans"] if s["text"].strip()]
                if not spans:
                    continue
                text = "".join(s["text"] for s in spans).strip()
                size = round(max(s["size"] for s in spans), 1)
                fonts = tuple(dict.fromkeys(
                    s["font"].split("--")[0] for s in spans))
                font = fonts[0]
                x0 = min(s["bbox"][0] for s in spans)
                y0 = ln["bbox"][1]
                span_info = tuple(
                    (s["text"], s["font"].split("--")[0], round(s["size"], 1))
                    for s in spans)
                frags.append({
                    "text": text, "size": size, "font": font, "fonts": fonts,
                    "x0": x0, "x1": max(s["bbox"][2] for s in spans),
                    "y0": y0, "baseline": max(s["origin"][1] for s in spans),
                    "span_info": span_info,
                })
            for f in _merge_baseline_fragments(frags):
                line = Line(f["text"], f["size"], f["font"], pno, f["x0"],
                            f["y0"], b_idx, f["fonts"], f["span_info"])
                if line.is_page_number:
                    continue
                page_lines.append(line)
        if page_lines:
            lines[pno] = page_lines
        imgs = []
        for im in page.get_images(full=True):
            xref, w, h = im[0], im[2], im[3]
            # 過濾小裝飾圖與直式側欄圖（細長），保留真正的插圖
            if w < 200 or h < 200:
                continue
            if max(w, h) / float(min(w, h)) > 3.0:
                continue
            imgs.append((xref, w, h))
        if imgs:
            images[pno] = imgs
    doc.close()
    return lines, images


def find_toc_pages(lines_by_page, min_dots=8):
    """偵測書前目錄頁。

    目錄頁 = 含多條虛線引導行的頁面；只取「連續區段」——從第一個
    出現虛線行的頁面開始，往後延伸到不再出現為止。書中間的隔頁
    （部分章節的小目錄）因為前面已有內文，不會被誤判。
    """
    pages_in_order = sorted(lines_by_page)
    toc_pages = set()
    run_started = False
    for pno in pages_in_order:
        ls = lines_by_page[pno]
        dots = sum(1 for l in ls if _DOT_LEADER_RE.search(l.text))
        has_title = any(re.match(r"^目\s*录?$", l.text) for l in ls)
        is_toc = dots >= min_dots or (has_title and dots >= 1)
        if is_toc:
            run_started = True
            toc_pages.add(pno)
        elif run_started:
            # 目錄區段結束後就不再標記（之後的虛線行視為裝飾）
            break
    return toc_pages


def extract_image(pdf_path, xref, out_path_base):
    """把指定 xref 的圖片匯出；回傳實際寫入路徑或 None。"""
    doc = pymupdf.open(pdf_path)
    try:
        info = doc.extract_image(xref)
        path = "%s.%s" % (out_path_base, info["ext"])
        with open(path, "wb") as f:
            f.write(info["image"])
        return path
    except Exception:
        return None
    finally:
        doc.close()
