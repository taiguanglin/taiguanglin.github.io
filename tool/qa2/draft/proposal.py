#!/usr/bin/env python3
"""檢查新目錄提案，並估算各末端節點的段數。

    proposal.py [--md OUT.md]

讀 `toc_proposal.txt`（格式見檔頭）。有舊節點沒去處、重複收錄、範本節點漏列時 exit 1。
段數是估計：範本段落用既有位置，其餘依舊目錄推算，不是逐段歸類的結果。
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOW, HIGH = 10, 60


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def parse(text, new_nodes):
    """回傳 [{path, title, scope, sources: [(prefix, share)], fixed}]，只含末端節點。"""
    rows, stack = [], []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        depth = (len(line) - len(line.lstrip())) // 2
        title, *rest = [part.strip() for part in line.split("|")]
        fixed = title[1:] if title.startswith("@") else None
        if fixed:
            if fixed not in new_nodes:
                raise SystemExit(f"第 {number} 行：沒有範本節點 {fixed}")
            names, node = [], new_nodes[fixed]
            while node:
                names.insert(0, node["title"])
                node = new_nodes.get(node["parent"])
            path = names
        else:
            stack = stack[:depth] + [title]
            path = list(stack)
        if not rest:
            continue
        scope, source = (rest + [""])[:2]
        sources = []
        for item in source.split():
            prefix, _, share = item.partition("*")
            sources.append((prefix, float(share or 1)))
        rows.append({"line": number, "path": path, "scope": scope, "sources": sources, "fixed": fixed})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--md")
    args = parser.parse_args()

    new_nodes = {n["id"]: n for n in load(ROOT / "qa2_data/toc/new.json")["nodes"]}
    legacy = {n["id"]: n for n in load(ROOT / "qa2_data/toc/legacy.json")["nodes"]}
    excel = load(ROOT / "tool/qa2/migrate/reference/excel_new_toc.json")
    rows = parse((HERE / "toc_proposal.txt").read_text(encoding="utf-8"), new_nodes)
    errors = []

    share = defaultdict(float)
    owners = defaultdict(list)
    for row in rows:
        for prefix, part in row["sources"]:
            if prefix not in legacy:
                errors.append(f"第 {row['line']} 行：沒有舊節點 {prefix}")
            share[prefix] += part
            owners[prefix].append((row, part))
    errors += [f"{p} 合計 {v:g}，應為 1" for p, v in share.items() if abs(v - 1) > 1e-6]
    errors += [f"路徑重複：{' / '.join(p)}" for p, c in Counter(tuple(r["path"]) for r in rows).items() if c > 1]
    parents = {n["parent"] for n in new_nodes.values()}
    listed = {r["fixed"] for r in rows}
    errors += [f"範本節點漏列：{i}" for i in new_nodes if i.startswith("t-xiaoye-") and i not in parents and i not in listed]

    def resolve(node):
        while node and node not in owners:
            node = legacy[node]["parent"]
        return owners.get(node, [])

    fixed = {r["fixed"]: r for r in rows if r["fixed"]}
    count, template, origin, lost = defaultdict(float), Counter(), defaultdict(Counter), Counter()
    for file in sorted((ROOT / "qa2_data/segments").glob("*.json")):
        for seg in load(file)["segments"]:
            toc = seg["toc"]
            if toc["new"]:
                targets = [(fixed[toc["new"]], 1)] if toc["new"] in fixed else []
                template[toc["new"]] += 1
            else:
                targets = resolve(toc["legacy"])
            if not targets:
                lost[toc["new"] or toc["legacy"]] += 1
            for row, part in targets:
                count[row["line"]] += part
                if seg["id"] in excel:
                    origin[row["line"]]["／".join(p[2:] for p in excel[seg["id"]])] += part
    known = {k for k in lost if k is None}
    errors += [f"沒有去處：{k} {legacy.get(k, {}).get('title', '')} {v} 段" for k, v in lost.items() if k not in known]

    sizes = Counter()
    lines = ["# 新目錄提案", "", "段數為估計值，逐段歸類後會變動。", ""]
    shown = []
    for row in rows:
        size = round(count[row["line"]])
        sizes[row["path"][0]] += size
        head = row["path"][:-1]
        for depth, name in enumerate(head):
            if shown[:depth + 1] != head[:depth + 1]:
                lines += ["", "#" * (depth + 2) + " " + name, ""]
        if len(shown) > len(head) and shown[:len(head)] == head:
            lines += ["", "#" * (len(head) + 1) + " " + head[-1] + "（續）", ""]
        if shown != head:
            lines += ["| 節 | 收錄範圍與歸屬規則 | 估計段數 | 主要對應的 Excel 新目錄 |", "|---|---|---:|---|"]
        shown = head
        top = [name for name, n in origin[row["line"]].most_common(2) if n >= 3]
        mark = "" if LOW <= size <= HIGH else " ⚠" if size > HIGH else " ▽"
        lines.append(f"| {row['path'][-1]} | {row['scope']} | {size}{mark} | {'<br>'.join(top)} |")
        if mark:
            print(f"{size:4d}{mark} {' / '.join(row['path'])}")
    print(f"末端節點 {len(rows)}，合計 {sum(sizes.values())}；", dict(sizes), "；沒有舊目錄", sum(lost[k] for k in known))
    if args.md:
        Path(args.md).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("→", args.md)
    for error in errors:
        print("錯誤", error)
    sys.exit(bool(errors))


if __name__ == "__main__":
    main()
