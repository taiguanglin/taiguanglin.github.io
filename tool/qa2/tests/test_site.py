"""讀者網站：以小型資料驗證公開範圍、顯示規則、搜尋與播放。全部資料的驗收在 `site/accept.py`。"""
import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures"
sys.path[:0] = [str(ROOT / "site"), str(FIXTURES)]
import build  # noqa: E402
import indexer  # noqa: E402
import pages  # noqa: E402
import qtext  # noqa: E402
import site_data  # noqa: E402

CASES = json.loads((FIXTURES / "site_text_cases.json").read_text(encoding="utf-8"))
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="沒有 node")
qid = site_data.qid


def node(script: str, *args: str, given=None):
    done = subprocess.run(["node", str(FIXTURES / script), *args], input=json.dumps(given), capture_output=True,
                          text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("site")
    files, site = build.render(site_data.write(root / "data"))
    build.write(files, root / "out")
    return files, site, root / "out"


@pytest.fixture(scope="module")
def find(built):
    def run(q, lang="s", only=None):
        job = {"lang": lang, "q": q, **({"only": only} if only else {})}
        return node("site_search.mjs", given={"assets": str(built[2] / "assets"), "site": str(built[2]), "jobs": [job]})[0]
    return run


def article(html: str, n: int) -> str:
    return re.search(rf'<article class="seg" id="{qid(n)}".*?</article>', html, re.S).group(0)


def rows(files: dict, lang: str) -> dict:
    return {r["n"]: r for p, text in files.items() if p.startswith(f"data/{lang}/") for r in json.loads(text)}


# ---- 文字處理：Python 與 JavaScript ----

@pytest.mark.parametrize("case", [c for c in CASES if c["fold"] is not None], ids=lambda c: c["text"].strip()[:8] or "空")
def test_fold(case):
    assert qtext.Tables.load().fold(case["text"])[0] == case["fold"]


@needs_node
def test_javascript_text_matches_python():
    tables = qtext.Tables.load()
    got = node("site_search.mjs", given={"assets": str(ROOT / "site/assets"), "text": {
        "fold": qtext.fold_table(), "pinyin": qtext.read(qtext.TABLES / "pinyin.json"), "cases": [c["text"] for c in CASES]}})
    for case, js in zip(CASES, got):
        folded, at = tables.fold(case["text"])
        terms = qtext.pairs(folded) + qtext.sound_pairs(tables.sounds(folded))
        assert js == {"fold": folded, "back": [case["text"][i] for i in at], "terms": terms, "shards": [qtext.shard(t) for t in terms]}


def test_pack_round_trip():
    for numbers in ([], [1], [1, 2, 3], [31, 32, 63, 1055, 1056, 40000]):
        assert qtext.unpack(qtext.pack(numbers)) == numbers


def test_diff_rebuilds_the_other_text():
    for a, b in (("一二三四", "一二三四"), ("一二三四五", "一贰三四五"), ("里面的事情很多", "里的事情真的很多"), ("", "一"), ("一二", "")):
        chars = list(a)
        for at, cut, add in reversed(indexer.diff(a, b)):
            chars[at:at + cut] = add
        assert "".join(chars) == b


# ---- 公開範圍 ----

def test_withheld_draft_is_nowhere(built):
    files, site, _ = built
    assert site.report["ai_withheld"] == [qid(3)]
    trad = site.trad(site_data.WITHHELD)
    assert not [p for p, t in files.items() if isinstance(t, str) and (site_data.WITHHELD in t or trad in t)]
    assert rows(files, "s")[3]["status"] == "none"


def test_anonymous_name_is_nowhere(built):
    files, _, _ = built
    for name in (site_data.SECRET, "張曉明", "張晓明", "章小名"):
        assert not [p for p, t in files.items() if isinstance(t, str) and name in t], name
    assert rows(files, "s")[4]["text"] == ["我叫匿名，请师父开示", "匿名，你这个问题很好。匿名你要多打坐。"]
    assert "<b class=\"who\">匿名：</b>" in article(files["t-one-b.html"], 4)


@needs_node
def test_anonymous_name_is_not_searchable(find):
    assert find(site_data.SECRET)["found"] == []


def test_leak_check_stops_the_build(built):
    files, site, _ = built
    assert build.leaks(site, files) == []
    assert build.leaks(site, {**files, "x.html": site_data.SECRET}) == ["x.html"]


def test_text_is_never_html(built):
    files, _, _ = built
    for path, text in files.items():
        if path.endswith(".html"):
            assert "<script>alert" not in text and "<img src=x" not in text, path
            want = 2 + ("ld+json" in text) + path.startswith("index")      # 首頁多一個還原目錄展開狀態的
            assert len(re.findall("<script", text)) == len(re.findall("</script>", text)) == want, path


def test_every_segment_is_reachable(built):
    files, site, _ = built
    listed = {n for _, runs, *_ in json.loads(files["data/sessions.json"]) for at, size in runs for n in range(at, at + size)}
    assert listed == {s.n for s in site.segs} == set(rows(files, "s")) == set(rows(files, "t"))
    assert site.report["no_new_toc"] == [qid(5), qid(6)] and site.report["no_toc_at_all"] == [qid(6)]


# ---- 顯示 ----

@pytest.mark.parametrize("status, book", [
    ("reviewed", ("book", "badge_book")), ("ai", ("book", "badge_ai")), ("none", ("verbatim", "badge_wait"))])
def test_status_table(status, book):
    assert pages.pick(status) == pages.pick(status, "book") == pages.pick(status, "auto") == book
    assert pages.pick(status, "verbatim") == ("verbatim", "badge_verbatim")


def test_pwa_install_support(built):
    files, _, _ = built
    for path in ("index.html", "index_trad.html", "t-one-a.html", "view.html", "search.html"):
        assert '<link rel="manifest" href="/manifest.webmanifest">' in files[path], path
    app = files["assets/app.js"]
    assert "navigator.serviceWorker.register('/sw.js', { scope: '/' })" in app
    assert "/^\\/qa2\\//.test(location.pathname)" in app


def test_directory_is_native_and_only_on_the_front_page(built):
    files, site, _ = built
    for path in ("index.html", "index_trad.html"):
        page = files[path]
        assert page.count("<details") == page.count("</details>") > 0 and "<details open" not in page
        keys = re.findall(r'data-key="([^"]+)"', page)
        assert sorted(keys) == sorted(n["id"] for n in site.toc["new"])
    assert [p for p, t in files.items() if p.endswith(".html") and "data-toc=" in t] == ["index.html", "index_trad.html"]


def test_preface_is_folded_on_the_front_page(built):
    files, _, _ = built
    for path, thanks in (("index.html", "感谢匿名。"), ("index_trad.html", "感謝匿名。")):
        assert f'<details class="preface"><summary>序言</summary><p>{thanks}</p><p>第二段。</p></details>' in files[path]


def test_each_segment_has_one_switch_and_there_is_no_global_one(built):
    page = built[0]["t-one-a.html"]
    assert [article(page, n).count(" flip\"") for n in (1, 2)] == [1, 1] and "切换成口语稿" in page
    assert " flip\"" not in article(built[0]["t-one-b.html"], 3) and "data-mode" not in page


def test_top_level_of_the_directory_comes_from_the_data(tmp_path):
    data = site_data.write(tmp_path)
    path = data / "toc/new.json"
    toc = json.loads(path.read_text(encoding="utf-8"))
    nodes = toc["nodes"] if isinstance(toc, dict) else toc
    top = [n for n in nodes if n["parent"] is None]
    top[0]["title"] = "改过的篇名"
    nodes.append({**top[0], "id": "t-extra", "title": "新增的一篇", "order": max(n["order"] for n in nodes) + 1})
    path.write_text(json.dumps(toc, ensure_ascii=False), encoding="utf-8")
    files, _ = build.render(data)
    assert all(x in files["index.html"] and x in files["data/new.json"] for x in ("改过的篇名", "新增的一篇"))
    assert "改過的篇名" in files["index_trad.html"]


def test_segment_meta_and_time(built):
    files, _, _ = built
    one = article(files["t-one-a.html"], 1)
    assert '</button><span class="when">2025-01-01 10:27</span>' in one
    assert one.index('<button type="button" class="play"') < one.index('<span class="when">')
    assert '（2025-01-01）' not in one and 'class="from"' not in one and 'class="file"' not in one
    assert one.index('class="acts"') > one.index('class="meta"') and one.count('class="acts"') == 1
    two = article(files["t-one-a.html"], 2)
    assert '</button><span class="when">2025-01-01</span>' in two
    assert two.index('<button type="button" class="play"') < two.index('<span class="when">')
    assert '（2025-01-01）' not in two
    assert rows(files, "s")[1]["time"] == "10:27" and rows(files, "s")[2]["time"] is None


def test_static_page_needs_no_javascript(built):
    files, _, _ = built
    page = files["t-one-a.html"]
    assert "<p>第二段话。</p>" in article(page, 1) and "业力消了就好" in article(page, 1)
    assert "内心清净为止" in article(page, 2) and "念到心里面清净" not in page and "badge-ai" in article(page, 2)
    assert "打坐裡面的事" in files["t-one-a_trad.html"]
    assert 'content="noindex' not in page and 'content="noindex' in files["view.html"] and 'content="noindex' in files["s.html"]


def test_trad_override(built):
    files, site, _ = built
    assert "痛的時候忍一忍" in files["t-one-a_trad.html"]
    assert site.report["lost_trad_overrides"] == [[qid(1), 1]]


def test_without_tags_the_feature_is_hidden(tmp_path):
    data = site_data.write(tmp_path)
    (data / "tags.json").unlink()
    (data / "search_synonyms.json").unlink()
    files, site = build.render(data)
    assert files["data/tags.json"] == files["data/synonyms.json"] == "[]\n" and "#tags" not in files["index.html"]
    assert site.report["unknown_tags"] == ["tag-pan", "tag-tong"]


# ---- 連結 ----

def test_ids_and_old_anchors(built):
    files, site, _ = built
    table = {r[0]: r[1:] for p, t in files.items() if p.startswith("data/id/") for r in json.loads(t)}
    assert table[qid(1)] == [1, "t-one-a"] and table[qid(5)] == [5, "l-01"] and table[qid(6)] == [6, site_data.DAY]
    assert table["answer-aaaaaaaaaaaa"] == [1, "t-one-a", qid(1)] and table["question-eeeeeeeeeeee"] == [2, "t-one-a", qid(2)]
    assert table["question-bbbbbbbbbbbb"] == [0, site_data.DAY, "closing"]
    assert site.report["dead_redirects"] == ["question-dddddddddddd"]


# ---- 搜尋 ----

@needs_node
@pytest.mark.parametrize("q", ["双盘", "雙盤"])
def test_search_same_in_both_languages(find, q):
    simp, trad = find(q), find(q, "t")
    assert [x["id"] for x in simp["found"]] == [x["id"] for x in trad["found"]] == [qid(1)]
    assert simp["found"][0]["marked"][0] == "双盘" and trad["found"][0]["marked"][0] == "雙盤"


@needs_node
def test_search_override_text_from_both_languages(find):
    assert qid(1) in [x["id"] for x in find("痛的时候忍一忍")["found"]]
    assert qid(1) in [x["id"] for x in find("疼的時候忍一忍", "t")["found"]]


@needs_node
def test_search_wrong_character_and_suggestion(find):
    result = find("地臧经")
    assert result["found"][0]["id"] == qid(3) and result["hint"] == "地藏经" and result["total"] == 0


@needs_node
def test_search_synonym_single_character_filter_and_nothing(find):
    assert [(x["id"], x["tier"]) for x in find("跏趺坐")["found"]] == [(qid(1), 3)]
    assert [x["id"] for x in find("璃")["found"]] == [qid(6)]
    assert {x["id"] for x in find("打坐")["found"]} == {qid(4), qid(5)}
    assert [x["id"] for x in find("打坐", only=[5])["found"]] == [qid(5)]
    assert find("量子力学")["found"] == [] and find("，。")["found"] == []


# ---- 播放 ----

@needs_node
def test_player_stops_at_each_part():
    got = node("site_player.mjs", str(ROOT / "site/assets"))
    assert got["one"] == {"state": "ended", "elapsed": 2, "heard": [["a", 10, 12]]}
    assert got["same_file"]["heard"] == [["a", 10, 12], ["a", 20, 21]]
    assert got["two_files"]["heard"] == [["a", 30, 31], ["b", 0, 2]]
    assert got["seek_over"]["heard"] == [["a", 10, 10.3], ["b", 6, 7]]
    assert got["seek_back"]["heard"] == [["a", 10, 12], ["b", 5, 5.6], ["a", 11, 12], ["b", 5, 7]]
    assert got["stopped"]["state"] == "idle" and got["stopped"]["heard"] == [["a", 10, 10.5]]
    assert got["paused"]["heard"] == [["a", 10, 12]]


# ---- 重建 ----

def test_rebuild_writes_nothing_and_edit_is_small(built, tmp_path):
    _, _, out = built
    again, _ = build.render(site_data.write(tmp_path / "data"))
    assert build.write(again, out) == []

    target = shutil.copytree(out, tmp_path / "out")
    segments = copy.deepcopy(site_data.SEGMENTS)
    segments[5]["verbatim"]["a"] += "补充。"
    files, _ = build.render(site_data.write(tmp_path / "edited", segments))
    paths = [p for _, p, _ in build.write(files, target) if not p.startswith("data/idx/")]
    assert paths == ["build_manifest.json", "data/s/0.json", "data/t/0.json"]


def test_refuses_to_overwrite_other_directories(tmp_path):
    (tmp_path / "keep.txt").write_text("x")
    with pytest.raises(SystemExit):
        build.write({}, tmp_path)
    assert (tmp_path / "keep.txt").exists()
