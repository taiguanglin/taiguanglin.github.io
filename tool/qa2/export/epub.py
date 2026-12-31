"""EPUB 3，自行打包，不依賴其他套件。內文片段由 `pdf.py` 共用。"""
from __future__ import annotations

import uuid
from html import escape

import content

STYLE = """body { line-height: 1.8; margin: 0 4%; }
h1, h2, h3, h4, h5, h6 { line-height: 1.4; font-weight: bold; }
h1 { font-size: 1.5em; margin: 1.5em 0 .8em; }
h2 { font-size: 1.3em; margin: 1.3em 0 .7em; }
h3, h4, h5, h6 { font-size: 1.1em; margin: 1.2em 0 .6em; }
p { margin: 0 0 .5em; text-indent: 2em; }
.seg { margin: 0 0 1.2em; padding: 0 0 1em; border-bottom: 1px solid #999; }
.q { margin-bottom: .8em; }
.q p { color: #444; }
.a b { font-weight: bold; }
.fig { text-align: center; text-indent: 0; }
.fig img { max-width: 100%; max-height: 90vh; }
.title { text-align: center; margin-top: 25%; }
.title p { text-indent: 0; }
nav ol { list-style: none; padding-left: 1.2em; }
"""
CONTAINER = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""


def esc(text: str) -> str:
    return escape(text.strip(), quote=False)


def figures(rows: list[dict], source) -> str:
    return "".join(f'<p class="fig"><img src="{source(i["file"])}" alt="{escape(i["alt"])}"/></p>\n' for i in rows)


def entry(volume: content.Volume, e: content.Entry, source) -> str:
    q = "".join(f"<p>{esc(t)}</p>\n" for t in volume.question(e))
    a = "".join(f"<p>{esc(t)}</p>\n" for t in volume.answer(e))
    who = volume.ui["answerer"] + volume.ui["colon"]
    a = a.replace(f"<p>{who}", f"<p><b>{who}</b>", 1)
    return (f'<section class="seg" id="{e.id}">\n<div class="q">\n{q}{figures(e.q_images, source)}</div>\n'
            f'<div class="a">\n{a}{figures(e.a_images, source)}</div>\n</section>\n')


def section(volume: content.Volume, s: content.Section, source) -> str:
    level = min(max(s.depth, 1), 6)
    head = f'<h{level} id="{s.id}">{esc(s.title)}</h{level}>\n'
    return head + "".join(entry(volume, e, source) for e in s.entries)


def title_page(volume: content.Volume, date: str) -> str:
    words = volume.words
    return (f'<div class="title">\n<h1>{esc(words["book"])}</h1>\n<h2>{esc(volume.name)}</h2>\n<p>Taiguanglin</p>\n'
            f'<p>{words["only_reviewed"].format(n=len(volume.entries))}</p>\n<p>{words["made_on"].format(date=date)}</p>\n</div>\n')


def preface(volume: content.Volume) -> str:
    body = "".join(f"<p>{esc(p)}</p>\n" for p in volume.preface["paragraphs"])
    return f'<h1 id="preface">{esc(volume.preface["title"])}</h1>\n{body}'


def tree(rows: list[tuple[int, str, str]]) -> str:
    """[(層級, 標題, 連結)] → 巢狀清單。層級最多一次加深一層。"""
    out, depth = "", 0
    for level, title, href in rows:
        level = min(level, depth + 1)
        if level > depth:
            out += "<ol>\n"
        else:
            out += "</li>\n" + "</ol>\n</li>\n" * (depth - level)
        out += f'<li><a href="{href}">{esc(title)}</a>'
        depth = level
    return out + "</li>\n</ol>\n" + "</li>\n</ol>\n" * (depth - 1)


def outline(volume: content.Volume, at: dict[str, str]) -> list[tuple[int, str, str]]:
    rows = [(1, volume.preface["title"], at["preface"])] if volume.preface else []
    return rows + [(max(s.depth, 1), s.title, at[s.id]) for s in volume.sections]


def build(volume: content.Volume, date: str) -> bytes:
    code = content.LANG_CODE[volume.lang]
    words = volume.words
    name = f'{words["book"]} {volume.name}'
    book_id = uuid.uuid5(uuid.NAMESPACE_URL, f"https://taiguanglin.info/qa2/export/{volume.part}/{volume.sub}/{volume.lang}")

    def page(title: str, body: str, kind: str = "") -> str:
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n'
                f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{code}" xml:lang="{code}">\n'
                f'<head>\n<title>{esc(title)}</title>\n<link rel="stylesheet" type="text/css" href="style.css"/>\n</head>\n'
                f"<body{kind}>\n{body}</body>\n</html>\n")

    docs = {"title.xhtml": page(name, title_page(volume, date))}
    at: dict[str, str] = {}
    if volume.preface:
        docs["preface.xhtml"] = page(volume.preface["title"], preface(volume))
        at["preface"] = "preface.xhtml"
    # 只有標題的上層章節與第一個有內容的節放在同一檔
    waiting, count = [], 0
    for s in volume.sections:
        waiting.append(s)
        at[s.id] = f"s{count + 1:03d}.xhtml#{s.id}"
        if s.entries:
            count += 1
            docs[f"s{count:03d}.xhtml"] = page(s.title, "".join(section(volume, x, lambda f: f"img/{f[:-5]}.png") for x in waiting))
            waiting = []

    rows = outline(volume, at)
    nav = page(words["toc"], f'<nav epub:type="toc" id="toc">\n<h1>{words["toc"]}</h1>\n{tree(rows)}</nav>\n')
    images = sorted({i["file"] for e in volume.entries for i in e.q_images + e.a_images})
    files = {**{k: v.encode() for k, v in docs.items()}, "nav.xhtml": nav.encode(), "toc.ncx": ncx(name, book_id, rows).encode(),
             "style.css": STYLE.encode(), **{f"img/{f[:-5]}.png": content.png(volume.images / f) for f in images}}

    kinds = {"xhtml": "application/xhtml+xml", "ncx": "application/x-dtbncx+xml", "css": "text/css", "png": "image/png"}
    ids = {f: "f-" + f.replace("/", "-").replace(".", "-") for f in files}
    manifest = "".join(f'<item id="{ids[f]}" href="{f}" media-type="{kinds[f.rsplit(".", 1)[1]]}"'
                       + (' properties="nav"' if f == "nav.xhtml" else "") + "/>\n" for f in files)
    order = ["title.xhtml", "nav.xhtml", *(f for f in docs if f != "title.xhtml")]
    opf = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id" xml:lang="{code}">\n'
           '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
           f'<dc:identifier id="book-id">urn:uuid:{book_id}</dc:identifier>\n<dc:title>{esc(name)}</dc:title>\n'
           f'<dc:language>{code}</dc:language>\n<dc:creator>Taiguanglin</dc:creator>\n<dc:date>{date}</dc:date>\n'
           f'<meta property="dcterms:modified">{date}T00:00:00Z</meta>\n</metadata>\n<manifest>\n{manifest}</manifest>\n'
           f'<spine toc="{ids["toc.ncx"]}">\n' + "".join(f'<itemref idref="{ids[f]}"/>\n' for f in order) + "</spine>\n</package>\n")
    return content.pack([("mimetype", b"application/epub+zip"), ("META-INF/container.xml", CONTAINER.encode()),
                         ("OEBPS/content.opf", opf.encode()), *((f"OEBPS/{f}", raw) for f, raw in files.items())],
                        stored=("mimetype",))


def ncx(name: str, book_id, rows: list[tuple[int, str, str]]) -> str:
    """EPUB 2 的目錄，給不認得 nav 的舊閱讀器。"""
    out, depth = "", 0
    for i, (level, title, href) in enumerate(rows, 1):
        level = min(level, depth + 1)
        out += "</navPoint>\n" * (depth - level + 1)
        out += (f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{esc(title)}</text></navLabel>'
                f'<content src="{href}"/>\n')
        depth = level
    out += "</navPoint>\n" * depth
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
            f'<head><meta name="dtb:uid" content="urn:uuid:{book_id}"/></head>\n'
            f'<docTitle><text>{esc(name)}</text></docTitle>\n<navMap>\n{out}</navMap>\n</ncx>\n')
