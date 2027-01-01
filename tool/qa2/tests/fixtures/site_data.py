"""一份很小的 `qa2_data/`，涵蓋正式資料還沒有的情況：AI 稿、匿名、標籤、繁體例外、同義詞。

單獨執行可寫到指定目錄，供 `site/browser_check.mjs` 使用：$PY site_data.py DIR
"""
import json
import sys
from pathlib import Path

DAY = "2025-01-02-main"
SECRET = "张晓明"
WITHHELD = "未通过检查的整理稿"
EVIL = '<script>alert(1)</script><img src=x onerror="alert(2)">'


def qid(n: int) -> str:
    return f"question-{n:012x}"


def seg(n: int, name: str, q: str, a: str, *, book=("", ""), status="none", passed=None, anonymous=False, new=None,
        legacy=None, tags=(), parts=(("一.opus", 10.0, 20.5),), overrides=(), asked_time=None) -> dict:
    return {
        "id": qid(n), "n": n, "seq": n, "asker": {"name": name, "anonymous": anonymous},
        "asked_on": "2025-01-01", "asked_time": asked_time, "answered_on": "2025-01-02",
        "verbatim": {"q": q, "a": a},
        "book": {"q": book[0], "a": book[1], "status": status, "origin": None if status == "none" else "ai", "model": None,
                 "rules_version": None, "reviewed_at": None,
                 "checks": None if passed is None else {"passed": passed, "issues": []}},
        "publish": {"in_book": True, "suggest_exclude": None},
        "toc": {"new": new, "new_order": n if new else None, "legacy": legacy, "legacy_order": n if legacy else None},
        "tags": list(tags),
        "audio": {"none": not parts, "parts": [dict(zip(("file", "start", "end"), p)) for p in parts], "tail": None, "heard_at": None},
        "images": [], "flags": [], "trad_overrides": list(overrides)}


SEGMENTS = [
    seg(1, "甲" + EVIL, "双盘的时候腿疼怎么办" + EVIL, "疼的时候忍一忍，后面就好了。",
        book=("双盘时腿疼怎么办？" + EVIL, "疼的时候忍一忍，业力消了就好。\n第二段话。"), status="reviewed",
        new="t-one-a", legacy="l-01", tags=["tag-pan", "tag-tong"], asked_time="10:27",
        overrides=[{"field": "book.a", "before": "", "auto": "疼的時候", "after": "忍", "fixed": "痛的時候"},
                   {"field": "book.a", "before": "", "auto": "沒有這句", "after": "", "fixed": "不會套用"}]),
    seg(2, "乙同学", "怎么样念佛才好", "就是一直念，念到心里面清净。",
        book=("怎样念佛才好？", "一直念佛，念到内心清净为止。"), status="ai", passed=True, new="t-one-a", legacy="l-01", tags=["tag-pan"]),
    seg(3, "丙同学", "读诵地藏经的功德", "地藏经的功德非常大。",
        book=("地藏经的功德？", WITHHELD), status="ai", passed=False, new="t-one-b", legacy="l-01"),
    seg(4, SECRET, "我叫" + SECRET + "，请师父开示", f"{SECRET}，你这个问题很好。章小名你要多打坐。",
        anonymous=True, new="t-one-b", legacy="l-01"),
    seg(5, "丁同学", "刚才" + SECRET + "问的问题我也有", "跟刚才張曉明一样，多打坐。", legacy="l-01",
        parts=(("一.opus", 30, 33), ("二 #2.opus", 0, 4.25))),
    seg(6, "戊同学", "没有目录的段落也要找得到，关键词是琉璃", "可以，琉璃光。", parts=()),
]


def write(root: Path, segments: list[dict] = SEGMENTS) -> Path:
    def put(name: str, value) -> None:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")

    put(f"segments/{DAY}.json", {
        "session_id": DAY, "date": DAY[:10], "source": "main", "audio_files": [],
        "opening": {"text": f"大家好，先回答{SECRET}的问题。", "parts": [{"file": "一.opus", "start": 0, "end": 9}]},
        "closing": {"text": "今天就到这里。", "parts": []}, "segments": segments})
    node = lambda key, title, parent, order: {"id": key, "title": title, "parent": parent, "order": order}  # noqa: E731
    put("toc/new.json", {"nodes": [node("t-one", "第一篇", None, 1), node("t-one-a", "打坐里面的事", "t-one", 1),
                                   node("t-one-b", "读诵", "t-one", 2), node("t-two", "第二篇", None, 2)]})
    put("toc/legacy.json", {"nodes": [node("l-01", "旧第一章", None, 1)]})
    put("book/front_matter/one.json", {"part": "t-one", "title": "序言", "paragraphs": [f"感谢{SECRET}。", "第二段。"]})
    put("tags.json", {"tags": [
        {"id": "tag-pan", "name": "双盘", "group": "打坐", "definition": "", "synonyms": ["跏趺坐"]},
        {"id": "tag-tong", "name": "腿痛", "group": "打坐", "definition": "", "synonyms": []}]})
    put("search_synonyms.json", {"groups": [["净土", "极乐世界"]], "variants": {"珎": "珍"}})
    put("legacy_redirects.json", {
        "anchors": {"answer-aaaaaaaaaaaa": qid(1), "question-bbbbbbbbbbbb": f"{DAY}#closing", "question-dddddddddddd": "question-cccccccccccc"},
        "merged": {"question-eeeeeeeeeeee": qid(2)}})
    (root / "images").mkdir(exist_ok=True)
    return root


if __name__ == "__main__":
    write(Path(sys.argv[1]))
