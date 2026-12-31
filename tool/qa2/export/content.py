"""把 `qa2_data/` 整理成一冊一冊的書，Word、EPUB、PDF 都只用這裡的結果。

能不能公開、匿名與簡繁轉換由 `site/model.py` 判斷，章節順序與「顯示哪一種文字」由
`site/pages.py` 判斷，這裡不另立規則。model 沒有涵蓋的文字（範本署名、序言、章名）
也交給同一個 `Redactor` 處理。
"""
from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "site"))
import model  # noqa: E402
import pages  # noqa: E402
import strings  # noqa: E402

DATA = REPO / "qa2_data"
OUT = HERE.parent / "build/export"
VOLUMES = HERE / "volumes.json"
LANG_NAME = {"s": "简体", "t": "繁體"}
LANG_CODE = pages.LANG

# 以繁體撰寫，簡體由程式轉換
WORDS = {
    "book": "坐禪之問答錄2",
    "toc": "目錄",
    "preface": "序言",
    "unreviewed": "未校對",
    "list": "未校對清單",
    "list_none": "這一冊的段落都已校對。",
    "list_note": "共 {n} 段未校對。序號與書稿內「【未校對 N】」相同，可用搜尋找到該段。",
    "number": "序號",
    "section": "章節",
    "asker": "提問者與日期",
    "status": "狀態",
    "excerpt": "提問開頭",
    "id": "段落編號",
    "made_on": "產生日期：{date}",
    "only_reviewed": "只收錄已校對的段落，共 {n} 段。",
}
# XML 1.0 不允許的字元，Word 與 EPUB 都無法寫入
ILLEGAL = re.compile(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


@dataclass
class Entry:
    id: str
    who: str                # 已匿名；空字串表示範本沒有署名
    date: str
    q: list[str]            # 每項一個自然段，不含署名與日期
    a: list[str]
    q_images: list[dict]
    a_images: list[dict]
    badge: str              # pages.pick() 的標示
    mark: int | None = None # 未校對序號


@dataclass
class Section:
    id: str
    depth: int              # 1＝章；0＝直接放在篇之下
    title: str
    entries: list[Entry] = field(default_factory=list)


@dataclass
class Volume:
    part: str
    title: str
    sub: str
    lang: str
    ui: dict
    words: dict
    images: Path
    preface: dict | None = None
    sections: list[Section] = field(default_factory=list)

    @property
    def name(self) -> str:
        return f"{self.title}（{self.sub}）" if self.sub else self.title

    @property
    def entries(self) -> list[Entry]:
        return [e for s in self.sections for e in s.entries]

    def question(self, e: Entry) -> list[str]:
        """`暱稱：提問（日期）`，可能有多個自然段。"""
        if not e.q:
            return []
        out = list(e.q)
        out[0] = (e.who + self.ui["colon"] if e.who else "") + out[0]
        out[-1] += self.ui["asked_on"].format(date=e.date) if e.date else ""
        return out

    def answer(self, e: Entry) -> list[str]:
        return [self.ui["answerer"] + self.ui["colon"] + e.a[0], *e.a[1:]] if e.a else []


def lines(text: str) -> list[str]:
    return [x for x in text.split("\n") if x.strip()]


def heading(depth: int, number: int, title: str) -> str:
    """範本的編號寫法。第四層以下範本沒有用到。"""
    return {1: f"第{number:02d}章 ", 2: f"第{number:02d}节 ", 3: f"{number}. "}.get(depth, f"（{number}）") + title


class Book:
    def __init__(self, data: Path = DATA, config: dict | None = None):
        self.data = data
        self.site = model.load(data)
        simplify = model.I18nProcessor().opencc_t2s.convert
        self.ui = strings.tables(simplify)
        self.words = {"t": WORDS, "s": {k: simplify(v) for k, v in WORDS.items()}}
        self.toc = pages.Pages(self.site, self.ui, "")
        self.red = model.Redactor([{"segments": list(self.site.sources.values())}], self.site.tables)
        self.parts = [n["id"] for n in self.toc.children.get(None, [])]
        self.config = json.loads(VOLUMES.read_text(encoding="utf-8")) if config is None else config
        self.illegal: set[str] = set()
        self.check_volumes()
        self.check_prefaces()

    # ---- 分冊 ----

    def below(self, part: str) -> list[str]:
        return [part, *self.toc.walk(part)]

    def segs(self, node: str) -> list:
        """書照範本或管理員排的順序；讀者網站則一律照日期。"""
        rows = [s for s in self.toc.by_node.get(node, []) if s.in_book]
        return sorted(rows, key=lambda s: (s.new_order is None, s.new_order or 0, s.n))

    def check_volumes(self) -> None:
        self.volume_of: dict[str, int] = {}
        for part, volumes in self.config.items():
            if part not in self.parts:
                raise SystemExit(f"分冊設定有不存在的篇：{part}")
            inside = self.below(part)
            for i, volume in enumerate(volumes):
                for node in volume["nodes"]:
                    if node not in inside:
                        raise SystemExit(f"分冊設定的節點不在 {part} 之下：{node}")
                    if node in self.volume_of:
                        raise SystemExit(f"分冊設定重複列出節點：{node}")
                    self.volume_of[node] = i
            missing = [n for n in inside if self.segs(n) and self.volume(n) is None]
            if missing:
                raise SystemExit(f"分冊設定沒有涵蓋：{'、'.join(missing)}")

    def volume(self, node: str) -> int | None:
        """節點屬於第幾冊：自己或最近的上層節點有列在設定裡的那一冊。"""
        return next((self.volume_of[n] for n in reversed(self.toc.path(node)) if n in self.volume_of), None)

    # ---- 內容 ----

    def safe(self, text: str, where: str) -> str:
        if ILLEGAL.search(text):
            self.illegal.add(where)
        return ILLEGAL.sub("", text)

    def shown_name(self, name: str) -> str:
        if not name:
            return ""
        if self.red.hidden({"name": name, "anonymous": False}):
            return model.ANON
        return self.red.clean(name)

    def entry(self, seg, lang: str) -> Entry:
        ui = self.ui[lang]
        kind, badge = pages.pick(seg.status, "book")
        texts = seg.text[lang][2:] if kind == "book" else seg.text[lang][:2]
        byline = self.site.sources[seg.id]["book"].get("byline") if badge == "badge_book" else None
        date = byline["date"] if byline else seg.asked_on or seg.answered_on
        if seg.anonymous:
            who = ui["anonymous"]
            if byline and byline["name"]:
                texts = [self.red.clean(t, byline["name"].strip()) for t in texts]
        else:
            who = self.shown_name(byline["name"] if byline else seg.name)
        q, a = (lines(self.safe(t, seg.id)) for t in texts)
        if badge != "badge_book":
            q, a = q or [ui["empty_q"]], a or [ui["empty_a"]]
        images = [{**i, "alt": self.red.clean(i["alt"])} for i in seg.images]
        return Entry(seg.id, self.safe(who, seg.id), date, q, a, [i for i in images if i["place"] == "q"],
                     [i for i in images if i["place"] != "q"], badge)

    def check_prefaces(self) -> None:
        """篇可以在管理員網站刪除或併掉，序言不可因此無聲消失。"""
        for path in sorted((self.data / "book/front_matter").glob("*.json")):
            part = json.loads(path.read_text(encoding="utf-8"))["part"]
            if part not in self.parts:
                raise SystemExit(f"{path.name} 的序言屬於 {part}，但它已不是最上層的篇。請把 part 改成要放這篇序言的節點代號")

    def preface(self, part: str, lang: str) -> dict | None:
        for path in sorted((self.data / "book/front_matter").glob("*.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            if raw["part"] == part:
                turn = self.site.trad if lang == "t" else str
                show = lambda t: self.red.clean(turn(self.red.clean(self.safe(t, path.name))))  # noqa: E731
                return {"title": show(raw["title"]), "paragraphs": [show(p) for p in raw["paragraphs"]]}
        return None

    def volumes(self, part: str, lang: str, reviewed_only: bool) -> list[Volume]:
        """一篇的各冊。沒有內容的章節與冊不輸出，但章節編號仍照完整目錄，各種格式才會一致。"""
        turn = self.site.trad if lang == "t" else str
        titles = [v["title"] for v in self.config.get(part, [])] or [""]
        out = [Volume(part, self.toc.titles[lang][part], turn(t), lang, self.ui[lang], self.words[lang],
                      self.data / "images") for t in titles]
        out[0].preface = self.preface(part, lang)
        placed: list[set[str]] = [set() for _ in out]
        for node in self.below(part):
            rows = [s for s in self.segs(node) if not reviewed_only or s.status == "reviewed"]
            if not rows:
                continue
            i = self.volume(node) or 0
            for step in self.toc.path(node)[0 if node == part else 1:]:
                if step not in placed[i]:
                    placed[i].add(step)
                    out[i].sections.append(self.section(step, lang))
            out[i].sections[-1].entries = [self.entry(s, lang) for s in rows]
        for volume in out:
            for number, e in enumerate((e for e in volume.entries if e.badge != "badge_book"), 1):
                e.mark = number
            self.stop_leaks(volume)
        return [v for v in out if v.sections]

    def section(self, node: str, lang: str) -> Section:
        depth = len(self.toc.path(node)) - 1
        title = self.toc.titles[lang][node]
        if depth:
            around = [n["id"] for n in self.toc.children[self.toc.parent[node]]]
            label = heading(depth, around.index(node) + 1, "")
            title = (self.site.trad(label) if lang == "t" else label) + title
        return Section(node, depth, title)

    def stop_leaks(self, volume: Volume) -> None:
        """匿名暱稱若仍在任何會輸出的文字裡就停止。範圍同 `site/build.py` 的 leaks()。"""
        texts = [volume.name, *(s.title for s in volume.sections)]
        if volume.preface:
            texts += [volume.preface["title"], *volume.preface["paragraphs"]]
        for e in volume.entries:
            texts += [e.id, *volume.question(e), *volume.answer(e), *(i["alt"] for i in e.q_images + e.a_images)]
        where = ""
        for text in texts:
            where = text if text.startswith("question-") else where
            if any(self.red.find(text, name) for name in self.site.secrets):
                raise SystemExit(f"匿名暱稱仍出現在 {volume.name}：{where or '章名或序言'}")


# ---- 檔案 ----

def png(path: Path) -> bytes:
    """WebP → PNG。舊版 Word 與部分電子書閱讀器不支援 WebP。"""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "x.png"
        if shutil.which("dwebp"):
            command = ["dwebp", "-quiet", str(path), "-o", str(out)]
        elif shutil.which("sips"):
            command = ["sips", "-s", "format", "png", str(path), "--out", str(out)]
        else:
            raise SystemExit("沒有 dwebp 或 sips，無法轉換插圖")
        subprocess.run(command, check=True, capture_output=True)
        return out.read_bytes()


def pack(files: list[tuple[str, bytes]], stored: tuple[str, ...] = ()) -> bytes:
    """固定時間戳的 zip，同樣的內容產生同樣的位元組。"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, raw in files:
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_STORED if name in stored else zipfile.ZIP_DEFLATED
            z.writestr(info, raw)
    return buffer.getvalue()
