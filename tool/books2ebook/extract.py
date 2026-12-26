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

# ---------------------------------------------------------------------------
# 來源 PDF 的「印刷錯字」建置期修正表（2026-12-22 深度錯字複查）。
#
# 背景：九本著作的成書 PDF 是排版的單一真相，但原書印刷即有錯字。成書 PDF 的
# 文字層採「整頁 BT 區塊 + Td 相對定位 + TJ kerning 陣列」結構，無法像問答錄
# 月度 PDF（fix_pdf_lines.py 整行重建）那樣安全地原位改字——逐字插入會讓正字
# 自成一行、打亂段落順序（2026-12-21/22 兩次實測皆然）。因此本表的修正做在
# 「抽取層」：行文字抽出具後、進解析器前套用，電子書（簡/繁、搜尋、每日精選）
# 一律使用修正後的文字；PDF 原檔維持原樣（不動版面、不影響 check_dropped_glyphs
# 掃描）。表內只收「詞義唯一、上下文可錨定」的高信心錯字；「對像我這樣的人」
# （對＋像我這樣的人）、「不／少做為妙」（做＋為妙）等同形異義結構一律不收。
# ---------------------------------------------------------------------------
_TYPO_LINE_FIXES = [
    ("自已", "自己", r"不能自[已已]"),   # 右腿自已掉下去→自己；不能自已（成語）不動
    ("徜若", "倘若", None),             # 徜若衣食往行都想着
    ("青跬趴", "青蛙趴", None),          # 晚上临睡前练青跬趴（同句有正字「青蛙趴」）
    ("根椐", "根据", None),             # 知道应该根椐个人的情况
    ("修练", "修炼", None),             # 修练贵在每天坚持
    ("烦燥", "烦躁", None),             # 明显感到发慌和烦燥
    ("对像", "对象", r"对像(?=我这样的人)"),  # 报复对像→对象；對＋像我這樣的人不動
    ("威仪寂净", "威仪寂静", None),      # 金剛經三十二分第廿九分名（通行作「寂静」）
    ("习氯", "习气", None),             # 楞伽「恶见分别习氯所熏」→习气（形近訛字）
    ("靳陀含", "斯陀含", None),          # 楞伽「是名靳陀含」→斯陀含（同句前文有正字）
    ("僧灿", "僧璨", None),             # 壇經祖名 三祖僧璨（語料他處作僧璨）
    ("汇报了望您", "汇报了，望您", None),  # 「了」為句末助詞，非「瞭望」（2026-12-22 裁定）
    ("波罗密", "波罗蜜", None),         # CBETA／通行佛典作 波羅蜜（同書 密/蜜 混用 59:237）
    ("至於", "至于", None),             # 來源 PDF 混排繁體「於」；簡體頁應作「至於→至于」
    # ── 2026-12-23 第二輪深度錯字複查（高信心）──
    ("释迦摩尼", "释迦牟尼", None),      # 佛名誤字（ebook/09、10）
    ("舍利佛", "舍利弗", None),          # 十大弟子 舍利弗（ebook/07）
    ("涅盘", "涅槃", None),              # 佛典通行「涅槃」（ebook/02、07）
    ("愣严", "楞严", None),              # 《楞嚴經》誤作「愣嚴」（ebook/02）
    ("楞迦", "楞伽", None),              # 《楞伽經》誤作「楞迦」（ebook/10）
    ("阿毗达摩", "阿毗达磨", None),      # 《阿毗達磨俱舍論》（ebook/10）
    # 《六祖壇經》般若品：「摩訶般若波羅蜜」被誤植為「摩訶般若般若密／蜜」；
    # 先修特例，再收尾單獨的「般若密」（講解「所以叫般若蜜」→波羅蜜）。
    ("般若般若密", "般若波罗蜜", None),
    ("般若般若蜜", "般若波罗蜜", None),
    ("般若密", "波罗蜜", None),
    ("般若蜜", "波罗蜜", None),
    ("衣食往行", "衣食住行", None),      # 成語 衣食住行（ebook/02）
    ("双手全十", "双手合十", None),      # 合十（ebook/02）
    ("七十分种", "七十分钟", None),      # 分鐘（ebook/02）
    ("空法海师", "空海法师", None),      # 同段前文作「空海法师」（ebook/02）
    ("忘师父开示", "望师父开示", None),  # 望（ebook/02；「不忘师父说的」不動）
    ("象蚁咬", "像蚁咬", None),          # 比喻 像（ebook/02）
    ("象打麻药", "像打麻药", None),      # 比喻 像（ebook/02）
    ("都是不佛法的本身", "都不是佛法的本身", None),  # 語序（ebook/02）
    ("拿刀子桶我", "拿刀子捅我", None),  # 捅（ebook/03）
    ("一个小时候开始", "一个小时之后开始", None),  # 過一個小時候開始→過一個小時之後開始（ebook/01）
    ("时间和经历", "时间和精力", None),  # 花了不少時間和精力（ebook/01）
    ("蹦裂", "迸裂", None),              # 上半身迸裂、粉碎（ebook/02）
    ("汗毛激竖", "汗毛直竖", None),      # 汗毛直豎（ebook/02）
    ("拿来实用", "拿来食用", None),      # 拿來食用（ebook/02）
    ("留不留都无所畏", "留不留都无所谓", None),  # 無所謂（ebook/03；佛教「無所畏」不動）
    # ── 2026-12-24 使用者裁定（簡體形）──
    ("归依", "皈依", None),
    ("真得真得", "真的真的", None),      # ebook/02 提問結巴（真得真得）
    ("反回来说", "反过来说", None),      # ebook/02 反回來說→反過來說
    ("持肉和色戒", "戒肉戒色", None),    # ebook/02 持肉和色戒→戒肉戒色
    ("南瞻部洲", "南赡部洲", None),      # 簡體頁作南赡部洲（繁體頁由 i18n 轉南瞻）
    ("以何以何", "以何", None),          # ebook/10 口語誤重
    ("时候时候", "时候", None),          # ebook/10 口語誤重
    ("这位师这位师父", "这位师父", None),  # ebook/09
    ("息众疑息众疑", "息众疑", None),    # ebook/10
    ("捏一肢捏一肢", "捏一肢", None),    # ebook/10
    ("与众生与众生", "与众生", None),    # ebook/10
    ("是识心是识心", "是识心", None),    # ebook/10
    # ── 2026-12-25 使用者裁定（簡體形）──
    ("挓晖", "拕晖", None),              # 楞伽「如虹拕暉」（CBETA T0672 作「拕暉」）
    ("毩多", "毱多", None),              # 六祖壇經 四祖優波毱多尊者
]


def apply_typo_line_fixes(text):
    """套用 ``_TYPO_LINE_FIXES``（含排除語境），回傳修正後的行文字。"""
    for old, new, exc in _TYPO_LINE_FIXES:
        if old not in text:
            continue
        if exc is None:
            text = text.replace(old, new)
            continue
        out = []
        last = 0
        for m in re.finditer(old, text):
            ctx = text[max(0, m.start() - 8):m.end() + 8]
            if re.search(exc, ctx):
                continue
            out.append(text[last:m.start()])
            out.append(new)
            last = m.end()
        out.append(text[last:])
        text = "".join(out)
    return text



class Line:
    """PDF 上的一個視覺行。

    ``font`` 是首個 span 的字型（多數解析器只需要它）；``fonts`` 保留整行用
    到的所有字型，供需要分辨「整行同一字型」與「行內換字型」的解析器使用
    （例如《金刚经》解析裡的重引經文 vs 名相注釋詞頭）。
    """

    __slots__ = ("text", "size", "font", "fonts", "page", "x0", "y0", "x1",
                 "block_id", "spans")

    def __init__(self, text, size, font, page, x0=0.0, y0=0.0, block_id=0,
                 fonts=None, spans=None, x1=0.0):
        self.text = text
        self.size = size
        self.font = font
        self.fonts = tuple(fonts) if fonts else (font,)
        self.page = page
        self.x0 = x0
        self.y0 = y0
        self.x1 = x1 if x1 else x0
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
        marked_frags = []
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
                frag = {
                    "text": text, "size": size, "font": font, "fonts": fonts,
                    "x0": x0, "x1": max(s["bbox"][2] for s in spans),
                    "y0": y0, "baseline": max(s["origin"][1] for s in spans),
                    "span_info": span_info,
                }
                # 來源 PDF 以 TextWriter 整行重寫的行：字型名帶「--TFIX」。
                # PyMuPDF 會把重寫行排到頁面內容流末端（抽取順序無關），
                # 故先收集，待正常行處理完再依幾何位置插回正確次序。
                if any("--TFIX" in s["font"] for s in ln["spans"]):
                    marked_frags.append(frag)
                else:
                    frags.append(frag)
            for f in _merge_baseline_fragments(frags):
                f["text"] = apply_typo_line_fixes(f["text"])
                f["span_info"] = tuple(
                    (apply_typo_line_fixes(s[0]), s[1], s[2])
                    for s in f["span_info"])
                line = Line(f["text"], f["size"], f["font"], pno, f["x0"],
                            f["y0"], b_idx, f["fonts"], f["span_info"],
                            x1=f["x1"])
                if line.is_page_number:
                    continue
                page_lines.append(line)
        if marked_frags:
            marked_frags.sort(key=lambda f: (f["y0"], f["x0"]))
            for f in _merge_baseline_fragments(marked_frags):
                f["text"] = apply_typo_line_fixes(f["text"])
                f["span_info"] = tuple(
                    (apply_typo_line_fixes(s[0]), s[1], s[2])
                    for s in f["span_info"])
                line = Line(f["text"], f["size"], f["font"], pno, f["x0"],
                            f["y0"], -1, f["fonts"], f["span_info"],
                            x1=f["x1"])
                if line.is_page_number:
                    continue
                # 重寫行被 PyMuPDF 排到內容流末端，不能只依 raw dict 次序
                # 追加；依幾何位置插回同一文字欄（水平重疊）的相鄰行之間。
                # 頁面可能有側欄（如金剛經右側直排書名），故先限定同欄。
                tol = max(8.0, line.size * 2.0)
                same_col = [
                    (idx, pl) for idx, pl in enumerate(page_lines)
                    if (min(pl.x1, line.x1) - max(pl.x0, line.x0) > -1.0
                        or abs(pl.x0 - line.x0) <= tol)
                ]
                above = [(pl.y0, pl.x0, idx) for idx, pl in same_col
                         if pl.y0 < line.y0 - 1.5
                         or (abs(pl.y0 - line.y0) <= 1.5
                             and pl.x0 < line.x0)]
                below = [(pl.y0, pl.x0, idx) for idx, pl in same_col
                         if pl.y0 > line.y0 + 1.5
                         or (abs(pl.y0 - line.y0) <= 1.5
                             and pl.x0 > line.x0)]
                if above:
                    # 取上方最近的行，插在它後面（包含其後已插入的重寫行）
                    _, _, idx = max(above, key=lambda t: (round(t[0], 1), t[1]))
                    ins = idx + 1
                elif below:
                    _, _, idx = min(below, key=lambda t: (round(t[0], 1), t[1]))
                    ins = idx
                else:
                    ins = len(page_lines)
                page_lines.insert(ins, line)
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
