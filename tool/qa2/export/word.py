"""Word 書稿與未校對清單。版面數值取自消業篇範本（字型、字級、縮排、段距、分隔線、頁碼）。"""
from __future__ import annotations

import io
import zipfile
from datetime import datetime

import docx
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

import content

RULE = "_" * 50
SHADE = "FFF2CC"
FONTS = {"s": {"body": "宋体", "cover": "黑体", "lang": "zh-CN"},
         "t": {"body": "新細明體", "cover": "微軟正黑體", "lang": "zh-TW"}}


def element(tag: str, **attrs):
    out = OxmlElement(tag)
    for key, value in attrs.items():
        out.set(qn("w:" + key), str(value))
    return out


def set_font(holder, east: str, latin: str = "Times New Roman", lang: str | None = None) -> None:
    """`holder` 是樣式或 run。"""
    props = holder.element.get_or_add_rPr()
    fonts = props.find(qn("w:rFonts"))
    if fonts is None:
        fonts = element("w:rFonts")
        props.insert(0, fonts)
    fonts.attrib.clear()
    for key, value in (("ascii", latin), ("eastAsia", east), ("hAnsi", latin)):
        fonts.set(qn("w:" + key), value)
    if lang:
        props.append(element("w:lang", val="en-US", eastAsia=lang))


class Writer:
    def __init__(self, volume: content.Volume, date: str):
        self.volume, self.date = volume, date
        self.font = FONTS[volume.lang]
        self.doc = docx.Document()
        self.bookmarks = 0
        self.styles()
        self.layout(self.doc.sections[0])

    def styles(self) -> None:
        styles = self.doc.styles
        set_font(styles["Normal"], self.font["body"], lang=self.font["lang"])
        styles["Normal"].font.size = Pt(10.5)
        for level, size in ((1, 16), (2, 14), (3, 12), (4, 10.5), (5, 10.5), (6, 10.5)):
            style = styles[f"Heading {level}"]
            set_font(style, self.font["body"], self.font["body"] if level == 1 else "Times New Roman")
            style.font.size, style.font.bold, style.font.italic = Pt(size), True, False
            style.font.color.rgb = RGBColor(0, 0, 0)
            if level > 1:
                style.paragraph_format.space_before = style.paragraph_format.space_after = Pt(6)
        for level in range(1, 4):
            style = styles.add_style(f"toc {level}", WD_STYLE_TYPE.PARAGRAPH, builtin=True)
            style.base_style = styles["Normal"]
            style.paragraph_format.left_indent = Pt(21 * (level - 1))
            style.paragraph_format.space_after = Pt(5)

    @staticmethod
    def layout(section) -> None:
        section.page_width, section.page_height = Inches(8.5), Inches(11)
        section.left_margin = section.right_margin = Inches(1.25)
        section.top_margin = section.bottom_margin = Inches(1)

    # ---- 段落 ----

    def text(self, text: str, *, bold: bool = False, tight: bool = False, shade: bool = False):
        """內文。`tight`＝同一則提問或回答內，後面還有自然段。"""
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(21)
        if tight:
            p.paragraph_format.space_after = Pt(0)
        run = p.add_run(text)
        run.bold = True if bold else None
        if shade:
            self.shade(p)
        return p

    @staticmethod
    def shade(p) -> None:
        shd = element("w:shd", val="clear", color="auto", fill=SHADE)
        props = p._p.get_or_add_pPr()
        after = [x for x in props if x.tag in (qn("w:spacing"), qn("w:ind"), qn("w:jc"), qn("w:rPr"))]
        after[0].addprevious(shd) if after else props.append(shd)

    def bookmark(self, p, name: str) -> None:
        self.bookmarks += 1
        start = element("w:bookmarkStart", id=self.bookmarks, name=name)
        first = p._p.find(qn("w:r"))
        first.addprevious(start)
        p._p.append(element("w:bookmarkEnd", id=self.bookmarks))

    def block(self, rows: list[str], bold: bool, shade: bool) -> list:
        return [self.text(t, bold=bold, tight=i < len(rows) - 1, shade=shade) for i, t in enumerate(rows)]

    def images(self, rows: list[dict]) -> None:
        for image in rows:
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            scale = min(1, 5.5 * 96 / image["width"], 7 * 96 / image["height"])
            shape = p.add_run().add_picture(io.BytesIO(content.png(self.volume.images / image["file"])),
                                            width=Inches(image["width"] * scale / 96))
            shape._inline.docPr.set("name", image["file"])
            shape._inline.docPr.set("descr", image["alt"])

    def entry(self, e: content.Entry) -> None:
        shade = e.mark is not None
        made = []
        if shade:
            p = self.text(f"【{self.volume.words['unreviewed']} {e.mark}】{self.volume.ui[e.badge]}", bold=True, tight=True, shade=True)
            p.runs[0].font.color.rgb = RGBColor(0xC0, 0, 0)
            p.paragraph_format.keep_with_next = True
            made.append(p)
        made += self.block(self.volume.question(e), False, shade)
        self.images(e.q_images)
        made += self.block(self.volume.answer(e), True, shade)
        self.images(e.a_images)
        if made:
            self.bookmark(made[0], "seg_" + e.id.removeprefix("question-").replace("-", "_"))
        self.doc.add_paragraph(RULE)

    # ---- 封面、目錄、頁碼 ----

    def cover_line(self, text: str, size: float) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.bold, run.font.size = True, Pt(size)
        set_font(run, self.font["cover"], self.font["cover"])

    def cover(self) -> None:
        for _ in range(4):
            self.doc.add_paragraph().paragraph_format.space_after = Pt(24)
        self.cover_line(self.volume.words["book"], 26)
        self.cover_line(self.volume.name, 22)
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    @staticmethod
    def field(p, code: str, value: str = "", dirty: bool = False, close: bool = True) -> None:
        def add(child) -> None:
            r = element("w:r")
            r.append(child)
            p.append(r)
        begin = element("w:fldChar", fldCharType="begin")
        if dirty:
            begin.set(qn("w:dirty"), "true")
        add(begin)
        instruction = element("w:instrText")
        instruction.set(qn("xml:space"), "preserve")
        instruction.text = f" {code} "
        add(instruction)
        add(element("w:fldChar", fldCharType="separate"))
        if value:
            t = element("w:t")
            t.text = value
            add(t)
        if close:
            add(element("w:fldChar", fldCharType="end"))

    def contents(self) -> None:
        """目錄欄位，先放好各節名稱；頁碼要由 Word 計算，所以標成需要更新。和範本一樣放在內容控制項裡。"""
        body = self.doc.element.body
        before = len(body)
        title = self.doc.add_paragraph()
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = title.add_run(self.volume.words["toc"])
        run.bold, run.font.size = True, Pt(16)
        rows = [s for s in self.volume.sections if 1 <= s.depth <= 3]
        for i, section in enumerate(rows):
            p = self.doc.add_paragraph(style=f"toc {section.depth}")
            p.paragraph_format.tab_stops.add_tab_stop(Pt(431.5), docx.enum.text.WD_TAB_ALIGNMENT.RIGHT,
                                                      docx.enum.text.WD_TAB_LEADER.DOTS)
            if i == 0:
                self.field(p._p, r'TOC \o "1-3" \h \z \u', dirty=True, close=False)
            link = element("w:hyperlink", anchor=self.anchor(section.id), history=1)
            p._p.append(link)
            for child in ("w:t", "w:tab"):
                r, x = element("w:r"), element(child)
                if child == "w:t":
                    x.text = section.title
                r.append(x)
                link.append(r)
            self.field(link, rf"PAGEREF {self.anchor(section.id)} \h")
        if rows:
            r = element("w:r")
            r.append(element("w:fldChar", fldCharType="end"))
            p._p.append(r)
        # body 最後一項固定是 sectPr
        box, props, part, inside = (element(t) for t in ("w:sdt", "w:sdtPr", "w:docPartObj", "w:sdtContent"))
        part.extend((element("w:docPartGallery", val="Table of Contents"), element("w:docPartUnique")))
        props.append(part)
        inside.extend(body[before - 1:-1])
        box.extend((props, inside))
        body[-1].addprevious(box)

    @staticmethod
    def anchor(node: str) -> str:
        return "_Toc_" + node.replace("-", "_")

    # ---- 輸出 ----

    def book(self) -> bytes:
        self.cover()
        self.contents()
        self.layout(section := self.doc.add_section(WD_SECTION.NEW_PAGE))
        section._sectPr.append(element("w:pgNumType", start=1))
        # pgNumType 必須在 cols 之前
        cols = section._sectPr.find(qn("w:cols"))
        if cols is not None:
            cols.addprevious(section._sectPr[-1])
        section.footer.is_linked_to_previous = False
        foot = section.footer.paragraphs[0]
        foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.field(foot._p, "PAGE", "1")
        for part in self.volume.sections:
            if part.depth:
                p = self.doc.add_paragraph(part.title, style=f"Heading {min(part.depth, 6)}")
                self.bookmark(p, self.anchor(part.id))
            for e in part.entries:
                self.entry(e)
        return self.save(self.volume.name)

    def preface(self) -> bytes:
        """範本的序言是另一個檔案，A4、章名置中。"""
        section = self.doc.sections[0]
        section.page_width, section.page_height = Pt(595.3), Pt(841.9)
        p = self.doc.add_paragraph(self.volume.preface["title"], style="Heading 1")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.runs[0].font.size = Pt(22)
        for row in self.volume.preface["paragraphs"]:
            self.text(row, tight=True)
        return self.save(f"{self.volume.title} {self.volume.preface['title']}")

    def pending(self) -> bytes:
        """未校對清單。"""
        words = self.volume.words
        section = self.doc.sections[0]
        section.page_width, section.page_height = Inches(11), Inches(8.5)
        section.left_margin = section.right_margin = Inches(0.8)
        self.doc.add_paragraph(f"{self.volume.name}：{words['list']}", style="Heading 1")
        rows = [(s.title, e) for s in self.volume.sections for e in s.entries if e.mark is not None]
        self.doc.add_paragraph(words["list_note"].format(n=len(rows)) if rows else words["list_none"])
        if rows:
            widths = (700, 2700, 2500, 2700, 3300, 1636)
            table = element("w:tbl")
            props = element("w:tblPr")
            props.append(element("w:tblStyle", val=self.doc.styles["Table Grid"].style_id))
            props.append(element("w:tblW", w=sum(widths), type="dxa"))
            props.append(element("w:tblLayout", type="fixed"))
            table.append(props)
            grid = element("w:tblGrid")
            grid.extend(element("w:gridCol", w=w) for w in widths)
            table.append(grid)
            head = [words[k] for k in ("number", "section", "asker", "status", "excerpt", "id")]
            self.row(table, head, widths, True)
            for title, e in rows:
                self.row(table, [str(e.mark), title, " ".join(x for x in (e.who, e.date) if x), self.volume.ui[e.badge],
                                 "".join(e.q)[:40], e.id.removeprefix("question-")], widths)
            self.doc.element.body.find(qn("w:sectPr")).addprevious(table)
            self.doc.add_paragraph()
        return self.save(f"{self.volume.name} {words['list']}")

    @staticmethod
    def row(table, cells: list[str], widths: tuple, head: bool = False) -> None:
        tr = element("w:tr")
        props = element("w:trPr")
        props.append(element("w:cantSplit"))
        if head:
            props.append(element("w:tblHeader"))
        tr.append(props)
        for text, width in zip(cells, widths):
            tc, p, r, t = element("w:tc"), element("w:p"), element("w:r"), element("w:t")
            size = element("w:tcPr")
            size.append(element("w:tcW", w=width, type="dxa"))
            space = element("w:pPr")
            space.append(element("w:spacing", after=0))
            if head:
                bold = element("w:rPr")
                bold.append(element("w:b"))
                r.append(bold)
            t.text = text
            t.set(qn("xml:space"), "preserve")
            r.append(t)
            p.extend((space, r))
            tc.extend((size, p))
            tr.append(tc)
        table.append(tr)

    def save(self, title: str) -> bytes:
        props = self.doc.core_properties
        props.title, props.author, props.comments = f"{self.volume.words['book']} {title}", "Taiguanglin", ""
        props.last_modified_by, props.language = "", self.font["lang"]
        props.created = props.modified = datetime.fromisoformat(self.date)
        buffer = io.BytesIO()
        self.doc.save(buffer)
        with zipfile.ZipFile(buffer) as z:
            return content.pack([(n, z.read(n)) for n in z.namelist()])
