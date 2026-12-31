"""EPUB 結構檢查。涵蓋打包、OPF、目錄、XHTML 格式與連結，但**不能取代 epubcheck**。

用法：$PY tool/qa2/export/epub_check.py FILE.epub …
"""
from __future__ import annotations

import posixpath
import re
import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote

from lxml import etree

XHTML = "{http://www.w3.org/1999/xhtml}"
OPF = "{http://www.idpf.org/2007/opf}"
DC = "{http://purl.org/dc/elements/1.1/}"
NCX = "{http://www.daisy.org/z3986/2005/ncx/}"
TYPE = "{http://www.idpf.org/2007/ops}type"
KINDS = {".xhtml": "application/xhtml+xml", ".ncx": "application/x-dtbncx+xml", ".css": "text/css", ".png": "image/png"}
TAGS = {"html", "head", "title", "link", "body", "h1", "h2", "h3", "h4", "h5", "h6", "p", "b", "div", "section", "img",
        "nav", "ol", "li", "a"}


def check(path: Path) -> list[str]:
    """回傳問題清單，沒有問題則為空。"""
    bad: list[str] = []
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if z.testzip():
            return ["壓縮檔損壞"]
        files = {n: z.read(n) for n in names}
    if len(set(names)) != len(names):
        bad.append("壓縮檔內有重複的檔名")
    first = infos[0]
    if first.filename != "mimetype" or first.compress_type != zipfile.ZIP_STORED or first.extra or \
            files.get("mimetype") != b"application/epub+zip":
        bad.append("mimetype 必須是第一個檔案、不壓縮、沒有額外欄位，且內容正確")

    def parse(name: str):
        if name not in files:
            bad.append(f"缺少 {name}")
            return None
        try:
            return etree.fromstring(files[name], etree.XMLParser(resolve_entities=False, no_network=True))
        except etree.XMLSyntaxError as error:
            bad.append(f"{name} 不是格式正確的 XML：{error}")
            return None

    container = parse("META-INF/container.xml")
    root = None if container is None else container.find(".//{*}rootfile")
    if root is None:
        return bad + ["container.xml 沒有 rootfile"]
    opf_name = root.get("full-path")
    opf = parse(opf_name)
    if opf is None:
        return bad
    base = posixpath.dirname(opf_name)

    # ---- OPF ----
    ident = opf.find(f".//{DC}identifier[@id='{opf.get('unique-identifier')}']")
    if ident is None or not ident.text:
        bad.append("OPF 沒有 unique-identifier 指到的識別碼")
    for tag in ("title", "language"):
        if not (opf.findtext(f".//{DC}{tag}") or "").strip():
            bad.append(f"OPF 缺少 dc:{tag}")
    stamp = [m.text for m in opf.iter(OPF + "meta") if m.get("property") == "dcterms:modified"]
    if len(stamp) != 1 or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", stamp[0] or ""):
        bad.append("dcterms:modified 必須恰好一個且格式正確")
    items = list(opf.find(OPF + "manifest"))
    by_id = {i.get("id"): posixpath.join(base, i.get("href")) for i in items}
    listed = list(by_id.values())
    if len(by_id) != len(items) or len(set(listed)) != len(items):
        bad.append("manifest 有重複的 id 或 href")
    extra = set(names) - set(listed) - {"mimetype", "META-INF/container.xml", opf_name}
    bad += [f"檔案不在 manifest：{n}" for n in sorted(extra)] + [f"manifest 的檔案不存在：{n}" for n in listed if n not in files]
    for item in items:
        kind = KINDS.get(posixpath.splitext(item.get("href"))[1])
        if item.get("media-type") != kind:
            bad.append(f"media-type 不符：{item.get('href')}")
    spine = opf.find(OPF + "spine")
    order = [by_id.get(i.get("idref")) for i in spine]
    if None in order or len(set(order)) != len(order):
        bad.append("spine 有不存在或重複的項目")
    pages = [n for n in listed if n.endswith(".xhtml")]
    bad += [f"頁面不在 spine：{n}" for n in pages if n not in order]
    navs = [by_id[i.get("id")] for i in items if "nav" in (i.get("properties") or "").split()]
    if len(navs) != 1:
        bad.append("必須恰好一個 nav")
    ncx_name = by_id.get(spine.get("toc"))
    if ncx_name is None:
        bad.append("spine 的 toc 沒有指到 ncx")

    # ---- 頁面 ----
    trees, anchors = {}, {}
    for name in (n for n in pages if n in files):
        tree = parse(name)
        if tree is None:
            continue
        trees[name] = tree
        ids = [e.get("id") for e in tree.iter() if e.get("id")]
        anchors[name] = set(ids)
        if len(ids) != len(set(ids)):
            bad.append(f"{name} 有重複的 id")
        if tree.tag != XHTML + "html" or not (tree.findtext(f".//{XHTML}title") or "").strip():
            bad.append(f"{name} 根元素或 title 不正確")
        odd = {str(e.tag) for e in tree.iter() if not isinstance(e.tag, str) or e.tag.removeprefix(XHTML) not in TAGS}
        if odd:
            bad.append(f"{name} 有預期外的元素：{sorted(odd)}")
        for p in tree.iter(XHTML + "p"):
            if any(c.tag not in (XHTML + "b", XHTML + "img", XHTML + "a") for c in p):
                bad.append(f"{name} 的 p 內有區塊元素")
                break
        for box in tree.iter(XHTML + "ol"):
            if not len(box) or any(c.tag != XHTML + "li" for c in box):
                bad.append(f"{name} 的 ol 是空的或含有 li 以外的元素")
                break

    def target(owner: str, link: str) -> None:
        if re.match(r"[a-z][a-z0-9+.-]*:", link, re.I):
            bad.append(f"{owner} 引用外部資源")
            return
        file, _, part = unquote(link).partition("#")
        file = posixpath.normpath(posixpath.join(posixpath.dirname(owner), file)) if file else owner
        if file not in listed or file not in files:
            bad.append(f"{owner} 的連結找不到檔案：{link}")
        elif part and part not in anchors.get(file, set()):
            bad.append(f"{owner} 的連結找不到位置：{link}")

    for name, tree in trees.items():
        for e in tree.iter():
            for key in ("href", "src"):
                if e.get(key):
                    target(name, e.get(key))
            if e.tag == XHTML + "img" and e.get("alt") is None:
                bad.append(f"{name} 的圖片沒有 alt")
    for name in listed:
        if name.endswith(".png") and not files.get(name, b"").startswith(b"\x89PNG\r\n\x1a\n"):
            bad.append(f"{name} 不是 PNG")

    # ---- 目錄 ----
    links = []
    if len(navs) == 1 and navs[0] in trees:
        toc = [n for n in trees[navs[0]].iter(XHTML + "nav") if n.get(TYPE) == "toc"]
        if len(toc) != 1 or toc[0].find(XHTML + "ol") is None:
            bad.append("nav 沒有唯一的 toc 清單")
        else:
            links = [a.get("href") for a in toc[0].iter(XHTML + "a")]
            at = [order.index(f) for h in links if (f := posixpath.join(posixpath.dirname(navs[0]), h.split("#")[0])) in order]
            if at != sorted(at):
                bad.append("目錄順序與 spine 不同")
    if ncx_name:
        ncx = parse(ncx_name)
        if ncx is not None:
            points = [c.get("src") for c in ncx.iter(NCX + "content")]
            if points != links:
                bad.append("ncx 與 nav 的目錄不同")
            uid = ncx.find(f".//{NCX}meta[@name='dtb:uid']")
            if uid is None or ident is None or uid.get("content") != ident.text:
                bad.append("ncx 的識別碼與 OPF 不同")
    return bad


def main() -> int:
    failed = False
    for name in sys.argv[1:]:
        problems = check(Path(name))
        failed |= bool(problems)
        print("✗" if problems else "✓", Path(name).name, *(f"\n  {p}" for p in problems))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
