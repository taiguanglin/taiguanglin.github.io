"""匯出 Word、EPUB、PDF 到 `tool/qa2/build/export/`（不進版控）。

用法：$PY tool/qa2/export/export.py [word epub pdf] [--part 消业 …] [--lang s t] [--date YYYY-MM-DD]
不指定格式就三種都做。Word 收錄全部「收入書稿」的段落，EPUB 與 PDF 只收已校對的。
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from datetime import date as day
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import content  # noqa: E402
import epub  # noqa: E402
import epub_check  # noqa: E402
import pdf  # noqa: E402
import word  # noqa: E402

FORMATS = ("word", "epub", "pdf")


class Exporter:
    def __init__(self, book: content.Book, out: Path, date: str, chrome: Path = pdf.CHROME, say=print):
        self.book, self.out, self.date, self.chrome, self.say = book, out, date, chrome, say
        self.made: list[Path] = []

    def put(self, folder: str, name: str, volume: content.Volume, suffix: str, raw: bytes, note: str) -> Path:
        path = self.out / folder / f"{name}_{content.LANG_NAME[volume.lang]}.{suffix}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        self.made.append(path)
        self.say(f"  {path.relative_to(self.out)}　{note}　{len(raw):,} 位元組")
        return path

    def clear(self, folder: str, title: str, lang: str) -> None:
        """刪掉這一篇上次的檔案，避免改了分冊或匿名後留下舊檔。"""
        for path in glob.glob(f"{glob.escape(str(self.out / folder / title))}*_{content.LANG_NAME[lang]}.*"):
            Path(path).unlink()

    def run(self, kind: str, part: str, lang: str) -> None:
        title = self.book.toc.titles[lang][part]
        for folder in ("html", "pdf") if kind == "pdf" else (kind,):
            self.clear(folder, title, lang)
        volumes = self.book.volumes(part, lang, reviewed_only=kind != "word")
        if not volumes:
            why = "沒有歸入目錄的段落" if kind == "word" else "沒有已校對的段落"
            self.say(f"  略過 {kind} {title}（{content.LANG_NAME[lang]}）：{why}")
        for volume in volumes:
            getattr(self, kind)(volume)

    def word(self, v: content.Volume) -> None:
        words, pending = v.words, sum(e.mark is not None for e in v.entries)
        self.put("word", v.name, v, "docx", word.Writer(v, self.date).book(), f"{len(v.entries)} 段，未校對 {pending}")
        self.put("word", f"{v.name}_{words['list']}", v, "docx", word.Writer(v, self.date).pending(), f"{pending} 列")
        if v.preface:
            self.put("word", f"{v.title}_{words['preface']}", v, "docx", word.Writer(v, self.date).preface(), "序言")

    def epub(self, v: content.Volume) -> None:
        path = self.put("epub", v.name, v, "epub", epub.build(v, self.date), f"{len(v.entries)} 段")
        problems = epub_check.check(path)
        if problems:
            raise SystemExit(f"{path.name} 結構有誤：\n" + "\n".join(problems[:20]))

    def pdf(self, v: content.Volume) -> None:
        source = self.put("html", v.name, v, "html", pdf.html(v, self.date).encode(), "列印版")
        target = self.out / "pdf" / source.with_suffix(".pdf").name
        target.parent.mkdir(parents=True, exist_ok=True)
        count = pdf.convert(source, target, self.chrome)
        self.made.append(target)
        self.say(f"  {target.relative_to(self.out)}　{len(v.entries)} 段，{count} 頁　{target.stat().st_size:,} 位元組")


def summary(book: content.Book) -> list[str]:
    r = book.site.report
    rows = [f"{r['segments']} 段，書稿狀態 {r['status']}",
            f"沒有新目錄位置、無法匯出：{len(r['no_new_toc'])} 段",
            f"設為不收入書稿：{len(r['not_in_book'])} 段"]
    if r["lost_trad_overrides"]:
        rows.append(f"失效的繁體例外：{r['lost_trad_overrides']}")
    if r["anonymous"]["names"]:
        rows.append(f"匿名：{r['anonymous']}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("formats", nargs="*", metavar="word|epub|pdf")
    parser.add_argument("--part", nargs="+", help="篇名（簡或繁）或節點 id，預設全部")
    parser.add_argument("--lang", nargs="+", choices=("s", "t"), default=["s", "t"])
    parser.add_argument("--date", default=str(day.today()), help="寫入檔案的產生日期")
    parser.add_argument("--volumes", type=Path, default=content.VOLUMES, help="分冊設定")
    parser.add_argument("--data", type=Path, default=content.DATA)
    parser.add_argument("--out", type=Path, default=content.OUT)
    parser.add_argument("--chrome", type=Path, default=pdf.CHROME)
    args = parser.parse_args()
    day.fromisoformat(args.date)
    if odd := set(args.formats) - set(FORMATS):
        parser.error(f"不認得的格式：{'、'.join(odd)}")

    book = content.Book(args.data, json.loads(args.volumes.read_text(encoding="utf-8")))
    names = {alias: p for p in book.parts for alias in (p, book.toc.titles["s"][p], book.toc.titles["t"][p])}
    if odd := [p for p in args.part or [] if p not in names]:
        parser.error(f"沒有這一篇：{'、'.join(odd)}")
    print(*summary(book), sep="\n")
    exporter = Exporter(book, args.out.resolve(), args.date, args.chrome)
    for kind in args.formats or FORMATS:
        for part in dict.fromkeys(names[p] for p in args.part) if args.part else book.parts:
            for lang in args.lang:
                exporter.run(kind, part, lang)
    if book.illegal:
        print(f"已移除無法寫入檔案的控制字元：{'、'.join(sorted(book.illegal))}")


if __name__ == "__main__":
    main()
