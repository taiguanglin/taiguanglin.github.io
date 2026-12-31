"""往返驗收：匯出消業篇簡體 Word，與範本 docx 逐段比對順序、樣式與文字。

比對的是兩個 docx 實際的段落，不經過匯入程式的解析。可以扣除的只有「新增的段落」
（書稿來源不是範本）；其餘每一處差異都列出位置與原因，找不到原因的就算失敗。
預設只印段落編號，不印內容；加 --show 才會在本機顯示文字。

用法：$PY tool/qa2/export/roundtrip.py [--docx FILE] [--show]
"""
from __future__ import annotations

import argparse
import difflib
import io
import re
import sys
from collections import Counter
from pathlib import Path

import docx
from docx.oxml.ns import qn

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "migrate")]
import content  # noqa: E402
import sources  # noqa: E402
import word  # noqa: E402

PART = "t-xiaoye"


def contents(doc) -> list[tuple[str, str]]:
    """目錄的（層級樣式, 標題）；頁碼由 Word 計算，不比對。"""
    names = {s.style_id: s.name for s in doc.styles}
    out = []
    for p in doc.element.body.iter(qn("w:p")):
        style = p.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        name = names.get(style.get(qn("w:val")), "") if style is not None else ""
        if re.fullmatch(r"toc \d", name):
            pieces = [x.text or "" if x.tag == qn("w:t") else "\t" for x in p.iter(qn("w:t"), qn("w:tab"))
                      if x.getparent().tag == qn("w:r")]
            out.append((name, "".join(pieces).split("\t")[0]))
    return out


def read(source) -> tuple[list, list[dict]]:
    """（封面與目錄, 第一個章標題起的段落）。`seg` 取自匯出檔的書籤，範本沒有。"""
    doc = docx.Document(source)
    cover, body, seg = [], [], None
    for number, p in enumerate(doc.paragraphs):
        style = p.style.name
        if style.startswith("Heading"):
            seg = None
        elif not body:
            cover += [p.text] if p.text.strip() else []
            continue
        marks = [b.get(qn("w:name")) for b in p._p.iter(qn("w:bookmarkStart"))]
        seg = next((m for m in marks if m.startswith("seg_")), seg)
        runs = [r for r in p.runs if r.text.strip()]
        body.append({"at": number, "style": style, "text": p.text, "seg": seg,
                     "look": (bool(runs) and all(r.bold for r in runs), p.paragraph_format.first_line_indent,
                              p.paragraph_format.space_after)})
        if p.text == word.RULE:
            seg = None
    return [cover, contents(doc)], body


def drop_added(body: list[dict], added: set[str]) -> tuple[list[dict], int]:
    """拿掉新增段落，以及因此變成空的章節標題。"""
    rest = [r for r in body if r["seg"] not in added]
    out = []
    for i, row in enumerate(rest):
        if row["style"].startswith("Heading") and row not in out:
            at = next(k for k, x in enumerate(body) if x is row)
            level = row["style"]
            block = []
            for x in body[at + 1:]:
                if x["style"].startswith("Heading") and x["style"] <= level:
                    break
                block.append(x)
            segs = {x["seg"] for x in block if x["seg"]}
            if segs and segs <= added:
                continue
        out.append(row)
    return out, len(body) - len(out)


# 使用者 2027-01-01 同意修改的範本段落
APPROVED = {
    "seg_e7cbd3152ad2": "提問遺失，已由編者補寫",
    "seg_d174c4694953": "提問遺失，已由編者補寫",
    "seg_c277b313fceb": "已依時間還原對話",
    "seg_8c1d4f8ac22b": "已依時間還原對話",
}


def explain(old: list[dict], new: list[dict], sources_by_mark: dict[str, dict]) -> str | None:
    """已知原因；None 表示無法解釋。"""
    if len(old) == len(new) == 1:
        a, b = old[0]["text"], new[0]["text"]
        raw = sources_by_mark.get(new[0]["seg"])
        if old[0]["style"] == new[0]["style"]:
            if a.startswith("Taiguangli：") and b == a.replace("Taiguangli：", "Taiguanglin：", 1):
                return "範本回答署名漏字，匯入時已更正"
            if a != b and a.strip() == b.strip():
                return "段落頭尾的空白（model.py 會去除）"
            if raw and raw["asker"]["anonymous"] and content.model.ANON in b and \
                    re.fullmatch(".{1,40}?".join(map(re.escape, b.split(content.model.ANON))), a, re.S):
                return "已設為匿名（只有暱稱不同）"
    # 使用者修改可能增減自然段，但不會動到標題、分隔線或別則問答
    owners = {r["seg"] for r in new}
    if len(owners) == 1 and not any(r["style"].startswith("Heading") or r["text"] == word.RULE for r in old + new):
        mark = owners.pop()
        raw = sources_by_mark.get(mark)
        if mark in APPROVED:
            return APPROVED[mark]
        if raw and raw["book"]["reviewed_at"]:
            return "使用者校對時修改"
    moved = "\n".join("Taiguanglin：" + s["book"]["a"] for m, s in sources_by_mark.items() if m in APPROVED)
    if not new and all(r["text"].strip() and re.sub(r"（[\d-]+）$", "", r["text"].strip()) in moved for r in old):
        return "已依時間還原對話，文字移到同一則的後面"
    if not new and all(not r["text"].strip() for r in old):
        return "範本條目內的空白段落，匯入時略過"
    return None


def compare(template, exported, segments: dict[str, dict], show: bool = False) -> bool:
    marks = {"seg_" + k.removeprefix("question-").replace("-", "_"): v for k, v in segments.items()}
    added = {m for m, s in marks.items() if s["book"]["origin"] != "template"}
    (cover_a, old), (cover_b, whole) = read(template), read(exported)
    new, dropped = drop_added(whole, added)
    inside = {r["seg"] for r in whole if r["seg"]}
    print(f"範本 {len(old)} 個自然段，匯出 {len(whole)} 個；新增 {len(inside & added)} 則問答，扣除 {dropped} 個自然段")
    print(f"範本條目 {sum(r['text'] == word.RULE for r in old)}，匯出的範本條目 {len(inside - added)}")

    matcher = difflib.SequenceMatcher(None, [(r["style"], r["text"]) for r in old], [(r["style"], r["text"]) for r in new], False)
    reasons, unknown, looks, same = [], [], Counter(), 0
    unknown += [f"{what}不同" for what, x, y in zip(("封面文字", "目錄"), cover_a, cover_b) if x != y]
    print(f"目錄：範本 {len(cover_a[1])} 項，匯出 {len(cover_b[1])} 項")
    for tag, a1, a2, b1, b2 in matcher.get_opcodes():
        if tag == "equal":
            same += a2 - a1
            for x, y in zip(old[a1:a2], new[b1:b2]):
                looks[tuple(n for n, p, q in zip(("粗體", "首行縮排", "段後間距"), x["look"], y["look"]) if p != q)] += 1
            continue
        pairs = [(old[a1 + i:a1 + i + 1], new[b1 + i:b1 + i + 1]) for i in range(a2 - a1)] if a2 - a1 == b2 - b1 \
            else [(old[a1:a2], new[b1:b2])]
        for x, y in pairs:
            where = f"範本自然段 {x[0]['at']}" if x else f"匯出自然段 {y[0]['at']}"
            where += f"（{y[0]['seg'] or '標題'}）" if y else ""
            reason = explain(x, y, marks)
            (reasons if reason else unknown).append(f"{where}：{reason or '原因不明'}")
            if show:
                print("  －", [r["text"] for r in x], "\n  ＋", [r["text"] for r in y])
    print(f"順序、樣式與文字完全相同：{same} 個自然段")
    print(f"有已知原因的差異：{len(reasons)}", *(f"\n  {r}" for r in reasons))
    print(f"原因不明的差異：{len(unknown)}", *(f"\n  {r}" for r in unknown))
    print("外觀與範本不同的自然段（僅供參考，範本本身不一致）：",
          "、".join(f"{'＋'.join(k)} {n}" for k, n in looks.most_common() if k) or "無")
    print("✗ 不一致" if unknown else "✓ 一致")
    return not unknown


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--docx", type=Path, help="檢查既有的檔案；不指定就重新匯出")
    parser.add_argument("--show", action="store_true", help="顯示差異的文字（含提問內容，只在本機看）")
    args = parser.parse_args()
    sources.check_inputs()
    book = content.Book(config={})
    if args.docx:
        exported = str(args.docx)
    else:
        if PART not in book.parts:
            raise SystemExit(f"{PART} 已不是最上層的篇，無法與範本比對")
        (volume,) = book.volumes(PART, "s", reviewed_only=False)
        exported = io.BytesIO(word.Writer(volume, "2026-01-01").book())
    return 0 if compare(str(sources.INPUT / sources.TEMPLATE), exported, book.site.sources, args.show) else 1


if __name__ == "__main__":
    sys.exit(main())
