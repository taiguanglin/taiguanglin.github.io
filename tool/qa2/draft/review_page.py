#!/usr/bin/env python3
"""產生階段 2 的審閱頁：50 段試稿並排、目錄提案、標籤表。

    review_page.py [--out build/review.html]

同時檢查標籤表（重名、同義詞重複、數量）與試稿示範（節點與標籤都存在）。
輸出含提問原文，只放在不進版控的 `build/`。
"""

import argparse
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

from proposal import HERE, ROOT, load, parse

CSS = """
body{font:16px/1.75 "PingFang TC","Noto Sans TC",sans-serif;margin:0;color:#222;background:#faf8f4}
nav{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:.6em 1.2em;z-index:1}
nav a{margin-right:1.4em;color:#7a4a1c}
main{max-width:1280px;margin:auto;padding:1em 1.2em}
article{background:#fff;border:1px solid #e4ddd0;border-radius:8px;margin:1.2em 0;padding:1em}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:1.4em}
.cols p{margin:.4em 0;white-space:pre-wrap}
.q{color:#7a4a1c}.meta,small{color:#777;font-size:.88em}
.tag{background:#f1e7d6;border-radius:9px;padding:.1em .6em;margin-right:.4em;font-size:.88em}
table{border-collapse:collapse;width:100%;background:#fff}td,th{border:1px solid #e4ddd0;padding:.35em .6em;text-align:left;vertical-align:top}
td.n{text-align:right;white-space:nowrap}.over{color:#b3261e}
@media(max-width:760px){.cols{grid-template-columns:1fr}}
"""


def esc(text):
    return html.escape(text or "")


def read_tags(text):
    groups, errors, owner = [], [], {}
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            groups.append((line[3:].strip(), []))
        elif line.strip() and not line.startswith("#"):
            name, scope, words = [p.strip() for p in line.split("|")]
            for word in {name, *words.split()}:
                if word in owner:
                    errors.append(f"標籤第 {number} 行：「{word}」已屬於 {owner[word]}")
                owner[word] = name
            groups[-1][1].append((name, scope, words.split()))
    return groups, errors


def md_table(text):
    """把 proposal.py 產生的 Markdown（只有標題與表格）轉成 HTML。"""
    out, open_ = [], False
    for line in text.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set(line) <= set("|-: "):
                continue
            if not open_:
                out.append("<table>")
            kind = "td" if open_ else "th"
            open_ = True
            out.append("<tr>" + "".join(
                f'<{kind}{" class=n" if i == 2 else ""}>' + esc(c).replace("&lt;br&gt;", "<br>") + f"</{kind}>"
                for i, c in enumerate(cells)) + "</tr>")
            continue
        if open_:
            out.append("</table>")
            open_ = False
        match = re.match(r"(#+) (.*)", line)
        if match:
            level = min(len(match[1]) + 1, 6)
            out.append(f"<h{level}>{esc(match[2])}</h{level}>")
        elif line:
            out.append(f"<p>{esc(line)}</p>")
    return "\n".join(out + ["</table>"] * open_)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(HERE / "build/review.html"))
    args = parser.parse_args()

    groups, errors = read_tags((HERE / "tags_proposal.txt").read_text(encoding="utf-8"))
    names = {name for _, rows in groups for name, *_ in rows}
    if not 100 <= len(names) <= 200:
        errors.append(f"標籤 {len(names)} 個，應為 100～200")

    new_nodes = {n["id"]: n for n in load(ROOT / "qa2_data/toc/new.json")["nodes"]}
    leaves = {}
    for row in parse((HERE / "toc_proposal.txt").read_text(encoding="utf-8"), new_nodes):
        leaves.setdefault(row["path"][-1], []).append(row["path"])
    labels = {}
    for line in (HERE / "pilot_labels.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            number, leaf, tags = [p.strip() for p in line.split("|")]
            tags = tags.split(";")
            if len(leaves.get(leaf, [])) != 1:
                errors.append(f"試稿 {number}：節點「{leaf}」找到 {len(leaves.get(leaf, []))} 個")
            errors += [f"試稿 {number}：沒有標籤「{t}」" for t in tags if t not in names]
            labels[int(number)] = (leaf, tags)

    segments = {s["id"]: s for f in (ROOT / "qa2_data/segments").glob("*.json") for s in load(f)["segments"]}
    rough = Counter()
    for seg in segments.values():
        text = seg["verbatim"]["q"] + seg["verbatim"]["a"][:150]
        for _, rows in groups:
            rough.update(name for name, _, words in rows if any(w in text for w in (name, *words)))

    drafts = [json.loads(line) for line in (HERE / "build/pilot.jsonl").read_text(encoding="utf-8").splitlines()]
    if sorted(labels) != list(range(1, len(drafts) + 1)):
        errors.append("試稿示範的序號不完整")
    if errors:
        print("\n".join(errors))
        sys.exit(1)

    page = [f"<!doctype html><html lang=zh-Hant><meta charset=utf-8><meta name=robots content=noindex>"
            f"<meta name=viewport content='width=device-width'><title>問答錄2 階段 2 審閱</title><style>{CSS}</style>"
            "<nav><a href=#draft>50 段試稿</a><a href=#toc>目錄提案</a><a href=#tags>標籤表</a></nav><main>",
            "<h1 id=draft>50 段試稿</h1><p>左邊是口語稿，右邊是改寫後的書稿。</p>"]
    for number, draft in enumerate(drafts, 1):
        seg = segments[draft["id"]]
        leaf, tags = labels[number]
        said, wrote = seg["verbatim"], draft
        size = lambda t: len(re.sub(r"\s", "", t["q"] + t["a"]))
        note = "　⚠ 有原文語意不清、照留的地方" if "unclear" in draft["flags"] else ""
        note += f"　其他標記：{'、'.join(f for f in draft['flags'] if f != 'unclear')}" if set(draft["flags"]) - {"unclear"} else ""
        note += f"　建議不收：{draft['suggest_exclude']}" if draft["suggest_exclude"] else ""
        page.append(
            f"<article id=s{number}><h3>{number}　{esc(' / '.join(leaves[leaf][0]))}</h3>"
            f"<p class=meta>{seg['answered_on']}　{size(said)} → {size(wrote)} 字{esc(note)}　<code>{seg['id']}</code></p>"
            f"<p>{''.join(f'<span class=tag>{esc(t)}</span>' for t in tags)}</p><div class=cols>"
            + "".join(f"<div><p class=q>{esc(t['q'])}</p><hr><p>{esc(t['a'])}</p></div>" for t in (said, wrote))
            + "</div></article>")
    page.append("<section id=toc>" + md_table((HERE / "build/toc_proposal.md").read_text(encoding="utf-8")) + "</section>")
    page.append(f"<h1 id=tags>標籤表</h1><p>共 {len(names)} 個。「約略段數」是用詞語比對的粗估，實際標記會少很多。</p>")
    for group, rows in groups:
        page.append(f"<h3>{esc(group)}（{len(rows)}）</h3><table><tr><th>標籤<th>定義<th>約略段數<th>同義詞</tr>" + "".join(
            f"<tr><td>{esc(n)}<td>{esc(s)}<td class=n>{rough[n]}<td>{esc('、'.join(w))}</tr>" for n, s, w in rows) + "</table>")
    Path(args.out).write_text("\n".join(page) + "</main></html>", encoding="utf-8")
    print(f"標籤 {len(names)}（{'、'.join(f'{g} {len(r)}' for g, r in groups)}）→ {args.out}")
    print("粗估最少", rough.most_common()[-12:], "\n粗估最多", rough.most_common(12))


if __name__ == "__main__":
    main()
