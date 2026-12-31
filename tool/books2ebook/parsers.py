"""各書籍的內容解析器：把 PDF 行轉成統一的區塊（block）串流。

區塊格式（dict）：
  {"kind": "h2"|"h3"|"h4", "text": ...}   標題（進入 TOC）
  {"kind": "para", "text": ...}           一般段落
  {"kind": "strong", "text": ...}         粗體段落
  {"kind": "quote", "text": ...}          引文（經文/詩句）
  {"kind": "label", "text": ...}          小標籤（譯文／注解），不進 TOC
  {"kind": "qa", "qa": {...}}             問答（僅《坐禅之问答录》）
  {"kind": "img", "xref":..., "page":...} 插圖（build 時解析成實際路徑）
"""

import re
import unicodedata

_DOT_LEADER_RE = re.compile(r"\.{4,}\s*\d{0,4}\s*$")
_TIME_RE = re.compile(r"[（(](\d{4}-\d{1,2}-\d{1,2})[，,\s]+([\d:]{3,8})[)）]\s*$")
# 提問者暱稱：短、不含標點
_SPEAKER_RE = re.compile(r"^([^：，。？！；、\s()（）]{1,24})：")
_ANSWERER = "Taiguanglin"
# 師父貼文的開頭。原書排版並不一致：除了「Taiguanglin：」，還有多出空格的
# 「Taiguanglin ：」、誤植分號的「Taiguanglin；」，以及回覆特定網友的
# 「Taiguanglin@ 某某：」（此時 @某某 屬於內文，只吃掉署名）。
_ANSWER_LEAD_RE = re.compile(r"^%s\s*(?:[：:；;]\s*|(?=@))" % _ANSWERER)


def _clean(text):
    """去掉虛線引導與多餘空白；目錄點行直接丟棄（回傳 None）。"""
    if _DOT_LEADER_RE.search(text):
        return None
    text = text.replace("\t", " ")
    text = re.sub(r" {2,}", " ", text)
    # 康熙部首（U+2F00–U+2FDF）是 PDF 楷體抽取出的異體碼位（如 ⼆→二、⾳→音），
    # 逐一 NFKC 正規化回通用漢字；其餘字元不動。
    out = []
    for ch in text:
        cp = ord(ch)
        out.append(unicodedata.normalize("NFKC", ch) if 0x2F00 <= cp <= 0x2FDF else ch)
    return "".join(out).strip()


def _join(a, b):
    """合併被 PDF 換行切斷的兩段文字。"""
    if not a:
        return b
    if re.search(r"[A-Za-z0-9,;:)」]$", a) and re.match(r"^[A-Za-z0-9(「]", b):
        return a + " " + b
    return a + b


# 下一行看起來像「新的一條標題」而非上一條的換行續寫。
_NEW_HEADING_RE = re.compile(
    r"^(?:"
    r"第\s*\d+\s*[章节篇講讲]|"
    r"第[一二三四五六七八九十百零〇]+\s*[章节篇講讲]|"
    r"[（(]?\d+[）.、．]|"
    r"[（(]\d+[）)]|"
    r"[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]|"
    r"原文精读"
    r")"
)
# 「总 论」「序 言」這類標題字距拉開的兩個（以上）單字
_LETTERSPACED_RE = re.compile(
    r"(?:(?<=\s)|^)[\u4e00-\u9fff](?: [\u4e00-\u9fff])+(?=\s|$)"
)


def _is_new_heading_start(text):
    return bool(_NEW_HEADING_RE.match(text.strip()))


def _should_merge_heading(prev_text, next_text):
    """緊接的同級標題要不要併成同一條。

    一般：次行不像新條目（例如「尘不」+「可出」）就合併。
    若次行開頭是「（N）」這種子項編號，視為下一條標題，不合併，
    以免把「1. 传承」與其第一個子項「（1）佛经」黏成同一條。
    """
    nxt = next_text.strip()
    if _is_new_heading_start(nxt):
        return False
    return True


def _normalize_heading_text(text):
    """還原 PDF 標題常見的字距與中英黏連。"""
    text = _LETTERSPACED_RE.sub(lambda m: m.group(0).replace(" ", ""), text)
    # 「第01 节」字距來自原書標題排版，顯示為「第01节」
    text = re.sub(r"(第\d+)\s+([章节篇講讲])", r"\1\2", text)
    text = re.sub(r"([\u4e00-\u9fff])([A-Za-z])", r"\1 \2", text)
    text = re.sub(r"([A-Za-z])([\u4e00-\u9fff])", r"\1 \2", text)
    return text


class ParseContext:
    """單本書解析時的共同狀態。"""

    def __init__(self, lines_by_page, toc_pages, images_by_page):
        self.lines_by_page = lines_by_page
        self.toc_pages = toc_pages
        self.images_by_page = images_by_page
        self.blocks = []
        self.seen_xrefs = set()
        self._last_was_heading = False

    def heading(self, level, text, space_join=False):
        text = _clean(text)
        if not text or re.fullmatch(r"\d{1,4}", text):
            return
        text = _normalize_heading_text(text)
        prev = self.blocks[-1] if self.blocks else None
        # 同級標題緊接出現、且次行不像新條目 → PDF 把同一標題切成兩行
        if (self._last_was_heading and prev is not None and prev["kind"] == level
                and _should_merge_heading(prev["text"], text)):
            if space_join:
                prev["text"] = _normalize_heading_text(prev["text"] + " " + text)
            else:
                prev["text"] = _normalize_heading_text(_join(prev["text"], text))
            return
        self.blocks.append({"kind": level, "text": text})
        self._last_was_heading = True

    def append(self, kind, text=None, **extra):
        blk = {"kind": kind}
        if text is not None:
            blk["text"] = text
        blk.update(extra)
        self.blocks.append(blk)
        self._last_was_heading = False

    def append_quote_line(self, text):
        """引文行：連續引文合併為同一區塊（以換行分隔），例如一首詩。"""
        prev = self.blocks[-1] if self.blocks else None
        if prev is not None and prev["kind"] == "quote":
            prev["text"] = prev["text"] + "\n" + text
            return
        self.append("quote", text)

    def append_strong_line(self, text):
        """粗體行：連續粗體合併為同一區塊（避免 PDF 換行切斷經文）。"""
        prev = self.blocks[-1] if self.blocks else None
        if prev is not None and prev["kind"] == "strong":
            prev["text"] = _join(prev["text"], text)
            return
        self.append("strong", text)

    def add_images_for_page(self, pno):
        for xref, w, h in self.images_by_page.get(pno, []):
            if xref in self.seen_xrefs:
                continue
            self.seen_xrefs.add(xref)
            self.append("img", xref=xref, page=pno, w=w, h=h)
            self._last_was_heading = False


# ---------------------------------------------------------------------- #
# 共用工具
# ---------------------------------------------------------------------- #

def _iter_pages(ctx, start_after_toc=True):
    for pno in sorted(ctx.lines_by_page):
        if start_after_toc and pno in ctx.toc_pages:
            continue
        yield pno, ctx.lines_by_page[pno]


def _is_indent_start(line, body_left, tol=6.0):
    """以縮排判斷是否為新段落開頭。"""
    return line.x0 > body_left + tol


def _split_qa_time(text):
    m = _TIME_RE.search(text)
    if not m:
        return text, None
    return text[: m.start()].strip(), "%s %s" % (m.group(1), m.group(2))


# ---------------------------------------------------------------------- #
# 01《坐禅》
# ---------------------------------------------------------------------- #

def parse_zuochan(ctx):
    body_left = None
    para = ""

    def flush():
        nonlocal para
        if para.strip():
            ctx.append("para", para.strip())
        para = ""

    for pno, ls in _iter_pages(ctx):
        for line in ls:
            t = _clean(line.text)
            if not t:
                continue
            f, s = line.font, line.size
            if f == "FZYANS_ZHONGJW" and s >= 15.5 and len(t) <= 2:
                continue  # 直式側欄（章名）
            if f == "FZYANS_DAJW" and s >= 15:
                flush()
                ctx.heading("h2", t)
            elif f == "FZYANS_ZHONGJW" and 13.5 <= s <= 14.5:
                flush()
                ctx.heading("h3", t)
            elif f == "FZYANS_XIANJW" and s <= 12.5:
                flush()
                ctx.heading("h4", t)
            elif f == "FZYANS_ZHONGJW" and 11.6 <= s <= 13.4:
                flush()
                if _H4_PAT.match(t):
                    ctx.heading("h4", t)
                else:
                    ctx.append_quote_line(t)
            elif f == "FZBYSK":
                if body_left is None:
                    body_left = line.x0
                else:
                    body_left = min(body_left, line.x0)
                if para.strip() and _is_indent_start(line, body_left):
                    flush()
                para = _join(para, t)
            ctx.add_images_for_page(pno)
    flush()
    return True


# ---------------------------------------------------------------------- #
# 02《坐禅之问答录》
# ---------------------------------------------------------------------- #

def parse_wendalu(ctx):
    para = ""
    qa = None
    qa_text = ""
    cont_left = None
    q_left = None

    def flush_para():
        nonlocal para
        if para.strip():
            ctx.append("para", para.strip())
        para = ""

    def flush_qa():
        nonlocal qa, qa_text
        if qa is not None and (qa.get("qtext") or qa_text.strip()):
            atext, atime = _split_qa_time(qa_text.strip())
            qa["atext"] = atext
            if atime:
                qa["atime"] = atime
            ctx.append("qa", qa=qa)
        qa, qa_text = None, ""

    for pno, ls in _iter_pages(ctx):
        for line in ls:
            t = _clean(line.text)
            if not t:
                continue
            f, s = line.font, line.size
            if f == "FZYANS_DAJW" and s >= 15:
                flush_para()
                flush_qa()
                ctx.heading("h2", t, space_join=True)
            elif f == "FZBYSK" and s <= 9.5:
                flush_para()
                m = _SPEAKER_RE.match(t)
                q_cont = line.x0 if (q_left is None or line.x0 < q_left) else q_left
                indented = line.x0 > q_cont + 4.0
                new_q_left = min(q_left, line.x0) if q_left is not None else line.x0
                if qa is None or (indented and m):
                    body = t[m.end():].strip() if m else t
                    if m:
                        # 原書「名字：：內容」雙冒號誤植（02《坐禅之问答录》頁 289
                        # 「圆圆柔柔摘月光：：四天王天…」）：_SPEAKER_RE 只吃掉第一個
                        # 冒號，內文開頭殘留的第二個冒號會被當成題目文字 → 一律去除。
                        body = re.sub(r"^[：:]+", "", body).strip()
                    body, qtime = _split_qa_time(body)
                    flush_qa()
                    qa = {
                        "questioner": m.group(1).strip() if m else "",
                        "qtext": body,
                    }
                    if qtime:
                        qa["qtime"] = qtime
                else:
                    body, _t2 = _split_qa_time(t)
                    qa["qtext"] = _join(qa.get("qtext", ""), body)
                q_left = new_q_left
                qa_text = ""
            elif f == "FZHTJW":
                lead = _ANSWER_LEAD_RE.match(t)
                if lead:
                    body = re.sub(r"^@\s+", "@", t[lead.end():].strip())
                    # 每則署名貼文在原書中各自獨立（各有發文時間），連續多則
                    # 時要各自成塊，不能併進上一則的回答。
                    if qa_text:
                        flush_qa()
                    else:
                        flush_para()
                    if qa is None:
                        qa = {"questioner": "", "qtext": ""}
                    qa_text = body
                    cont_left = line.x0 if cont_left is None else min(cont_left, line.x0)
                elif qa is not None:
                    if cont_left is not None and line.x0 > cont_left + 4.0 \
                            and qa_text.strip():
                        # 上一段已經以發文時間收尾 → 這裡是師父的下一則貼文
                        # （原書未再署名），同樣要獨立成塊。
                        if _TIME_RE.search(qa_text.rstrip()):
                            flush_qa()
                            qa = {"questioner": "", "qtext": ""}
                        else:
                            qa_text += "\n"
                    qa_text = _join(qa_text, t)
                else:
                    if cont_left is not None and line.x0 > cont_left + 4.0 \
                            and para.strip():
                        flush_para()
                    if cont_left is None:
                        cont_left = line.x0
                    else:
                        cont_left = min(cont_left, line.x0)
                    para = _join(para, t)
            elif f == "FZYANS_ZHONGJW" and s >= 13.5:
                flush_para()
                flush_qa()
                ctx.heading("h2", t)
            else:
                continue
        ctx.add_images_for_page(pno)
    flush_para()
    flush_qa()
    return True


# ---------------------------------------------------------------------- #
# 03《坐禅2·次世代版终极佛法》
# ---------------------------------------------------------------------- #

_H4_PAT = re.compile(r"^（?\d+[）.、．]")
# 「（1）佛经」「(2) 僧团」這種括號編號子項，比「1. 传承」深一層。
_H5_PAT = re.compile(r"^[（(]\d+[）)]")
# 「Ⅰ）恩惠」「Ⅱ）权威」這種羅馬數字子項，又比括號編號子項（（1）…）深一層。
_H6_PAT = re.compile(r"^[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+[）)]")
_SHORT_HEAD_MAX = 22


def _zuochan2_h4(t):
    if _H4_PAT.match(t):
        return True
    if len(t) <= _SHORT_HEAD_MAX and not re.search(r"[，。；：,；]$", t):
        return True
    return False


def _zuochan2_h5(t):
    """括號編號子項（（1）…／(2)…）→ h5。"""
    return bool(_H5_PAT.match(t))


def _zuochan2_h6(t):
    """羅馬數字子項（Ⅰ）…／Ⅱ）…）→ h6。"""
    return bool(_H6_PAT.match(t))


def parse_zuochan2(ctx):
    body_left = None
    para = ""

    def flush():
        nonlocal para
        if para.strip():
            ctx.append("para", para.strip())
        para = ""

    for pno, ls in _iter_pages(ctx):
        for line in ls:
            t = _clean(line.text)
            if not t:
                continue
            f, s = line.font, line.size
            if f == "FZYANS_ZHONGJW" and s <= 11.5:
                continue
            if f == "FZYANS_DAJW" and s >= 17:
                flush()
                ctx.heading("h2", t)
            elif f == "FZYANS_DAJW" and s >= 15:
                if re.match(r"^第\d+\s*节", t):
                    flush()
                    ctx.heading("h3", t)
                elif (s < 17 and re.fullmatch(r"[\u4e00-\u9fff]{2,6}", t)
                      and line.y0 < 120):
                    # 章名但漏排成 16pt（原書印刷樣式不一：其他章的隔頁章名
                    # 是 18pt 且置於頁首，僅「意识」一章的隔頁章名誤用 16pt）
                    # ——補回 h2，否則「第01节 妄想」等節會錯掛在上一章
                    # 「真相」之下。限定：純漢字 2–6 字＋位於頁首（y<120），
                    # 排除目錄尾頁的「总论 335」章名＋頁碼合併行。
                    flush()
                    ctx.heading("h2", t)
            elif f == "FZYANS_ZHONGJW" and 13.5 <= s <= 14.5:
                flush()
                ctx.heading("h4", t)
            elif f == "FZYANS_ZHONGJW" and 12.5 <= s <= 13.4:
                flush()
                if _zuochan2_h6(t):
                    ctx.heading("h6", t)
                elif _zuochan2_h5(t):
                    ctx.heading("h5", t)
                elif _zuochan2_h4(t):
                    ctx.heading("h4", t)
                else:
                    ctx.append_quote_line(t)
            elif f == "FZBYSK":
                if body_left is None:
                    body_left = line.x0
                else:
                    body_left = min(body_left, line.x0)
                if para.strip() and _is_indent_start(line, body_left):
                    flush()
                para = _join(para, t)
        ctx.add_images_for_page(pno)
    flush()
    return True


# ---------------------------------------------------------------------- #
# 04 金刚经·心经讲记
# ---------------------------------------------------------------------- #

# 本書的字型分工：FZSHJW＝整段原經文、FZHTJW＝黑體強調、FZBYSK＝正文宋體。
_JG_SUTRA_FONT = "FZSHJW"
_JG_EMPH_FONT = "FZHTJW"
_JG_BODY_FONT = "FZBYSK"
_JG_LABEL_RE = re.compile(r"^(译文|注解|解析|本章大义)[：:]?$")
_JG_NUM_RE = re.compile(r"^\s*\d{1,2}[.．]\s*")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
_JG_NGRAM = 4
# 判定「這段粗體文字確實是經文」時的 n-gram 重疊門檻。
# 門檻若取 0.6，會把「引用一段經文 ＋ 老師自己的話」的白話也算成經文
# （例：圓覺經「即离，不作方便。离幻即觉，亦无渐次。”佛已然答复，菩萨修行」
# ——後半是老師的話）。真正的經文條目重疊比都在 0.75 以上，門檻取 0.7
# 可排除該類誤判。
_SUTRA_MIN_RATIO = 0.7


def _cjk_only(text):
    return "".join(_CJK_RE.findall(text))


class _SutraCorpus:
    """全書原經文語料，用來判斷「解析」裡重引的句子是否真為經文。

    解析中的黑體段落有兩種：重引原經文（整段皆黑體），以及名相注釋的詞頭
    （詞頭後緊接宋體說明，如「阿修罗：我们可以理解为……」）。字型分工可先
    濾掉後者；剩下的仍混有少量白話講解（如「对于五眼有不同的解释。」、咒語
    的白話翻譯），故再與原經文比對。書中重引時偶有省字（原文「以音声求我」
    重引作「音声求我」）或異體字（著／着），因此用字元 n-gram 的重疊比例
    而非完全比對。
    """

    def __init__(self, texts, min_ratio=_SUTRA_MIN_RATIO):
        joined = _cjk_only("".join(texts))
        self._text = joined
        self._min_ratio = min_ratio
        n = _JG_NGRAM
        self._grams = {joined[i:i + n] for i in range(len(joined) - n + 1)}

    def matches(self, text):
        probe = _cjk_only(_JG_NUM_RE.sub("", text))
        if not probe:
            return False
        n = _JG_NGRAM
        if len(probe) < n:
            return probe in self._text
        grams = [probe[i:i + n] for i in range(len(probe) - n + 1)]
        hit = sum(1 for g in grams if g in self._grams)
        return hit / len(grams) >= self._min_ratio


def parse_jingang(ctx):
    corpus = _SutraCorpus([
        line.text for _pno, ls in _iter_pages(ctx) for line in ls
        if line.font == _JG_SUTRA_FONT
    ])

    body_left = None
    para = ""
    para_emph = False      # 段落首行為黑體
    para_has_body = False  # 段落中出現宋體 → 是名相注釋而非重引經文
    quote = ""
    quote_left = None

    def flush():
        nonlocal para, para_emph, para_has_body, quote, quote_left
        text = para.strip()
        if text:
            if para_emph and not para_has_body and _JG_LABEL_RE.match(text):
                ctx.append("label", text.rstrip("：:"))
            elif para_emph and not para_has_body and corpus.matches(text):
                # 「解析」中重引的原經文（整段黑體且命中經文語料）——與
                # FZSHJW 排的原文同樣是經文，輸出為 quote（經文區塊）：
                # 經文樣式、搜尋錨點與每日精選的經文防線都以它為對象
                # （本書不提供經文置頂，見 config.BookConfig 的 sutra_pin）。
                ctx.append("quote", text)
            else:
                ctx.append("para", text)
        if quote.strip():
            ctx.append("quote", quote.strip())
        para, quote = "", ""
        para_emph, para_has_body = False, False
        quote_left = None

    def add_text_line(line, text, emph):
        """把正文/黑體行併入段落緩衝；是否為經文留到 flush 時整段判定。"""
        nonlocal body_left, para, para_emph, para_has_body
        if quote.strip():
            flush()
        if emph and _JG_NUM_RE.match(text):
            flush()
        body_left = line.x0 if body_left is None else min(body_left, line.x0)
        if para.strip() and _is_indent_start(line, body_left):
            flush()
        if not para:
            para_emph = emph
            para_has_body = False
        if not emph or _JG_BODY_FONT in line.fonts:
            para_has_body = True
        para = _join(para, text)

    for pno, ls in _iter_pages(ctx):
        for line in ls:
            t = _clean(line.text)
            if not t:
                continue
            f, s = line.font, line.size
            if f in ("FZHJJW", "FZLTKHK"):
                continue
            if f == "FZYANS_DAJW" and s >= 15:
                flush()
                ctx.heading("h2", t)
            elif f == "FZLTHBJW":
                flush()
                ctx.append("label", t.rstrip("：:"))
            elif f == _JG_SUTRA_FONT:
                if para.strip():
                    flush()
                # 經文依原書縮排分段
                if quote_left is None:
                    quote_left = line.x0
                else:
                    quote_left = min(quote_left, line.x0)
                if quote.strip() and _is_indent_start(line, quote_left):
                    flush()
                quote = _join(quote, t)
            elif f == _JG_EMPH_FONT:
                add_text_line(line, t, emph=True)
            elif f == _JG_BODY_FONT:
                add_text_line(line, t, emph=False)
        ctx.add_images_for_page(pno)
    flush()
    return True


# ---------------------------------------------------------------------- #
# ---------------------------------------------------------------------- #
# 講經系列（06 四十二章 / 07 楞伽 / 08 六祖壇經 / 09 楞嚴 / 感恩）
# ---------------------------------------------------------------------- #
# 這些書皆以「講次（期）」為章節，每講對應一把音檔。講次標題的字型
# 統一比正文大（≥15.5），且匹配 "<經名>（N）"；正文約 13.9–14.1。
# 標題可能字距拉開（「楞 伽 经（42）」）或拆成兩行（壇經的「坛」＋
# 「经（1）」），故先累積 ≥15.5 的連續大字行、去空白後再合併比對。
# 講次編號可能是阿拉伯數字或中文數字（楞嚴 12–21 用「十二」…）。
#
# 原經文用楷體（KaiTi / HYKaiTiKW）排，對應既有書籍的 quote 區塊
# （`.sutra-text`）；正文段落依首行縮排切分；頁碼（小字）與「时间/
# 完整音频」metadata 行直接略過。

_CN_NUM = {"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9,
           "十":10,"十一":11,"十二":12,"十三":13,"十四":14,"十五":15,
           "十六":16,"十七":17,"十八":18,"十九":19,"二十":20,"二十一":21,
           "二十二":22,"二十三":23,"二十四":24,"二十五":25,"二十六":26,
           "二十七":27,"二十八":28,"二十九":29,"三十":30,"三十一":31,
           "三十二":32,"三十三":33,"三十四":34,"三十五":35,"三十六":36,
           "三十七":37,"三十八":38,"三十九":39,"四十":40,"四十一":41,
           "四十二":42}

_JIANGJING_LECTURE_RE = re.compile(
    r"^(?:四十二章经|楞伽经|坛经|楞严经)\s*[（(]\s*(\d+|[一二三四五六七八九十百]+)\s*[)）]"
)
# 四十二章經 的章級標題：「第X章<名>」（標題字型較大 ≥15.5；14.1 的
# 「第X章…」重複行實為正文句首，應視為段落）。
_SISHIER_CHAPTER_RE = re.compile(r"^第[一二三四五六七八九十百零〇\d]+章")
_SISHIER_CH_TITLE_MAX = 20
# 品名標題（原經文的品節，楷體且字型較大，如「断食肉品第八」→ h3 導覽）
_PINRE = re.compile(r"^[^，。；：]{2,20}[品第][一二三四五六七八九十百零〇\d之]+$")
# 略過的 metadata 行。「音」在部分 PDF 被抽成康熙部首 ⾳(U+2FB3)，故完整音頻用
# 「完整」＋任意一字元（音/⾳）＋「频请关注」寬鬆比對。
_META_RE = re.compile(r"^(时间[：:]|完整.频请关注)")
# Word 修訂註記被印進 PDF（《六祖坛经》p378–379「字体: …设置格式[老]:」，7.9pt）；
# 講經各書正文與頁碼都 ≥ 9pt。
_REVISION_BALLOON_MAX_SIZE = 9

# 各書楷體（原經文）字型集合
# 「STKaitiSC-Regular」＝《楞嚴經》docx→PDF 轉檔時被圖片化的字補回後所用的
# macOS 華文楷體（fix_lengyan_dropped_glyphs.py 內嵌），與 Windows「STKaiti」
# 同源，故同歸經文。
_SUTRA_FONTS_STD = {"KaiTi", "HYKaiTiKW", "PingFangSC-Semibold", "STKaiti",
                    "STKaitiSC-Regular"}
# 正文（解說）字型集合
# 「HeitiSC-Medium」＝同上，講解處補字用的 macOS 黑體（資源名沿用
# MicrosoftYaHei，內嵌字型的實名則為 Heiti SC Medium）。
_BODY_FONTS_STD = {"MicrosoftYaHei", "HYQiHei-EES", "HYQiHeiKW-EES",
                   "HYQiHeiKW-HES", "PingFangSC-Regular", "DengXian-Regular",
                   "HeitiSC-Medium"}
# 中性字型（數字/西文/標點，不算楷也不算黑）：只認 Times*/Helvetica/Arial 等，
# 用於行內拆分的「空」字型，不觸發楷↔黑切分。
_NEUTRAL_FONTS = {"TimesNewRomanPSMT", "TimesNewRomanPS-BoldMT",
                  "Helvetica", "Arial", "Courier", "Times-Roman",
                  "TimesNewRomanPS-ItalicMT"}


def _font_class(f):
    """把字型歸類為 sutra / body / neutral 三類，供行內拆分。"""
    if f in _SUTRA_FONTS_STD:
        return "sutra"
    if f in _BODY_FONTS_STD:
        return "body"
    # 已知中性字型（數字/西文）之外，非楷字型一律先視為 body（楷體才是原經文）。
    return "neutral"


def _de_space(text):
    """去掉字距拉開標題的內部空白（如「楞 伽 经（42）」→「楞伽经（42）」）。"""
    return re.sub(r"\s+", "", text)


def _lecture_int(num_text):
    """把講次（阿拉伯/中文數字）轉成 int（不可轉則回原字串）。"""
    num_text = num_text.strip()
    if num_text.isdigit():
        return int(num_text)
    return _CN_NUM.get(num_text, num_text)


def _is_page_number_line(line, text):
    """小字純數字（頁碼）。新書頁碼用 MicrosoftYaHei / Times 等字型，extract.py
    的 is_page_number 只認 Helvetica/Arial，故此處以「字型 < 11.5 且純數字」補抓。"""
    return line.size < 11.5 and re.fullmatch(r"\d{1,4}", text.strip())


_HANZI_RE = re.compile(r"[\u4e00-\u9fff]")
_ALNUM_RE = re.compile(r"[0-9A-Za-z]")
# 前導（開）引號/括號：語義上「開啟」後面的引述，應併入後段。
_OPEN_QUOTE_CHARS = set('“‘「『（(【[')


def _is_open_quote_only(text):
    """純標點 span 是否只含「開引號/開括號」字元（如單獨的「“」）。"""
    t = text.strip()
    return bool(t) and all(c in _OPEN_QUOTE_CHARS for c in t)


def _is_punct_only(text):
    """回傳該 span 是否「只含標點符號」（無漢字/西文字母/數字）。

    用於行內拆分：PDF 抽取時，句尾標點有時被單獨用楷體（KaiTi）或黑體
    排出（如「…一时，」的逗號用 KaiTi）。這類純標點 span 不該觸發楷↔黑
    切分、更不該獨立成段，應併入相鄰的文字段（與中性字型同待遇）。
    """
    t = text.strip()
    if not t:
        return False
    return not (_HANZI_RE.search(t) or _ALNUM_RE.search(t))


def _has_inline_sutra_body_mix(line):
    """判斷一行是否「經文（楷體）與講解（黑體）緊連混排」。

    講經系列（如楞伽）中，講解者常於一句白話裡引述原經文，且經文
    引用與講解文字被排在**同一個視覺行**（楷體 span 與黑體 span 交
    替出現，兩者都含漢字）。這種經文引用前後都不滿足「獨立成段（前後
    都是換行）」的條件，不應被拆成獨立的經文區塊；反觀純粹的標點符號
    用黑體（如「藏识大海境界风动，转识浪起，」的句尾逗號）不算混排。

    回傳 True 表示該行是「經文緊連講解」，應整行歸入講解正文。
    """
    body_hanzi = any(_HANZI_RE.search(sp[0]) for sp in line.spans
                     if sp[1] in _BODY_FONTS_STD)
    sutra_hanzi = any(_HANZI_RE.search(sp[0]) for sp in line.spans
                      if sp[1] in _SUTRA_FONTS_STD)
    return body_hanzi and sutra_hanzi


def _split_mixed_line(line):
    """把一行內「楷(經文)/黑(解說)」混排的 PDF 行切成多個子行。

    楞嚴 docx 轉 PDF 後，經文結尾 + 解說開頭常被合併到同一視覺行。行內
    的數字/西文常落在 TimesNewRoman 等字型（如「坛经（6）」的「6」），
    這些中性字型只併入相鄰段，不觸發切分；只有楷↔黑字型交界才切。
    """
    spans = line.spans
    if not spans or len(spans) < 2:
        return [line]
    from collections import namedtuple
    Sub = namedtuple("SubLine", ["text", "font", "size", "fonts",
                                 "page", "x0", "y0", "block_id", "spans"])

    def _mk(stxt, sfont):
        use_font = sfont if sfont and sfont not in _NEUTRAL_FONTS else line.font
        return Sub(text=stxt, font=use_font, size=line.size, fonts=(use_font,),
                   page=line.page, x0=line.x0, y0=line.y0,
                   block_id=line.block_id, spans=((stxt, use_font, line.size),))

    # 依字型 class 合併相鄰 span；中性 span 併入「後續」有 class 的段
    # （若開頭就中性，併入下一段；若結尾中性，併入上一段）。
    segments = []  # list of [text, class, first_real_font]
    cur_text = ""
    cur_cls = None
    cur_font = None
    for txt, f, sz in spans:
        cls = _font_class(f)
        if not txt.strip():
            # 空白 span：先併入當前段（若無則保留到下一段）
            cur_text += txt
            continue
        if cls == "neutral":
            # 中性字型：併入當前段（若無則暫時累積，稍後併入下一段）
            cur_text += txt
            if cur_font is None:
                cur_font = f
            continue
        if _is_punct_only(txt):
            # 純標點 span。 開引號（如單獨的「“」）是「前導」標點，併入**後段**
            # （後方經文/講解的引述開頭）；閉標點/句讀（逗號、句號、閉引號等）
            # 是「結尾」標點，段中則併入**前段**。
            if _is_open_quote_only(txt):
                # 開引號：併入當前累積、不設 cur_cls/cur_font；下一個實質文字
                # 確定段 class 時，開引號自然落在該段開頭。
                cur_text += txt
                continue
            if cur_cls is not None:
                # 段中閉標點/句讀（如講解裡的楷體逗號「，」）：併入前段，不觸發
                # 切分、不改段字型，避免拆出孤立的 quote/para。
                cur_text += txt
                continue
            # 段首閉標點（跨行的經文尾句號「。」等）：走下方正常 class 切分，
            # 靠主流程 _join 把它併回上一行的經文。
        if cur_cls is None or cls == cur_cls:
            cur_text += txt
            cur_cls = cls
            if cur_font is None:
                cur_font = f
        else:
            segments.append((cur_text, cur_cls, cur_font))
            cur_text = txt
            cur_cls = cls
            cur_font = f
    if cur_cls is not None:
        segments.append((cur_text, cur_cls, cur_font))
    # 若只剩一段或沒有楷↔黑交界，本不需切分，但該段可能含有純標點 span（其
    # 字型不反映段內文字），故仍需依 cur_font 構造 SubLine 校正 font，避免
    # 原行首 span 的楷體標點把整段講解誤判成經文。
    if len(segments) < 2:
        if not segments:
            return [line]
        stxt, scls, sfont = segments[0]
        if _mk(stxt, sfont).font == line.font and not _is_punct_only(stxt.strip()):
            return [line]
        return [_mk(stxt, sfont)]
    classes = [c for _, c, _ in segments]
    if not (("sutra" in classes) and ("body" in classes)):
        if not segments:
            return [line]
        stxt, scls, sfont = segments[0]
        if _mk(stxt, sfont).font == line.font and not _is_punct_only(stxt.strip()):
            return [line]
        return [_mk(stxt, sfont)]
    subs = []
    for stxt, scls, sfont in segments:
        stxt_clean = stxt.strip()
        if not stxt_clean:
            continue
        subs.append(_mk(stxt, sfont))
    return subs or [line]


def _parse_jiangjing(ctx, with_chapters=False, inline_sutra_to_body=False):
    """講經系列通用解析：h2=講次（含音檔）、h3=章/品、quote=楷體原經文、
    para=正文段落（依縮排切分）。

    ``inline_sutra_to_body``：講解文字中**引述**原經文（楷體）且與講解
    緊連在同一視覺行時，整行歸入講解正文（para），不拆成獨立經文區塊。
    只有「前後都是換行、獨立成段」的原經文才分段為 quote。楞伽（lengqie）
    開此選項；楞嚴（lengyanjing）因 docx 轉 PDF 後「經文結尾 + 解說開頭」
    黏同行，仍需行內拆分，維持舊行為。
    """

    para = ""
    quote = ""
    body_left = None
    quote_left = None
    title_buf = []
    # 講解引述經文的「連續流」狀態：講解文字中引述的原經文（楷體）緊連
    # 講解、前後無換行/段落分隔時，這些楷體片段（含跨行的純楷體續行）應
    # 整段併入講解正文，而非拆成獨立 quote。縮排行（新段落）會結束該狀態。
    inline_cite = False

    def flush():
        nonlocal para, quote, quote_left, body_left, inline_cite
        if para.strip():
            ctx.append("para", para.strip())
        if quote.strip():
            ctx.append("quote", quote.strip())
        para, quote = "", ""
        quote_left = None
        body_left = None
        inline_cite = False

    def flush_title():
        nonlocal title_buf, para, body_left
        if not title_buf:
            return
        ds = _de_space("".join(title_buf))
        m = _JIANGJING_LECTURE_RE.match(ds)
        if m:
            n = _lecture_int(m.group(1))
            if isinstance(n, int):
                ds = re.sub(r"([（(])\s*[一二三四五六七八九十百]+\s*([)）])",
                            lambda mm: "%s%d%s" % (mm.group(1), n, mm.group(2)), ds)
            ctx.append("h2", ds, lecture=n)
        else:
            # 誤判為標題的大字（封面/單字），回灌為正文
            body_left = None
            para = _join(para, "".join(title_buf))
        title_buf = []

    for pno, ls in _iter_pages(ctx):
        for line in ls:
            t = _clean(line.text)
            if not t or line.size < _REVISION_BALLOON_MAX_SIZE:
                continue
            # 講解引述經文、經文與講解緊連同行（楷+黑漢字混排）→ 整行併入正文，
            # 不拆成獨立經文；否則經文引用會錯斷成 quote 而切開講解。並進入
            # 「引述流」狀態，讓其後緊接的純楷體續行也併入講解。
            if inline_sutra_to_body and _has_inline_sutra_body_mix(line):
                if title_buf:
                    flush_title()
                if quote.strip():
                    flush()
                ds = _de_space(t)
                if _is_page_number_line(line, t) or _META_RE.match(ds):
                    continue
                if body_left is None:
                    body_left = line.x0
                else:
                    body_left = min(body_left, line.x0)
                if para.strip() and _is_indent_start(line, body_left):
                    flush()
                    # flush 會重置 body_left，此處重新錨定為本行縮排量，
                    # 使後續緊連的楷體引述續行（頂格）能被正確判為「非縮排」。
                    body_left = line.x0
                para = _join(para, t)
                # 引述流狀態：此行（無論縮排與否）都引述了經文並緊連講解，
                # 故在 flush 之後才設 True，讓其後的純楷體續行也併入講解。
                inline_cite = True
                continue
            # 行內楷/黑混排拆分（楞嚴 docx 轉 PDF 後的常見問題）：
            # 把同一行裡不同字型的相鄰 span 切成多個子行，後續主流程逐個處理。
            sub_lines = _split_mixed_line(line)
            for sub in sub_lines:
                t = _clean(sub.text)
                if not t:
                    continue
                line = sub
                ds = _de_space(t)
                # 頁碼 / metadata 行
                if _is_page_number_line(line, t):
                    continue
                if _META_RE.match(ds):
                    continue
                s = line.size
                f = line.font
                is_sutra = f in _SUTRA_FONTS_STD
                # 1. 講次標題（直接匹配，例如「楞伽经（1）」整行）— 不限字型
                if s >= 15.5 and _JIANGJING_LECTURE_RE.match(ds):
                    flush_title()
                    flush()
                    m = _JIANGJING_LECTURE_RE.match(ds)
                    n = _lecture_int(m.group(1))
                    if isinstance(n, int):
                        ds = re.sub(r"([（(])\s*[一二三四五六七八九十百]+\s*([)）])",
                                    lambda mm: "%s%d%s" % (mm.group(1), n, mm.group(2)), ds)
                    ctx.append("h2", ds, lecture=n)
                    continue
                # 2. 楷體大字 = 品/卷名標題（KaiTi ≥15.5，如「断食肉品第八」「卷一」「卷二」）。
                #    四十二章 的「经序/序分」楷體大字實為正文標題的重複渲染，交由步驟 3
                #    以正文大字處理，此處不重複視為 h3。
                if is_sutra and s >= 15.5 and not with_chapters:
                    flush_title()
                    flush()
                    ctx.heading("h3", ds)
                    continue
                # 3. 章/節標題（四十二章「第X章」「前言」「经序」「序分」等，正文大字）
                if (not is_sutra and s >= 15.5 and with_chapters
                        and (_SISHIER_CHAPTER_RE.match(ds) or ds in {"前言", "经序", "序分"})
                        and len(ds) <= _SISHIER_CH_TITLE_MAX):
                    flush_title()
                    flush()
                    ctx.heading("h3", ds)
                    continue
                # 4. 其餘大字行 → 累積（供拆成多行的講次標題，如壇經「坛」＋「经（1）」）
                if s >= 15.5 and not is_sutra:
                    flush()
                    title_buf.append(ds)
                    continue
                if title_buf:
                    flush_title()
                # 5. 楷體 = 原經文（quote）
                if is_sutra:
                    # 四十二章 的「经序/序分」楷體行是章節標題的裝飾性重複（右側邊），略過
                    if with_chapters and ds in {"经序", "序分", "前言"}:
                        continue
                    # 引述流中的頂格楷體 = 講解引述經文的跨行續行（前一行是
                    # 楷/黑混排或引述續行），緊連講解、無段落分隔 → 併入講解。
                    if (inline_sutra_to_body and inline_cite and body_left is not None
                            and not _is_indent_start(line, body_left)):
                        para = _join(para, t)
                        continue
                    if para.strip():
                        flush()
                    if quote_left is None:
                        quote_left = line.x0
                    else:
                        quote_left = min(quote_left, line.x0)
                    if quote.strip() and _is_indent_start(line, quote_left):
                        flush()
                    quote = _join(quote, t)
                    continue
                # 6. 正文段落
                inline_cite = False
                if quote.strip():
                    flush()
                if body_left is None:
                    body_left = line.x0
                else:
                    body_left = min(body_left, line.x0)
                if para.strip() and _is_indent_start(line, body_left):
                    flush()
                para = _join(para, t)
        ctx.add_images_for_page(pno)
    flush_title()
    flush()
    # 後處理：四十二章 的章標題（h3）與下一講的講次標題（h2）印在同一行
    # （章名居左、講次居右），PDF 抽出時章名先於講次，導致章（h3）緊接在
    # 講次（h2）之前、名下內容為 0。把這種「h3 緊接 h2 且中間無內容」的
    # 成對順序對調，讓講次當父、章當子。
    out = []
    i = 0
    n = len(ctx.blocks)
    while i < n:
        b = ctx.blocks[i]
        if (b["kind"] == "h3" and i + 1 < n and ctx.blocks[i + 1]["kind"] == "h2"):
            out.append(ctx.blocks[i + 1])
            out.append(b)
            i += 2
        else:
            out.append(b)
            i += 1
    ctx.blocks = out
    return True


def parse_lengqie(ctx):
    return _parse_jiangjing(ctx, inline_sutra_to_body=True)


# 壇經第 19 講起，PDF 換了排版（KaiTi + MicrosoftYaHei）：經文不再獨立成行，
# 而是與講解擠在同一視覺行（「那么，[講解] 师曰：…[經文] 你以前…[講解]」），
# 字型交界切段後留下一、兩個字的孤立段落。以下後處理把它收斂回前 18 講
# 「經文一行、講解一段」的樣式；只合併相鄰區塊、搬動標點，文字順序不變
# （段落跟播要與音檔對得上）。
_LZ_INLINE_FROM_LECTURE = 19
# 舊排版（經文獨立成行）但同樣超過 130 段的講次，也套用下面的收斂與合併。
_LZ_OLD_LAYOUT_LECTURES = frozenset({12, 16, 17, 18})
_LZ_LEADIN_MAX = 12
_OPEN_PUNCT = "“‘「『《（("
_CLOSE_PUNCT = "”’」』》）)，。；：！？、"
_QUOTE_END_PUNCT = "，。；：！？、”’」』》）)—…"


def _lz_resegment(lecture, series="liuzutanjing"):
    if not isinstance(lecture, int):
        return False
    if series == "lengyanjing":
        # 《楞嚴經》是否合併由「該講實際段數」決定，不由講次編號決定。
        return True
    return lecture >= _LZ_INLINE_FROM_LECTURE or lecture in _LZ_OLD_LAYOUT_LECTURES


def _fix_inline_sutra_layout(blocks):
    """修正「經文與講解同行」排版切出的碎片（只處理 `_lz_resegment` 的講次）。

    1. 經文尾端的開引號/書名號屬於下一段講解（「…对，“」+「直”是…」）→ 移到下一段開頭。
    2. 經文尾端被誤排成楷體的 1–2 字（「痴与慧对，痴」+「是对凡夫…」，或緊接經文、
       自成一塊的「志道」）→ 移到下一段開頭。
    3. 講解句中途引用的經文（前段以開引號結尾或後段以閉標點開頭，且經文本身沒有
       句讀收尾，如「然后呢，“」+「吾所见戒定慧又别」+「”，我见到的…」）→ 三段併成一段講解。
    4. 引出經文的短引導語（「那么，」「下一句，」「惠能说，」）→ 併入前一段講解。
    5. 講解停在句中（以漢字收尾）、下一段又是講解 → 接回同一段（p380 換頁行被
       Word 修訂設成首行縮排而誤判為新段）。
    6. 講解逐句重引經文時誤排成楷體的「“…”，」（第 16–18 講）→ 連同前段尾端的
       開引號，併到下一段講解開頭（同講其他重引本來就排在講解裡）。
    """
    out = []
    lecture = None
    for b in blocks:
        if b["kind"] == "h2":
            lecture = b.get("lecture")
        if _lz_resegment(lecture) and b["kind"] in ("para", "quote") and out:
            b = dict(b)
            prev = out[-1]
            if prev["kind"] == "quote" and b["kind"] == "para":
                q = prev["text"]
                m = re.search(r"[%s]+$" % re.escape(_OPEN_PUNCT), q)
                if not m:
                    m = re.search(r"(?<=[，。；！？])[\u4e00-\u9fff]{1,2}$", q)
                if (len(out) >= 2 and out[-2]["kind"] == "quote"
                        and re.fullmatch(r"[\u4e00-\u9fff]{1,2}", q)):
                    out.pop()
                    b["text"] = q + b["text"]
                    prev = out[-1]
                elif m and m.start() > 0:
                    prev["text"] = q[:m.start()]
                    b["text"] = m.group() + b["text"]
            if (b["kind"] == "para" and len(out) >= 2 and prev["kind"] == "quote"
                    and out[-2]["kind"] == "para"
                    and prev["text"][-1] not in _QUOTE_END_PUNCT
                    and (out[-2]["text"][-1] in _OPEN_PUNCT
                         or b["text"][0] in _CLOSE_PUNCT)):
                out.pop()
                out[-1]["text"] = _join(_join(out[-1]["text"], prev["text"]), b["text"])
                continue
            if (b["kind"] == "para" and len(out) >= 2 and prev["kind"] == "quote"
                    and out[-2]["kind"] == "para"):
                lead = re.search(r"(?<=.)[“‘]$", out[-2]["text"])
                cite = (lead.group() if lead else "") + prev["text"]
                if re.fullmatch(r"[“‘].*[”’]，", cite):
                    if lead:
                        out[-2]["text"] = out[-2]["text"][:-1]
                    out.pop()
                    b["text"] = _join(cite, b["text"])
                    prev = out[-1]
            if (b["kind"] == "quote" and prev["kind"] == "para" and len(out) >= 2
                    and out[-2]["kind"] == "para"
                    and len(_de_space(prev["text"])) <= _LZ_LEADIN_MAX):
                out.pop()
                out[-1]["text"] = _join(out[-1]["text"], prev["text"])
            if (b["kind"] == "para" and prev["kind"] == "para"
                    and re.search(r"[\u4e00-\u9fff]$", prev["text"])):
                prev["text"] = _join(prev["text"], b["text"])
                continue
        out.append(b)
    return out


# 第 19 講起逐句念、逐句講，經文被切成半句（「无生无灭，」講解「是如来清净禅；」講解）。
# 前 18 講是「一句完整經文一行、講解在其下」，講解內以引號重引字句。
_LZ_CLAUSE_OPEN = "，、："
# 引出偈頌的「…偈曰：」「听吾偈。”曰：」維持單獨一行（前 18 講偈語另起一行）。
_LZ_VERSE_INTRO_RE = re.compile(r"(?:[偈颂][^，。：]*|”)曰：$")
# 第 24 講三十六對的清單項目「天与地对，」「无情五对：」：只有講解點名了該對
# （「语和法，是相对的」）才併成一行，只說「这个也知道」的併了就看不出在講哪一對。
_LZ_PAIR_END_RE = re.compile(r"(?:与[^，：]+对，|[一二三四五六七八九十]+对：)$")
_LZ_PAIR_START_RE = re.compile(r"^[^，：。]{1,4}与[^，：。]{1,4}对")
# 機緣品每個故事的開頭「僧志道，广州南海人也。」「怀让禅师，金州杜氏子也。」：
# 不接到上一個故事的最後一句經文後面。
_LZ_STORY_START_RE = re.compile(r"^(?:僧[^，。]{2}|[^，。]{2,4}禅师)，[^，。]{1,8}(?:人|氏子?)也?[，。]")
# 前 18 講講解段落 99% ≤ 190 字、最長 235 字：接起來超過此長度就維持分段，碎片例外。
_LZ_PARA_JOIN_MAX = 240
_LZ_PARA_FRAGMENT = 20
# 半句合併後仍超過此段數的講次，再把整句經文接起來（前 18 講多在 80–140 段）。
_LZ_LECTURE_MAX_PARAS = 130
# 逐級放寬，每講取第一個能讓段數 ≤ _LZ_LECTURE_MAX_PARAS 的級別：
# (兩句經文之間的講解最多幾字才把兩句接起, 相鄰兩段講解合計最多幾字就直接接起)；
# None＝只接半句經文。
_LZ_MERGE_LEVELS = (None, (40, 0), (60, 0), (80, 0), (120, 0), (120, 200))
# 整句接起後的經文上限：前 18 講經文行 99% ≤ 80 字。
_LZ_SENTENCE_MAX = 80


def _is_verse_line(text, sizes=(5, 6, 7)):
    """整行都是等長的五、六、七言句（偈頌）：前 18 講偈句自成一行，不與散文經文相併。"""
    if not re.fullmatch(r"(?:[\u4e00-\u9fff]+[，。；？！])+[”’]?", text):
        return False
    segs = {len(s) for s in re.findall(r"[\u4e00-\u9fff]+", text)}
    return len(re.findall(r"[，。；？！]", text)) >= 2 and len(segs) == 1 and segs <= set(sizes)


def _names_own_pair(item, expl):
    return bool((set(re.findall(r"[\u4e00-\u9fff]", item)) - set("与对此是也")) & set(expl))


def _repeat_para_ends(blocks):
    """一講裡哪些逐句經文剛好念到講次開頭整段經文的段落結尾（之後是新的一段，不跨段接起），
    以及哪些落在開頭整段經文的偈頌段裡（整段等長四到七言；四言單看一行分不出偈或散文）。

    回傳 (ends, verse)；偈頌行也算在 ends 裡。
    """
    full, bounds, verses, body, seen_para = "", set(), [], [], False
    for i, b in enumerate(blocks):
        if b["kind"] == "para":
            seen_para = True
        elif b["kind"] == "quote":
            near_quote = any(0 <= j < len(blocks) and blocks[j]["kind"] == "quote"
                             for j in (i - 1, i + 1))
            if not seen_para or near_quote:
                start = len(full)
                full += re.sub(r"[^\u4e00-\u9fff]", "", b["text"])
                bounds.add(len(full))
                if _is_verse_line(b["text"], (4, 5, 6, 7)):
                    verses.append((start, len(full)))
            else:
                body.append(i)
    ends, verse, pos = set(), set(), 0
    for i in body:
        t = re.sub(r"[^\u4e00-\u9fff]", "", blocks[i]["text"])
        p = full.find(t, pos) if t else -1
        if p >= 0:
            pos = p + len(t)
            if any(s <= p and pos <= e for s, e in verses):
                verse.add(i)
            if pos in bounds or i in verse:
                ends.add(i)
    return ends, verse


def _merge_lecture_sutra(blocks, level):
    """一講（不含 h2）的經文合併；level 見 `_LZ_MERGE_LEVELS`。"""
    e_short, ee_max = level or (-1, 0)
    ends, verse = _repeat_para_ends(blocks)
    size = lambda t: len(_de_space(t))
    out = []
    seen_para = False
    last_quote = None
    last_end = False
    join_next = False
    for i, b in enumerate(blocks):
        if b["kind"] not in ("para", "quote"):
            last_quote = None
            join_next = False
            out.append(b)
            continue
        if b["kind"] == "quote":
            if last_quote is not None and out[-1]["kind"] == "para":
                q, t = out[last_quote]["text"], b["text"]
                single = last_quote == len(out) - 2
                if _LZ_VERSE_INTRO_RE.search(q):
                    ok = False
                elif _LZ_PAIR_END_RE.search(q):
                    nxt = blocks[i + 1] if i + 1 < len(blocks) else {"kind": None}
                    ok = (level is not None and single
                          and size(q) + size(t) <= _LZ_SENTENCE_MAX
                          and (not _LZ_PAIR_START_RE.match(t)
                               or nxt["kind"] == "para" and _names_own_pair(t, nxt["text"])))
                elif q[-1] in _LZ_CLAUSE_OPEN:
                    ok = True
                else:
                    ok = (single and not last_end and i not in verse
                          and size(out[-1]["text"]) <= e_short
                          and "偈" not in q + t and not _LZ_STORY_START_RE.match(t)
                          and not _is_verse_line(q) and not _is_verse_line(t)
                          and size(q) + size(t) <= _LZ_SENTENCE_MAX)
                if ok:
                    out[last_quote] = dict(out[last_quote], text=_join(q, t))
                    last_end = i in ends
                    join_next = True
                    continue
            out.append(b)
            last_quote = len(out) - 1 if seen_para else None
            last_end = i in ends
            join_next = False
            continue
        seen_para = True
        if out and out[-1]["kind"] == "para":
            la, lb = size(out[-1]["text"]), size(b["text"])
            if join_next:
                ok = min(la, lb) <= _LZ_PARA_FRAGMENT or la + lb <= _LZ_PARA_JOIN_MAX
            else:
                ok = level is not None and (
                    min(la, lb) <= _LZ_PARA_FRAGMENT and la + lb <= _LZ_PARA_JOIN_MAX
                    or la + lb <= ee_max)
            join_next = False
            if ok:
                out[-1] = dict(out[-1], text=_join(out[-1]["text"], b["text"]))
                continue
        join_next = False
        out.append(b)
    return out


def _merge_sutra_clauses(blocks, series="liuzutanjing"):
    """把逐句念的經文接回一行，夾在中間的講解移到合併後的經文之下。

    S1 E1 S2 E2 → (S1S2) (E1E2)：經文與講解各自的先後順序不變，只是相鄰的
    兩句經文、以及原本被 S2 隔開的 E1 尾段與 E2 首段各自接成一段（接起來
    太長則維持兩段）。一律接起以「，、：」收尾的半句；段數仍超過
    `_LZ_LECTURE_MAX_PARAS` 的講次，再依 `_LZ_MERGE_LEVELS` 逐級接起中間只隔
    一段短講解的整句、相鄰的短講解（舊排版講次不用這一級）。講次開頭的整段經文
    （第一段講解之前）、相鄰無講解的經文、偈頌與引出偈頌的行、故事開頭句不動；
    整句不跨越開頭整段經文的分段。
    """
    starts = [i for i, b in enumerate(blocks) if b["kind"] == "h2"] + [len(blocks)]
    out = list(blocks[:starts[0]])
    for s, e in zip(starts, starts[1:]):
        body = blocks[s + 1:e]
        n = blocks[s].get("lecture")
        if series == "lengyanjing" and sum(b["kind"] in ("para", "quote") for b in body) <= 120:
            # 段數 ≤120 的講次完全保留原分段，不套任何合併層級。
            out += [blocks[s]] + body
            continue
        if _lz_resegment(n, series):
            # 舊排版的講解分段是原書的分段，不再把相鄰講解接起（最後一級）。
            levels = _LZ_MERGE_LEVELS[:-1] if n in _LZ_OLD_LAYOUT_LECTURES else _LZ_MERGE_LEVELS
            for level in levels:
                merged = _merge_lecture_sutra(body, level)
                if sum(b["kind"] in ("para", "quote") for b in merged) <= _LZ_LECTURE_MAX_PARAS:
                    break
            body = merged
        out += [blocks[s]] + body
    return out


# 少數偈頌師父是「兩首（各兩句）一氣念完、再一起講解」，音檔順序是
# 偈1 → 偈2 → 解1 → 解2，與書面「偈1 解1 偈2 解2」相反。段落跟播以文件順序
# 對音檔，這種排法會讓第 2 首偈的時間落在第 1 段講解裡（六祖壇經 L15 實例：
# 75/77 兩句一起念 1303.7–1310.0，76/78 兩段講解 1310.6–1341.8）。故依音檔
# 把它們接成「一段經文（兩首偈）＋一段講解（兩段併一）」。
# 鍵＝講次；值＝(前一段開頭, 後一段開頭)；後段文字併入前段並前移。
# 只列師父真的連著念的組，其餘偈句（念一句講一句）一律不動。
_LZ_RECITED_TOGETHER = {
    15: (
        ("迷人修福不修道", "布施供养福无边"),
        ("迷闷的人只知道修福", "布施和供养的功德"),
    ),
}


def _merge_recited_together(blocks):
    """把 `_LZ_RECITED_TOGETHER` 列出的前後兩段接成一段（後段前移併入前段）。

    S1 E1 S2 E2 → (S1S2) E1 E2 → (S1S2) (E1E2)：後段（S2／E2）的文字接到
    前段尾端並刪除原段，其餘段落順序不變。找不到（文字改版）就整組跳過，
    不猜測、不動其他段落。
    """
    starts = [i for i, b in enumerate(blocks) if b["kind"] == "h2"] + [len(blocks)]
    out = list(blocks[:starts[0]])
    for s, e in zip(starts, starts[1:]):
        body = list(blocks[s + 1:e])
        for head, tail in _LZ_RECITED_TOGETHER.get(blocks[s].get("lecture"), ()):
            ib = next((k for k, b in enumerate(body)
                       if b["kind"] in ("para", "quote") and b["text"].startswith(tail)), None)
            if ib is None:
                continue
            # 往前找**最近**的同類段（講次開頭另有一份全章經文也以同句開頭，
            # 不能用首次命中，否則會併到那份全文經文上）。
            ia = next((k for k in range(ib - 1, -1, -1)
                       if body[k]["kind"] == body[ib]["kind"]
                       and body[k]["text"].startswith(head)), None)
            if ia is None or ia >= ib:
                continue
            body[ia] = dict(body[ia], text=_join(body[ia]["text"], body[ib]["text"]))
            del body[ib]
        out.append(blocks[s])
        out += body
    return out


# 部首補充區（U+2E80–U+2EFF）沒有 NFKC 對應，需自行對照（壇經第 6 講）。
_CJK_RADICALS = str.maketrans("⻙⻅⻝⻘⻩⻓⻆⻬⻰⻔⻚⻄", "韦见食青黄长角齐龙门页西")
_CJK_SPACE_RE = re.compile(
    r"(?<=[\u4e00-\u9fff“”，。、？；：！]) +(?=[\u4e00-\u9fff“”，。、？；：！])")


def _tidy_blocks(blocks):
    """壇經／楞嚴收尾：部首字碼換回通用漢字，去掉中文字間的空格、疊字標點與段尾的開引號。"""
    for b in blocks:
        if b["kind"] in ("para", "quote"):
            t = _CJK_SPACE_RE.sub("", b["text"].translate(_CJK_RADICALS))
            b["text"] = re.sub(r"([，。])\1+", r"\1", t)
    # 開引號落在段尾時移到下一段開頭
    for a, b in zip(blocks, blocks[1:]):
        if a["kind"] in ("para", "quote") and b["kind"] in ("para", "quote") and len(a["text"]) > 1:
            t = a["text"].rstrip("“‘")
            a["text"], b["text"] = t, a["text"][len(t):] + b["text"]


def parse_liuzutanjing(ctx):
    _parse_jiangjing(ctx)
    ctx.blocks = _merge_sutra_clauses(_fix_inline_sutra_layout(ctx.blocks))
    ctx.blocks = _merge_recited_together(ctx.blocks)
    _tidy_blocks(ctx.blocks)
    return True


def parse_lengyanjing(ctx):
    ok = _parse_jiangjing(ctx)
    if ok:
        # 與六祖相同：只合併相鄰經文／講解，段落總字數不變；
        # 超過 120 段的講次逐級收斂到 ≤130，其他講次完全不動。
        ctx.blocks = _merge_sutra_clauses(ctx.blocks, series="lengyanjing")
        _tidy_blocks(ctx.blocks)
    return ok


def parse_sishierzhang(ctx):
    return _parse_jiangjing(ctx, with_chapters=True)


def parse_ganen(ctx):
    """感恩与讲经：單一講次（無編號），封面標題為 h2，無楷體原經文。"""
    para = ""
    body_left = None
    first_heading = False

    def flush():
        nonlocal para, body_left
        if para.strip():
            ctx.append("para", para.strip())
        para = ""
        body_left = None

    for pno, ls in _iter_pages(ctx):
        for line in ls:
            t = _clean(line.text)
            if not t:
                continue
            ds = _de_space(t)
            if _is_page_number_line(line, t):
                continue
            if re.match(r"^时间[：:]", ds) or ds.startswith("完整音频"):
                continue
            s = line.size
            # 封面標題「感 恩 与 讲 经」僅出現一次
            if ds == "感恩与讲经" and s >= 15.5 and not first_heading:
                flush()
                ctx.append("h2", "感恩与讲经", lecture=1)
                first_heading = True
                continue
            if body_left is None:
                body_left = line.x0
            else:
                body_left = min(body_left, line.x0)
            if para.strip() and _is_indent_start(line, body_left):
                flush()
            para = _join(para, t)
        ctx.add_images_for_page(pno)
    flush()
    return True


# ---------------------------------------------------------------------- #
# 05 圆觉经讲记
# ---------------------------------------------------------------------- #

# 05 圆觉经讲记
# ---------------------------------------------------------------------- #

_LABEL_RE = re.compile(r"(译文|注解|解析|本章大义|原经文)[:：\s]*$")
_XJDU_RE = re.compile(r"^原文精读\s*\d*$")
# 解析內重引經文（編號 + 作/任/止/滅病）應為粗體且獨立成行
_SUTRA_NUM_RE = re.compile(r"^\d+\.\s*[一二三四]者.*病")
# 解析中「若诸菩萨...」類編號經文
_SUTRA_NUM_RE2 = re.compile(r"^\d+\.\s*若诸菩萨")
_SUTRA_KEYWORDS = ("若复有人作如是言", "彼圆觉性", "欲求圆觉", "离四病者", "若诸菩萨")
# 《圓覺經》的粗體字型（經文條目用粗體排，名相詞頭也用粗體）
_XJ_BOLD_FONT = "MicrosoftYaHei-Bold"


def _bold_sutra_tail(line, corpus):
    """回傳「行尾的粗體經文」文字；此行不是經文重引則回傳 None。

    《圓覺經》的「解析」把經文條目排成「編號（一般字型）＋經文（粗體）」，
    例：「1. 一切障碍即究竟觉。」（編號一般字型、經文粗體）；而「名相注釋」
    排成「粗體詞頭（行中）＋說明（一般字型）」，例：「2. 得念失念：這是指…」。
    兩者都含粗體，須同時滿足下列兩點才能區分開：

    1. 粗體文字命中全書原經文語料（n-gram 重疊比）；
    2. 粗體位於**行尾**（其後沒有一般字型的說明文字）。

    第 2 點是關鍵：名相詞頭後面接著說明，粗體不在行尾，故不會被誤判。
    """
    spans = [s for s in line.spans if s[0].strip()]
    if not spans:
        return None
    if not spans[-1][1].startswith(_XJ_BOLD_FONT):
        return None
    bold_text = "".join(t for t, f, _ in spans if f.startswith(_XJ_BOLD_FONT)).strip()
    if not bold_text or not corpus.matches(bold_text):
        return None
    return bold_text


def parse_yuanjue(ctx):
    para = ""
    quote = ""
    body_left = None
    quote_left = None
    # 本段是否為「經文條目」（見 _bold_sutra_tail）：獨立成段的經文條目輸出為
    # 經文區塊（quote），讓讀者在讀講解時能把這段經文置頂。
    para_sutra = None

    # 預先收集全書 KaiTi 經文語料，用於判斷解析中重引的經文句（即使首行為常規字體）
    _quote_corpus_parts = []
    for _pno, _ls in sorted(ctx.lines_by_page.items()):
        if _pno in ctx.toc_pages:
            continue
        for _line in _ls:
            if _line.font == "KaiTi":
                _ct = _clean(_line.text)
                if _ct:
                    _quote_corpus_parts.append(_ct)
    _quote_corpus = "".join(_quote_corpus_parts)
    # n-gram 語料（與《金剛經》共用 _SutraCorpus）：判斷粗體條目是否真為經文
    _sutra_corpus = _SutraCorpus(_quote_corpus_parts)

    def _is_quote_substring(txt: str) -> bool:
        # 去編號後，取前 15 字判斷是否出現在原經文語料中
        stripped = re.sub(r"^\d+\.\s*", "", txt).strip()
        if len(stripped) < 8:
            return False
        probe = stripped[:15]
        return probe in _quote_corpus

    def flush():
        nonlocal para, quote, quote_left, para_sutra
        if para.strip():
            # 整段就是「經文條目」→ 輸出為經文區塊
            if para_sutra is not None and para.strip() == para_sutra:
                ctx.append("quote", para.strip())
            else:
                ctx.append("para", para.strip())
        if quote.strip():
            ctx.append("quote", quote.strip())
        para, quote = "", ""
        quote_left = None
        para_sutra = None

    for pno, ls in _iter_pages(ctx):
        for line in ls:
            t = _clean(line.text)
            if not t:
                continue
            f, s = line.font, line.size
            bold = f.startswith(_XJ_BOLD_FONT)
            if s >= 17 and (f == "KaiTi" or bold):
                flush()
                ctx.heading("h2", t)
                body_left = None
            elif bold and _XJDU_RE.match(t):
                flush()
                ctx.heading("h3", t)
                body_left = None
            elif bold and _LABEL_RE.sub("", t).strip() == "":
                flush()
                label = _LABEL_RE.sub("", t).strip()
                ctx.append("label", label or t.rstrip("：:"))
                body_left = None
            elif f == "KaiTi":
                if para.strip():
                    flush()
                # 經文依原書縮排分段
                if quote_left is None:
                    quote_left = line.x0
                else:
                    quote_left = min(quote_left, line.x0)
                if quote.strip() and _is_indent_start(line, quote_left):
                    flush()
                quote = _join(quote, t)
            elif bold:
                # 整行粗體 = 解析中重引的原經文（名相詞頭的粗體後面接著說明，
                # 不會整行皆粗體）。同樣輸出為經文區塊（見文末的 strong→quote）。
                if para.strip() or quote.strip():
                    flush()
                ctx.append_strong_line(t)
            else:
                # 譯文小標「1. 提问部分」「2. 佛答部分」應獨立成行，不與後續正文黏合
                if re.match(r"^\d+\.\s*(提问部分|佛答部分)\s*$", t):
                    if para.strip() or quote.strip():
                        flush()
                    ctx.append("para", t)
                    body_left = None
                    continue
                # 解析中重引經文：編號「1. 一者作病…」或「1. 若诸菩萨…」等雖為常規字體，仍應視為經文獨立成行
                _is_sutra = _SUTRA_NUM_RE.match(t) is not None or _SUTRA_NUM_RE2.match(t) is not None
                if not _is_sutra and re.match(r"^\d+\.", t):
                    if any(kw in t for kw in _SUTRA_KEYWORDS):
                        _is_sutra = True
                    elif "若诸菩萨" in t or "此菩萨者" in t or "名单修" in t:
                        _is_sutra = True
                    elif _is_quote_substring(t):
                        _is_sutra = True
                    elif "若经夏首" in t or "至安居日" in t or "踞菩萨乘" in t:
                        _is_sutra = True
                # 無編號但為經文片段的連續行（例如「彼实华生处...」被誤切為常規時）亦視為經文
                if not _is_sutra and len(t) > 12 and _is_quote_substring(t):
                    # 若前一區塊已是編號經文的強行，後續常規片段應合併
                    prev = ctx.blocks[-1] if ctx.blocks else None
                    if prev and prev["kind"] == "strong" and _SUTRA_NUM_RE.match(prev["text"][:10]) is None:
                        # 檢查是否為同一經句的延續
                        if any(kw in t for kw in ("彼", "此", "皆", "亦", "故")):
                            _is_sutra = True
                if _is_sutra:
                    if para.strip() or quote.strip():
                        flush()
                    ctx.append_strong_line(t)
                    body_left = None
                    continue
                # 「編號（一般字型）＋經文（粗體）」的經文條目：粗體在行尾且命中
                # 經文語料 → 整段視為經文（獨立成段時輸出為經文區塊）。
                _is_bold_sutra = _bold_sutra_tail(line, _sutra_corpus) is not None
                if quote.strip():
                    flush()
                if re.match(r"^\d{1,2}[.．]", t):
                    flush()
                if body_left is None:
                    body_left = line.x0
                else:
                    body_left = min(body_left, line.x0)
                if para.strip() and _is_indent_start(line, body_left):
                    flush()
                if _is_bold_sutra and not para.strip():
                    para_sutra = t
                para = _join(para, t)
        ctx.add_images_for_page(pno)
    flush()
    # 解析中重引的經文（原本以粗體 strong 區塊輸出）改為經文區塊（quote）：
    # 經文樣式、搜尋錨點與每日精選的經文防線都以它為對象（本書不提供
    # 經文置頂，見 config.BookConfig 的 sutra_pin）。
    # 少數粗體段落其實是老師的白話（引用經文但夾雜自己的話），以經文語料的
    # n-gram 重疊比再確認一次，不像經文者維持一般段落。
    for _b in ctx.blocks:
        if _b["kind"] == "strong":
            _b["kind"] = "quote" if _sutra_corpus.matches(_b["text"]) else "para"
    return True


PARSERS = {
    "zuochan": parse_zuochan,
    "wendalu": parse_wendalu,
    "zuochan2": parse_zuochan2,
    "jingang": parse_jingang,
    "yuanjue": parse_yuanjue,
    "ganen": parse_ganen,
    "sishierzhang": parse_sishierzhang,
    "lengqie": parse_lengqie,
    "liuzutanjing": parse_liuzutanjing,
    "lengyanjing": parse_lengyanjing,
}


def parse_book(parser_key, lines_by_page, toc_pages, images_by_page):
    ctx = ParseContext(lines_by_page, toc_pages, images_by_page)
    ok = PARSERS[parser_key](ctx)
    # 後處理：坐禅2 中「上半場第一個500年（公元前1000年」/「公元前500年)」等被 PDF 換行切成兩條同級標題，需合併且補「—」
    if parser_key == "zuochan2" and ok:
        merged = []
        for blk in ctx.blocks:
            if blk["kind"] in ("h2", "h3", "h4") and merged and merged[-1]["kind"] == blk["kind"]:
                prev = merged[-1]
                # 僅合併明顯斷裂的標題：前一條以「年」或「（」結尾，後一條以「公元」開頭
                if re.match(r".*?[（(]\s*$|.*年\s*$", prev["text"]) and re.match(r"^\s*公元", blk["text"]):
                    # 補上破折號避免「1000年公元前500年」黏連
                    joiner = "—" if not prev["text"].endswith("—") and not blk["text"].startswith("—") else ""
                    prev["text"] = prev["text"].rstrip(" \t") + joiner + blk["text"].lstrip(" \t")
                    # 合併計數（若有）
                    if "count" in prev and "count" in blk:
                        prev["count"] = prev.get("count", 0) + blk.get("count", 0)
                    continue
            merged.append(blk)
        ctx.blocks = merged
        # 修復已透過 heading 合併但缺少破折號的標題（例如「1000 年公元前500」→「1000 年—公元前500」）
        for blk in ctx.blocks:
            if blk["kind"] in ("h2", "h3", "h4") and "年公元" in blk["text"] and "年—公元" not in blk["text"]:
                blk["text"] = blk["text"].replace("年公元", "年—公元")
            # 修復「500年）」等缺失右括號完整性的細節（已在 PDF 中正確，此處僅保底）
            if blk["kind"] in ("h2", "h3", "h4") and blk["text"].endswith("年"):
                # 若標題以「年」結尾且包含「（」但無「）」，補齊（極少見，防禦性）
                if "（" in blk["text"] and "）" not in blk["text"]:
                    blk["text"] = blk["text"] + "）"
    return ctx.blocks if ok else []
