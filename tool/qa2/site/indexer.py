"""搜尋索引：相鄰兩字（`g`）、同音（`p`）、單字（`u`），各依雜湊分成 256 片。

每行「詞<TAB>高;中;低」。序號依該詞在段落中的份量分三級（提問中出現算兩次），
只夠排出先後，不存確切次數，所以改稿多半不會動到其他詞。
"""
from __future__ import annotations

from collections import Counter

import qtext

LEVELS = {"g": (4, 2), "p": (4, 2), "u": (10, 4)}


def diff(a: str, b: str) -> list[list]:
    """把 a 變成 b 的修改：[[位置, 刪去字數, 補入文字], …]。只需處理零星的轉換差異。"""
    out, i, j = [], 0, 0
    while i < len(a) or j < len(b):
        if i < len(a) and j < len(b) and a[i] == b[j]:
            i, j = i + 1, j + 1
            continue
        for size in range(1, 17):
            found = next(((x, size - x) for x in range(size + 1)
                          if a[i + x:i + x + 4] == b[j + size - x:j + size - x + 4]), None)
            if found:
                break
        x, y = found or (len(a) - i, len(b) - j)
        out.append([i, x, b[j:j + y]])
        i, j = i + x, j + y
    return out


def grams(kind: str, folded: str, tables: qtext.Tables) -> list[str]:
    if kind == "g":
        return qtext.pairs(folded)
    if kind == "p":
        return qtext.sound_pairs(tables.sounds(folded))
    return list(folded)


def build(site) -> dict[str, str]:
    index: dict[str, dict[str, tuple[list, list, list]]] = {k: {} for k in LEVELS}
    for seg in sorted(site.segs, key=lambda s: s.n):
        versions = []
        for v in (0, 2):
            sides = {tuple(site.tables.fold(seg.text[lang][v + k])[0] for k in (0, 1)) for lang in "st"}
            versions += [s for s in sorted(sides) if any(s)]
        for kind, (high, middle) in LEVELS.items():
            weight: Counter = Counter()
            for q, a in versions:
                count = Counter(grams(kind, q, site.tables) * 2 + grams(kind, a, site.tables))
                weight |= count
            for term, w in weight.items():
                level = 0 if w >= high else 1 if w >= middle else 2
                index[kind].setdefault(term, ([], [], []))[level].append(seg.n)

    files = {}
    for kind, terms in index.items():
        shards: dict[str, list[str]] = {f"{i:02x}": [] for i in range(qtext.SHARDS)}
        for term in sorted(terms):
            shards[qtext.shard(term)].append(f"{term}\t{';'.join(map(qtext.pack, terms[term]))}\n")
        files |= {f"data/idx/{kind}/{name}.txt": "".join(rows) for name, rows in shards.items()}
    return files
