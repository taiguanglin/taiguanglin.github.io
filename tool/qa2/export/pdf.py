"""PDF：先產生單一檔案的列印版 HTML，再用本機 Chrome 轉成 PDF。

PDF 內含產生時間，每次的位元組都不同，不要納入零差異檢查。
"""
from __future__ import annotations

import base64
import re
import subprocess
import tempfile
from pathlib import Path

import content
import epub

CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
FONT = {"s": '"Songti SC", "SimSun", "Noto Serif CJK SC", serif', "t": '"Songti TC", "PMingLiU", "Noto Serif CJK TC", serif'}
PRINT = """@page { size: A5; margin: 16mm 14mm 18mm;
  @bottom-center { content: counter(page); font-size: 9pt; } }
@page :first { @bottom-center { content: ""; } }
body { font-size: 10.5pt; line-height: 1.7; margin: 0; }
p { orphans: 2; widows: 2; }
h1, h2, h3, h4, h5, h6 { break-after: avoid; }
.title, .toc, .preface { break-after: page; }
.toc a { color: inherit; text-decoration: none; }
.toc ol { margin: 0; }
.fig img { max-height: 150mm; }
"""


def html(volume: content.Volume, date: str) -> str:
    def source(file: str) -> str:
        return "data:image/webp;base64," + base64.b64encode((volume.images / file).read_bytes()).decode()

    rows = epub.outline(volume, {"preface": "#preface", **{s.id: "#" + s.id for s in volume.sections}})
    front = f'<div class="preface">\n{epub.preface(volume)}</div>\n' if volume.preface else ""
    body = "".join(epub.section(volume, s, source) for s in volume.sections)
    return (f'<!DOCTYPE html>\n<html lang="{content.LANG_CODE[volume.lang]}">\n<head>\n<meta charset="utf-8">\n'
            f'<title>{epub.esc(volume.words["book"])} {epub.esc(volume.name)}</title>\n'
            f"<style>\n{epub.STYLE}{PRINT}body {{ font-family: {FONT[volume.lang]}; }}\n</style>\n</head>\n<body>\n"
            f'{epub.title_page(volume, date)}<nav class="toc">\n<h1>{volume.words["toc"]}</h1>\n{epub.tree(rows)}</nav>\n'
            f"{front}{body}</body>\n</html>\n")


def convert(source: Path, target: Path, chrome: Path = CHROME) -> int:
    """回傳頁數。"""
    if not chrome.exists():
        raise SystemExit(f"找不到 Chrome：{chrome}（可用 --chrome 指定）")
    target.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as profile:
        done = subprocess.run(
            [str(chrome), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
             "--disable-extensions", f"--user-data-dir={profile}", "--no-pdf-header-footer", "--generate-pdf-document-outline",
             f"--print-to-pdf={target}", source.resolve().as_uri()], capture_output=True, text=True, timeout=900)
    # Chrome 有時寫完檔案後在關閉時逾時，結束碼不是 0，所以改看它回報的大小是否等於檔案大小
    wrote = re.search(r"(\d+) bytes written to file", done.stderr)
    if not wrote or not target.exists() or target.stat().st_size != int(wrote[1]):
        target.unlink(missing_ok=True)
        raise SystemExit(f"Chrome 轉換失敗（結束碼 {done.returncode}）：\n{done.stderr[-2000:]}")
    import pymupdf
    with pymupdf.open(target) as doc:
        return doc.page_count
