"""匯出：以虛構的小型資料驗證未校對標示、匿名、分冊、簡繁與收錄範圍。全部資料的往返比對在 `export/roundtrip.py`。"""
import base64
import copy
import io
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

import docx
import pytest
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "export"), str(ROOT / "tests/fixtures")]
import content  # noqa: E402
import epub  # noqa: E402
import epub_check  # noqa: E402
import export  # noqa: E402
import pdf  # noqa: E402
import roundtrip  # noqa: E402
import site_data  # noqa: E402
import word  # noqa: E402

DATE = "2026-01-02"
SECRET = site_data.SECRET
BYLINE = "晓明居士"
NAMES = (SECRET, "張曉明", "張晓明", "章小名", BYLINE, "曉明居士")
WEBP = base64.b64decode("UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==")
SPLIT = {"t-one": [{"title": "上", "nodes": ["t-one-a"]}, {"title": "下", "nodes": ["t-one-b"]}]}
qid = site_data.qid
needs_png = pytest.mark.skipif(not (shutil.which("dwebp") or shutil.which("sips")), reason="沒有 dwebp 或 sips")
pytestmark = needs_png


def segments() -> list[dict]:
    rows = copy.deepcopy(site_data.SEGMENTS)
    image = {"file": "x.webp", "place": "q", "width": 10, "height": 10, "alt": f"{SECRET}的圖 <1>"}
    rows[0]["images"] = [image, {**image, "place": "a", "alt": ""}]
    rows += [
        site_data.seg(7, SECRET, "口语", "口语", status="reviewed", anonymous=True, new="t-one-b",
                      book=(f"我是{SECRET}，想问打坐。", f"{SECRET}，章小名，{BYLINE}，你要多打坐。\n第二段\x00。")),
        site_data.seg(8, "己同学", "口语", "口语", status="reviewed", new="t-one-b",
                      book=("与上一位相同的问题。", "跟刚才張曉明一样。")),
        site_data.seg(9, "庚同学", "不收入书稿的提问", "不收入书稿的回答", new="t-one-b"),
        site_data.seg(10, "辛同学", "口语", "口语", status="reviewed", new="t-one-b", book=("", "只有师父的话。")),
    ]
    rows[6]["book"]["byline"] = {"name": BYLINE, "date": "2025-01-03"}
    rows[9]["book"]["byline"] = {"name": "", "date": None}
    rows[8]["publish"]["in_book"] = False
    return rows


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    root = site_data.write(tmp_path_factory.mktemp("export") / "data", segments())
    (root / "images/x.webp").write_bytes(WEBP)
    return root


@pytest.fixture(scope="module")
def book(data):
    return content.Book(data, {})


@pytest.fixture(scope="module")
def made(book, tmp_path_factory):
    """{檔名: 可搜尋的全部文字}，涵蓋 Word、EPUB 與 PDF 用的 HTML。"""
    out = tmp_path_factory.mktemp("out")
    runner = export.Exporter(book, out, DATE, say=lambda _: None)
    for lang in "st":
        for kind in ("word", "epub"):
            runner.run(kind, "t-one", lang)
        for volume in book.volumes("t-one", lang, True):
            runner.put("html", volume.name, volume, "html", pdf.html(volume, DATE).encode(), "")
    return {p.relative_to(out).as_posix(): (p, everything(p)) for p in runner.made}


def everything(path: Path) -> str:
    """檔案內所有文字，包含屬性、文件資訊與檔名。"""
    if path.suffix == ".html":
        return path.name + path.read_text(encoding="utf-8")
    with zipfile.ZipFile(path) as z:
        parts = [z.read(n).decode("utf-8") for n in z.namelist() if n.endswith((".xml", ".rels", ".xhtml", ".opf", ".ncx"))]
        # Word 會把一句話拆成多個 run，去掉標記後再找一次
        return "\n".join([path.name, *z.namelist(), *parts, *(re.sub(r"<[^>]+>", "", p) for p in parts)])


def paragraphs(raw: bytes) -> list:
    return docx.Document(io.BytesIO(raw)).paragraphs


def one(book, lang="s", reviewed_only=False) -> content.Volume:
    (volume,) = book.volumes("t-one", lang, reviewed_only)
    return volume


def shaded(p) -> bool:
    return p._p.find(f"{qn('w:pPr')}/{qn('w:shd')}") is not None


# ---- Word ----

def test_word_follows_the_template(book):
    rows = paragraphs(word.Writer(one(book), DATE).book())
    texts = [p.text for p in rows]
    assert [(p.style.name, p.text) for p in rows if p.style.name.startswith("Heading")] == \
        [("Heading 1", "第01章 打坐里面的事"), ("Heading 1", "第02章 读诵")]
    at = texts.index(f"甲{site_data.EVIL}：双盘时腿疼怎么办？{site_data.EVIL}（2025-01-01）")
    answer = texts.index("Taiguanglin：疼的时候忍一忍，业力消了就好。")
    assert at < answer and texts[answer + 1] == "第二段话。"
    assert all(r.bold for r in rows[answer].runs + rows[answer + 1].runs) and not rows[at].runs[0].bold
    assert texts.count(word.RULE) == len(one(book).entries) == 7


def test_byline_from_the_template_wins(book):
    texts = [p.text for p in paragraphs(word.Writer(one(book), DATE).book())]
    assert texts[texts.index("Taiguanglin：只有师父的话。") - 1] == word.RULE
    assert "匿名：我是匿名，想问打坐。（2025-01-03）" in texts


def test_images_are_beside_their_text(book):
    raw = word.Writer(one(book), DATE).book()
    rows = [bool(p._p.findall(".//" + qn("w:drawing"))) for p in paragraphs(raw)]
    texts = [p.text for p in paragraphs(raw)]
    first = texts.index("第二段话。")
    assert [i for i, x in enumerate(rows) if x] == [first - 2, first + 1]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert [n for n in z.namelist() if n.startswith("word/media/")] == ["word/media/image1.png"]


def test_unreviewed_is_marked_and_listed(book):
    volume = one(book)
    rows = paragraphs(word.Writer(volume, DATE).book())
    marks = [p.text for p in rows if p.text.startswith("【")]
    assert marks == ["【未校对 1】书稿", "【未校对 2】口语稿．书稿整理中", "【未校对 3】口语稿．书稿整理中"]
    for e in volume.entries:
        for text in volume.question(e) + volume.answer(e):
            assert {shaded(p) for p in rows if p.text == text} == {e.mark is not None}, text
    listing = docx.Document(io.BytesIO(word.Writer(volume, DATE).pending()))
    cells = [[c.text for c in r.cells] for r in listing.tables[0].rows]
    assert [(r[0], "question-" + r[5]) for r in cells[1:]] == [("1", qid(2)), ("2", qid(3)), ("3", qid(4))]
    assert cells[3][2] == "匿名 2025-01-01" and "共 3 段" in listing.paragraphs[1].text


def test_word_list_when_everything_is_reviewed(book):
    volume = one(book, reviewed_only=True)
    listing = docx.Document(io.BytesIO(word.Writer(volume, DATE).pending()))
    assert not listing.tables and listing.paragraphs[1].text == "这一册的段落都已校对。"


def test_withheld_draft_and_excluded_segment_are_nowhere(made):
    for name, (_, text) in made.items():
        for hidden in (site_data.WITHHELD, "未通過檢查的整理稿", "不收入书稿的", "不收入書稿的"):
            assert hidden not in text, name


# ---- 匿名 ----

def test_anonymous_name_is_nowhere(made):
    assert {Path(n).suffix for n in made} == {".docx", ".epub", ".html"} and len(made) == 10
    for name, (_, text) in made.items():
        for secret in NAMES:
            assert secret not in text, (name, secret)
    assert "匿名，匿名，匿名，你要多打坐。" in made["word/第一篇_简体.docx"][1]
    assert "跟剛才匿名一樣。" in made["epub/第一篇_繁體.epub"][1]


def test_leak_stops_the_export(book):
    volume = one(book)
    volume.entries[0].a.append(f"谢谢{SECRET}")
    with pytest.raises(SystemExit) as stop:
        book.stop_leaks(volume)
    assert qid(1) in str(stop.value) and SECRET not in str(stop.value)


# ---- 分冊 ----

def test_volumes(data, book):
    split = content.Book(data, SPLIT)
    first, second = split.volumes("t-one", "t", False)
    assert (first.name, second.name) == ("第一篇（上）", "第一篇（下）")
    assert [e.id for e in first.entries + second.entries] == [e.id for e in one(book, "t").entries]
    assert [s.title for s in second.sections] == ["第02章 讀誦"]
    assert first.preface and not second.preface
    assert [e.mark for e in second.entries if e.mark] == [1, 2]
    assert split.toc.titles == book.toc.titles


def test_books_keep_the_arranged_order_and_the_site_goes_by_date(tmp_path):
    rows = segments()
    rows[0]["toc"]["new_order"], rows[1]["toc"]["new_order"] = 2, 1
    root = site_data.write(tmp_path, rows)
    (root / "images/x.webp").write_bytes(WEBP)
    made = content.Book(root, {})
    assert [s.id for s in made.toc.by_node["t-one-a"]] == [qid(1), qid(2)]
    assert [s.id for s in made.segs("t-one-a")] == [qid(2), qid(1)]


@pytest.mark.parametrize("config, why", [
    ({"t-none": []}, "不存在的篇"),
    ({"t-one": [{"title": "上", "nodes": ["t-two"]}]}, "不在"),
    ({"t-one": [{"title": "上", "nodes": ["t-one-a"]}, {"title": "下", "nodes": ["t-one-a"]}]}, "重複"),
    ({"t-one": [{"title": "上", "nodes": ["t-one-a"]}]}, "沒有涵蓋")])
def test_bad_volume_settings_are_refused(data, config, why):
    with pytest.raises(SystemExit, match=why):
        content.Book(data, config)


def test_preface_of_a_removed_part_stops_the_export(data, tmp_path):
    root = shutil.copytree(data, tmp_path / "data")
    front = root / "book/front_matter/one.json"
    front.write_text(front.read_text(encoding="utf-8").replace("t-one", "t-gone"), encoding="utf-8")
    with pytest.raises(SystemExit, match="t-gone"):
        content.Book(root, {})


def test_part_without_segments_is_skipped(book, tmp_path):
    said = []
    export.Exporter(book, tmp_path, DATE, say=said.append).run("word", "t-two", "s")
    assert book.volumes("t-two", "s", False) == [] and "略過" in said[0] and not list(tmp_path.rglob("*.*"))


def test_old_files_are_removed_only_for_the_same_part(book, tmp_path):
    for name in ("第一篇（上）_简体.docx", "第一篇（上）_繁體.docx", "第二篇_简体.docx"):
        (tmp_path / "word").mkdir(exist_ok=True)
        (tmp_path / "word" / name).write_bytes(b"")
    export.Exporter(book, tmp_path, DATE, say=lambda _: None).run("word", "t-one", "s")
    left = {p.name for p in (tmp_path / "word").iterdir()}
    assert "第一篇（上）_简体.docx" not in left and {"第一篇（上）_繁體.docx", "第二篇_简体.docx"} <= left


# ---- 簡繁 ----

def test_traditional_uses_the_overrides(book):
    texts = [p.text for p in paragraphs(word.Writer(one(book, "t"), DATE).book())]
    assert "Taiguanglin：痛的時候忍一忍，業力消了就好。" in texts and "第01章 打坐裡面的事" in texts
    assert "乙同学：怎樣念佛才好？（2025-01-01）" in texts   # 暱稱不轉換


# ---- EPUB 與 PDF ----

def test_reader_files_have_only_reviewed_segments(book, made):
    want = [qid(n) for n in (1, 7, 8, 10)]
    assert [e.id for e in one(book, reviewed_only=True).entries] == want
    for name in ("epub/第一篇_简体.epub", "epub/第一篇_繁體.epub", "html/第一篇_简体.html", "html/第一篇_繁體.html"):
        text = made[name][1]
        assert list(dict.fromkeys(re.findall(r'<section class="seg" id="([^"]+)"', text))) == want, name
        assert DATE in text and "未校" not in text, name


def test_epub_structure(made):
    for name in ("epub/第一篇_简体.epub", "epub/第一篇_繁體.epub"):
        assert epub_check.check(made[name][0]) == []


def rewrite(source: Path, target: Path, change) -> Path:
    with zipfile.ZipFile(source) as z:
        files = {n: z.read(n) for n in z.namelist()}
    change(files)
    target.write_bytes(content.pack(list(files.items()), ("mimetype",)))
    return target


@pytest.mark.parametrize("change, why", [
    (lambda f: f.update({"mimetype": f.pop("mimetype")}), "mimetype"),
    (lambda f: f.pop("OEBPS/img/x.png"), "不存在"),
    (lambda f: f.update({"OEBPS/more.xhtml": b"<x/>"}), "不在 manifest"),
    (lambda f: f.update({"OEBPS/s001.xhtml": f["OEBPS/s001.xhtml"].replace(b"</p>", b"", 1)}), "格式正確"),
    (lambda f: f.update({"OEBPS/nav.xhtml": f["OEBPS/nav.xhtml"].replace(b"#t-one-b", b"#t-gone")}), "找不到位置")])
def test_epub_check_finds_damage(made, tmp_path, change, why):
    broken = rewrite(made["epub/第一篇_简体.epub"][0], tmp_path / "x.epub", change)
    assert any(why in p for p in epub_check.check(broken))


def test_text_is_never_markup(made):
    text = made["html/第一篇_简体.html"][1]
    assert "<script" not in text and "<img src=x" not in text and "&lt;script&gt;" in text


@pytest.mark.parametrize("levels", [[1, 1], [1, 2, 3, 1], [1, 3, 2], [2, 1]])
def test_nested_contents_are_well_formed(levels):
    from lxml import etree
    rows = [(level, f"節{i}", f"a.xhtml#{i}") for i, level in enumerate(levels)]
    links = [a.get("href") for a in etree.fromstring(epub.tree(rows)).iter("a")]
    points = [c.get("src") for c in etree.fromstring(epub.ncx("x", "x", rows).encode()).iter("{*}content")]
    assert links == points == [r[2] for r in rows]


@pytest.mark.skipif(not pdf.CHROME.exists(), reason="沒有 Chrome")
def test_pdf(book, tmp_path):
    import pymupdf
    export.Exporter(book, tmp_path, DATE, say=lambda _: None).run("pdf", "t-one", "s")
    with pymupdf.open(tmp_path / "pdf/第一篇_简体.pdf") as doc:
        text = re.sub(r"\s", "", "".join(p.get_text() for p in doc) + json.dumps(doc.metadata, ensure_ascii=False))
        assert "业力消了就好" in text and DATE in text and "內心清净" not in text and "内心清净" not in text
        assert not [n for n in NAMES if n in text]
        assert [t for _, t, _ in doc.get_toc()][-2:] == ["第01章 打坐里面的事", "第02章 读诵"]


@pytest.mark.parametrize("size, code, good", [(None, 1, True), (5, 0, False), (0, 0, False)])
def test_pdf_is_judged_by_the_file_not_the_exit_code(tmp_path, size, code, good):
    """Chrome 寫完後才逾時（結束碼 1）仍算成功；檔案不完整則不算。"""
    import pymupdf
    ready = tmp_path / "ready.pdf"
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(ready)
    chrome = tmp_path / "chrome"
    chrome.write_text("#!/bin/sh\nfor a in \"$@\"; do case $a in --print-to-pdf=*) t=${a#--print-to-pdf=};; esac; done\n"
                      f"cp '{ready}' \"$t\"\necho '{ready.stat().st_size if size is None else size} bytes written to file x' >&2\nexit {code}\n")
    chrome.chmod(0o755)
    target = tmp_path / "x.pdf"
    if good:
        assert pdf.convert(ready, target, chrome) == 1
    else:
        with pytest.raises(SystemExit):
            pdf.convert(ready, target, chrome)
        assert not target.exists()


# ---- 其他 ----

def test_same_input_gives_the_same_bytes(data, book):
    again = content.Book(data, {})
    for build in (lambda b: word.Writer(one(b), DATE).book(), lambda b: epub.build(one(b, reviewed_only=True), DATE)):
        assert build(book) == build(again)


def test_control_characters_are_removed_and_reported(book):
    assert "第二段。" in one(book).entries[4].a and qid(7) in book.illegal


# ---- 往返比對 ----

@pytest.fixture(scope="module")
def trip(book):
    volume = one(book, reviewed_only=True)
    sources = {k: copy.deepcopy(v) for k, v in book.site.sources.items()}
    for s in sources.values():
        s["book"]["origin"] = "template"
    return volume, word.Writer(volume, DATE).book(), sources


def edited(raw: bytes, change) -> io.BytesIO:
    doc = docx.Document(io.BytesIO(raw))
    change(doc)
    out = io.BytesIO()
    doc.save(out)
    out.seek(0)
    return out


def find(doc, text: str):
    return next(p for p in doc.paragraphs if p.text == text)


def swap(doc) -> None:
    a, b = find(doc, "第二段话。"), find(doc, "Taiguanglin：只有师父的话。")
    b._p.addnext(a._p)


@pytest.mark.parametrize("change, same", [
    (lambda d: None, True),
    (lambda d: setattr(find(d, "第二段话。").runs[0], "text", "第二段话"), False),
    (lambda d: find(d, "第二段话。")._p.getparent().remove(find(d, "第二段话。")._p), False),
    (lambda d: setattr(find(d, "第02章 读诵"), "style", "Heading 2"), False),
    (swap, False)], ids=["same", "one character", "missing", "style", "order"])
def test_round_trip_reports_every_difference(trip, change, same):
    _, raw, sources = trip
    assert roundtrip.compare(io.BytesIO(raw), edited(raw, change), sources) is same


def test_round_trip_allows_only_added_segments_and_edits(trip, book):
    _, raw, sources = trip
    more = word.Writer(one(book), DATE).book()
    assert roundtrip.compare(io.BytesIO(raw), io.BytesIO(more), sources) is False
    added = copy.deepcopy(sources)
    for n in (2, 3, 4):
        added[qid(n)]["book"]["origin"] = "ai"
    assert roundtrip.compare(io.BytesIO(raw), io.BytesIO(more), added) is True

    change = edited(raw, lambda d: setattr(find(d, "第二段话。").runs[0], "text", "改过的第二段。"))
    touched = copy.deepcopy(sources)
    touched[qid(1)]["book"]["reviewed_at"] = "2026-01-01"
    assert roundtrip.compare(io.BytesIO(raw), change, touched) is True
