"""讀取舊系統的各種來源。只讀不寫，也不做任何對應判斷。"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree

REPO = Path(__file__).resolve().parents[3]
INPUT = REPO / "tool/qa2/input"
REFERENCE = Path(__file__).resolve().parent / "reference"

XLSX = "坐禅问答汇总 新旧目录 截至2025年5月.xlsx"
TEMPLATE = "消业-content.docx"
PREFACE = "消业-序言.docx"
SHA256 = {
    PREFACE: "240e202db3fa94f3",
    TEMPLATE: "a69477ac7633cf94",
    XLSX: "9aa0cccfcb78b932",
}


def check_inputs() -> None:
    for name, want in SHA256.items():
        path = INPUT / name
        if not path.exists():
            raise SystemExit(f"缺少輸入檔 tool/qa2/input/{name}（自 ~/Downloads 複製）")
        got = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        if got != want:
            raise SystemExit(f"輸入檔雜湊不符：{name} 應為 {want}，實際 {got}")


# ---------- 比對用的文字處理 ----------

def norm(text: str | None) -> str:
    return re.sub(r"[\W_]+", "", text or "").lower()


def grams(text: str | None) -> set[str]:
    t = norm(text)
    return {t[i:i + 3] for i in range(len(t) - 2)} or ({t} if t else set())


def dice(a: set, b: set) -> float:
    return 2 * len(a & b) / (len(a) + len(b)) if a or b else 0.0


def containment(a: set, b: set) -> float:
    """較短的一方有多少落在較長的一方。"""
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


# ---------- 音頻映射 ----------

def load_sessions():
    """依時間順序產生 (來源目錄, session)。"""
    for folder in ("audio_map2", "audio_map"):
        for path in sorted((REPO / folder).glob("20*.json")):
            for session in json.loads(path.read_text(encoding="utf-8"))["sessions"]:
                yield folder, session


def session_files(session: dict) -> list[dict]:
    """音檔清單；`span` 是舊時間軸採用的長度（分檔場次以此相接）。"""
    parts = session.get("media_parts") or []
    if len(parts) > 1:
        return [{"file": p["audio_file"], "span": p["duration_est"]} for p in parts]
    name = parts[0]["audio_file"] if parts else session["audio_file"]
    return [{"file": name, "span": None}]


# ---------- Excel ----------

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _cell_text(text: str) -> str:
    text = re.sub(r"_x000[bB]_", "\n", text)
    return re.sub(r"_x000[dD]_", "", text).replace("\r\n", "\n").replace("\r", "\n")


def load_excel() -> list[dict]:
    """工作表「答疑汇总」第 7 列起；`row` 是 Excel 列號。"""
    with zipfile.ZipFile(INPUT / XLSX) as z:
        shared = [
            "".join(t.text or "" for t in si.iter(_NS + "t"))
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).iter(_NS + "si")
        ]
        rels = {
            r.get("Id"): r.get("Target")
            for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        }
        rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        target = next(
            rels[s.get(rid)]
            for s in ElementTree.fromstring(z.read("xl/workbook.xml")).iter(_NS + "sheet")
            if s.get("name") == "答疑汇总"
        )
        root = ElementTree.fromstring(z.read("xl/" + target.removeprefix("/xl/")))
    rows = []
    for row in root.iter(_NS + "row"):
        number = int(row.get("r"))
        if number < 7:
            continue
        cells = {}
        for c in row.iter(_NS + "c"):
            v = c.find(_NS + "v")
            if v is None or v.text is None:
                continue
            text = shared[int(v.text)] if c.get("t") == "s" else v.text
            cells[re.sub(r"\d", "", c.get("r"))] = _cell_text(text).strip()
        if not (cells.get("M") or cells.get("N")):
            continue
        serial = cells.get("L", "")
        rows.append({
            "row": number,
            "old": [cells[c] for c in "ABCD" if cells.get(c)],
            "new": [cells[c] for c in "FGHI" if cells.get(c)],
            "date": str(date(1899, 12, 30) + timedelta(days=int(float(serial))))
            if re.fullmatch(r"\d+(\.\d+)?", serial) else None,
            "q": cells.get("M", ""),
            "a": re.sub(r"^\s*Taiguanglin\s*[：:]\s*", "", cells.get("N", "")),
        })
    return rows


# ---------- 範本 ----------

# 範本有一條把署名打成「Taiguangli：」
_ANSWER = re.compile(r"^Taiguanglin?：")
_RULE = re.compile(r"_{5,}")


def full_text(paragraph) -> str:
    """段落文字，包含追蹤修訂插入的字；python-docx 的 `.text` 會略過它們。不含文字方塊裡的校對註記。"""
    return "".join(run.text for run in paragraph._p.xpath("./w:r | ./w:ins/w:r | ./w:hyperlink/w:r"))


def load_template() -> list[dict]:
    """範本條目。`q_raw`／`a_raw` 是 docx 段落文字，未做任何刪改。"""
    import docx

    items: list[dict] = []
    path: list[tuple[int, str]] = []
    buf: list[str] = []

    def flush() -> None:
        lines = [t for t in buf if t.strip()]
        buf.clear()
        if not lines or not path:
            return
        at = next((i for i, t in enumerate(lines) if _ANSWER.match(t)), len(lines))
        items.append({
            "path": [t for _, t in path],
            "q_raw": "\n".join(lines[:at]),
            "a_raw": "\n".join(lines[at:]),
        })

    for p in docx.Document(str(INPUT / TEMPLATE)).paragraphs:
        style = p.style.name
        if style.startswith("Heading"):
            flush()
            level = int(style.split()[-1])
            path[:] = [x for x in path if x[0] < level] + [(level, p.text.strip())]
        elif _RULE.fullmatch(p.text.strip()):
            flush()
        else:
            buf.append(p.text)
    flush()
    return items


def load_preface() -> dict:
    import docx

    paras = [full_text(p).strip() for p in docx.Document(str(INPUT / PREFACE)).paragraphs]
    return {"title": paras[0], "paragraphs": [p for p in paras[1:] if p]}


# ---------- 舊電子書 ----------

def load_cards() -> tuple[list[dict], list[dict]]:
    """回傳 (問答卡, 目錄節點)。節點 `key` 為 (章, h2, h3, h4) 的標題。"""
    from bs4 import BeautifulSoup

    cards, nodes, seen = [], [], set()

    def title(h) -> str:
        return re.sub(r"\s*\(\d+\)\s*$", "", h.get_text(" ", strip=True))

    def inner(el, cls: str) -> str:
        blocks = []
        for block in el.select(cls):
            for br in block.find_all("br"):
                br.replace_with("\n")
            paras = block.find_all("p")
            blocks.append("\n".join(p.get_text() for p in paras) if paras else block.get_text())
        return "\n".join(blocks).strip()

    for number in range(1, 13):
        html = (REPO / f"wenda2_ebook/{number:02d}.html").read_text(encoding="utf-8")
        main = BeautifulSoup(html, "lxml").select_one("main")
        stack: list[tuple[int, str]] = []
        for el in main.find_all(re.compile(r"^(h[1-4]|article)$")):
            if el.find_parent(class_="toc-header-container"):
                continue
            if el.name != "article":
                level = int(el.name[1])
                text = title(el)
                if level == 1:
                    text = re.sub(r"^\d+", "", text)
                stack[:] = [x for x in stack if x[0] < level] + [(level, text)]
                key = (number, *[t for _, t in stack[1:]])
                if key not in seen:
                    seen.add(key)
                    nodes.append({"key": key, "title": text})
                continue
            q, a = el.select_one("div.question"), el.select_one("div.answer")
            images = []
            for place, side in (("q", q), ("a", a)):
                for img in side.find_all("img"):
                    images.append({
                        "file": Path(img["src"]).name,
                        "place": place,
                        "width": int(img["width"]),
                        "height": int(img["height"]),
                    })
            when = q.select_one(".question-time")
            cards.append({
                "qid": q["id"], "aid": a["id"], "chapter": number,
                "key": (number, *[t for _, t in stack[1:]]),
                "when": when.get_text().strip() if when else "",
                "q": inner(q, ".question-text"), "a": inner(a, ".answer-text"),
                "images": images,
            })
    return cards, nodes


def load_classified() -> list[dict]:
    rows = []
    for path in sorted((REPO / "tool/qa_split_ebook/classified").glob("batch_*.jsonl")):
        rows += [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows
