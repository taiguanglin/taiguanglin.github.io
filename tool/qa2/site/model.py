"""讀 `qa2_data/`，整理成可以公開的段落。後續頁面、資料檔與索引都只用這裡的結果。

這一層負責三件事，之後不必再判斷：
- 檢查未通過的 AI 稿在這裡就拿掉（DESIGN §7.1）。
- 匿名暱稱在這裡就換掉，包含回答裡唸到的（DESIGN §11）。
- 簡轉繁並套用 `trad_overrides`；暱稱與音檔名稱不轉換（DESIGN §6.4）。
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(HERE), str(REPO / "tool/word2ebook")]
import qtext  # noqa: E402
from utils.i18n_utils import I18nProcessor  # noqa: E402

ANON = "匿名"
COMMON_LIMIT = 20   # 暱稱若出現在這麼多其他段落，視為一般詞語，不做全站取代
CHUNK = 8           # 每個文字檔放幾段；依固定序號分，改一段只動一檔
FIELDS = ("verbatim.q", "verbatim.a", "book.q", "book.a")


@dataclass
class Seg:
    id: str
    n: int
    session: str
    source: str
    name: str
    anonymous: bool
    asked_on: str | None
    asked_time: str | None
    answered_on: str
    status: str                       # none / ai / reviewed；未通過檢查的 AI 稿已改為 none
    text: dict[str, list[str]]        # {"s": [口語問, 口語答, 書稿問, 書稿答], "t": […]}
    in_book: bool
    new: str | None
    new_order: int | None
    legacy: str | None
    legacy_order: int | None
    tags: list[str]
    parts: list[dict]
    images: list[dict]


@dataclass
class Site:
    segs: list[Seg]
    sessions: list[dict]
    toc: dict[str, list[dict]]
    tags: list[dict]
    synonyms: list[list[str]]
    variants: dict[str, str]
    redirects: dict[str, str]
    sources: dict[str, dict]          # 原始段落，供建置清單計算雜湊
    prefaces: dict[str, list[list[str]]]   # {"s": [[標題, 段落, …]], "t": …}
    tables: qtext.Tables
    trad: object
    secrets: list[str] = field(default_factory=list)
    report: dict = field(default_factory=dict)


def read(path: Path, default=None):
    if default is not None and not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def tidy(parts: list[dict]) -> list[dict]:
    """12.0 → 12，讓 Python 與 JavaScript 寫出的秒數相同。"""
    return [{k: int(v) if isinstance(v, float) and v.is_integer() else v for k, v in p.items()} for p in parts]


def status_of(book: dict) -> str:
    if book["status"] == "ai" and not (book["checks"] or {}).get("passed"):
        return "none"
    return book["status"]


class Redactor:
    """把匿名者的暱稱換掉。比對時先統一字形，所以繁簡、大小寫不同也找得到。"""

    def __init__(self, sessions: list[dict], tables: qtext.Tables):
        self.tables = tables
        segs = [s for d in sessions for s in d["segments"]]
        self.names = sorted({s["asker"]["name"].strip() for s in segs if s["asker"]["anonymous"]} - {""})
        self.keys = {self.key(n) for n in self.names}
        self.common: list[str] = []
        self.wide: list[str] = []
        self.outside: Counter = Counter()
        for name in self.names:
            if len(self.key(name)) < 2:
                self.common.append(name)
                continue
            hits = sum(1 for s in segs if self.key(s["asker"]["name"]) != self.key(name)
                       and self.find(self.joined(s), name))
            (self.common if hits > COMMON_LIMIT else self.wide).append(name)

    @staticmethod
    def joined(seg: dict) -> str:
        return "\n".join([seg["verbatim"]["q"], seg["verbatim"]["a"], seg["book"]["q"], seg["book"]["a"]])

    def key(self, name: str) -> str:
        return self.tables.fold(name)[0] or name.strip()

    def hidden(self, asker: dict) -> bool:
        return bool(asker["anonymous"] or (self.keys and asker["name"].strip() and self.key(asker["name"]) in self.keys))

    def find(self, text: str, name: str, by_sound: bool = False) -> list[tuple[int, int]]:
        needle = self.tables.fold(name)[0]
        if not needle:
            return [m.span() for m in re.finditer(re.escape(name), text)]
        folded, at = self.tables.fold(text)
        hay, want = folded, needle
        if by_sound:
            hay, want = self.tables.sounds(folded), self.tables.sounds(needle)
        out, i, size = [], 0, len(needle)
        while i + size <= len(folded):
            if hay[i:i + size] == want:
                a, b = at[i], at[i + size - 1] + 1
                # 英文暱稱不可切在單字中間
                if not (needle.isascii() and re.search(r"[A-Za-z0-9]", text[max(a - 1, 0):a] + text[b:b + 1])):
                    out.append((a, b))
                    i += size
                    continue
            i += 1
        return out

    @staticmethod
    def cut(text: str, spans: list[tuple[int, int]]) -> str:
        for a, b in reversed(spans):
            text = text[:a] + ANON + text[b:]
        return text

    def called(self, text: str, name: str) -> list[tuple[int, int]]:
        """只取稱呼位置：句首或「下一個」之後，且後面接標點。單字暱稱只能這樣找。"""
        return [(a, b) for a, b in self.find(text, name)
                if re.search(r"(^|[\n，。！？；：,.!?;:]|下一[个位]|问题)\s*$", text[:a])
                and re.match(r"\s*([，。！？；：、,.!?;:]|$)", text[b:])]

    def clean(self, text: str, own: str | None = None, near: list[str] = (), where: str = "") -> str:
        if not self.names or not text:
            return text
        if own:
            short = re.sub(r"^tai", "", own, flags=re.I)
            for name in dict.fromkeys([own, short]):
                size = len(self.tables.fold(name)[0])
                if size >= 2 or not size:
                    text = self.cut(text, self.find(text, name))
                if size >= 3:
                    text = self.cut(text, self.find(text, name, by_sound=True))
        for name in self.wide:
            spans = self.find(text, name)
            if spans:
                self.outside[where] += len(spans)
                text = self.cut(text, spans)
        for name in dict.fromkeys([n for n in [own, *near] if n] + self.common):
            if len(self.key(name)) >= 2 or name in (own, *near):
                text = self.cut(text, self.called(text, name))
        return text


def apply_overrides(texts: list[str], rows: list[dict], clean) -> tuple[list[str], int]:
    """依前後文套用繁體例外；找不到或不只一處就不套用，回報失效數。"""
    lost = 0
    for row in rows:
        i = FIELDS.index(row["field"])
        before, auto, after, fixed = (clean(row[k]) for k in ("before", "auto", "after", "fixed"))
        if texts[i].count(before + auto + after) == 1:
            texts[i] = texts[i].replace(before + auto + after, before + fixed + after)
        else:
            lost += 1
    return texts, lost


def load(data: Path) -> Site:
    sessions = [read(p) for p in sorted((data / "segments").glob("*.json"))]
    extra = read(data / "search_synonyms.json", {})
    variants = extra.get("variants", {})
    tables = qtext.Tables.load(variants)
    trad = I18nProcessor().to_traditional
    red = Redactor(sessions, tables)

    segs, out_sessions, lost, sources = [], [], [], {}
    for day in sessions:
        rows = day["segments"]
        numbers = []
        for i, raw in enumerate(rows):
            sources[raw["id"]] = raw
            hidden = red.hidden(raw["asker"])
            own = raw["asker"]["name"].strip() if hidden else None
            following = rows[i + 1]["asker"] if i + 1 < len(rows) else None
            near = [following["name"].strip()] if following and following["anonymous"] else []

            def clean(text, own=own, near=near, where=raw["id"]):
                return red.clean(text, own, near, where)

            status = status_of(raw["book"])
            texts = [raw["verbatim"]["q"], raw["verbatim"]["a"]]
            texts += [raw["book"]["q"], raw["book"]["a"]] if status != "none" else ["", ""]
            simp = [clean(t.strip()) for t in texts]
            overrides = [r for r in raw["trad_overrides"] if status != "none" or r["field"].startswith("verbatim")]
            changed, missing = apply_overrides([trad(t) for t in simp], overrides, clean)
            if missing:
                lost.append([raw["id"], missing])
            segs.append(Seg(
                id=raw["id"], n=raw["n"], session=day["session_id"], source=day["source"],
                name="" if hidden else raw["asker"]["name"].strip(), anonymous=hidden,
                asked_on=raw["asked_on"], asked_time=raw["asked_time"], answered_on=raw["answered_on"], status=status,
                text={"s": simp, "t": [clean(t) for t in changed]},
                in_book=raw["publish"]["in_book"],
                new=raw["toc"]["new"], new_order=raw["toc"]["new_order"],
                legacy=raw["toc"]["legacy"], legacy_order=raw["toc"]["legacy_order"],
                tags=raw["tags"], parts=tidy(raw["audio"]["parts"]), images=raw["images"]))
            numbers.append(raw["n"])
        first = [rows[0]["asker"]["name"].strip()] if rows and rows[0]["asker"]["anonymous"] else []
        edges = {}
        for key in ("opening", "closing"):
            if day[key]:
                text = red.clean(day[key]["text"].strip(), None, first, f"{day['session_id']}#{key}")
                edges[key] = {"s": text, "t": red.clean(trad(text)), "parts": tidy(day[key]["parts"])}
        out_sessions.append({"id": day["session_id"], "date": day["date"], "source": day["source"],
                             "ns": numbers, **edges})

    tags = read(data / "tags.json", {}).get("tags", [])
    known = {t["id"] for t in tags}
    unknown_tags = sorted({t for s in segs for t in s.tags} - known)
    for s in segs:
        s.tags = [t for t in s.tags if t in known]
    synonyms = [[t["name"], *t.get("synonyms", [])] for t in tags if t.get("synonyms")]
    synonyms += extra.get("groups", [])
    redirects = read(data / "legacy_redirects.json", {"anchors": {}, "merged": {}})
    toc = {name: read(data / f"toc/{name}.json")["nodes"] for name in ("new", "legacy")}

    fronts = [read(p) for p in sorted((data / "book/front_matter").glob("*.json"))]
    fronts = [[red.clean(t) for t in (f["title"], *f["paragraphs"])] for f in fronts]
    prefaces = {"s": fronts, "t": [[red.clean(trad(t)) for t in f] for f in fronts]}

    site = Site(prefaces=prefaces, segs=segs, sessions=out_sessions, toc=toc, tags=tags, synonyms=synonyms, variants=variants,
                redirects={**redirects["anchors"], **redirects["merged"]}, sources=sources,
                tables=tables, trad=trad, secrets=red.wide)
    site.report = {
        "segments": len(segs),
        "status": dict(sorted(Counter(s.status for s in segs).items())),
        "ai_withheld": sorted(i for i, r in sources.items() if r["book"]["status"] == "ai" and status_of(r["book"]) == "none"),
        "no_new_toc": [s.id for s in segs if not s.new],
        "no_toc_at_all": [s.id for s in segs if not s.new and not s.legacy],
        "not_in_book": [s.id for s in segs if not s.in_book],
        "lost_trad_overrides": lost,
        "unknown_tags": unknown_tags,
        "anonymous": {"names": len(red.names), "names_only_where_called": len(red.common),
                      "replaced_in": dict(sorted(red.outside.items()))},
    }
    return site
