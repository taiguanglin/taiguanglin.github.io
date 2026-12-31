"""搜尋用的文字處理：字形統一、拼音、相鄰兩字、分片雜湊、序號壓縮。

`assets/text.js` 是同一套規則的 JavaScript 版。兩邊讀同一份對照表
（`tables/*.json`），並以 `tests/fixtures/site_text_cases.json` 驗證結果相同。
"""
from __future__ import annotations

import json
from pathlib import Path

TABLES = Path(__file__).resolve().parent / "tables"
SHARDS = 256
# 序號差以 32 進位寫成文字：前 32 個字元表示「還有下一位」，後 32 個表示「結束」。
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-_"


class Tables:
    def __init__(self, fold: dict, pinyin: dict):
        self.map = {c: row[0] for row in fold["rows"] for c in row[1:]}
        self.keep = fold["keep"]
        self.syllable = {c: row[0] for row in pinyin["rows"] for c in row[1]}

    @classmethod
    def load(cls, variants: dict[str, str] | None = None) -> "Tables":
        return cls(fold_table(variants), read(TABLES / "pinyin.json"))

    def fold(self, text: str) -> tuple[str, list[int]]:
        """回傳統一字形後的文字，以及每個字在原文的位置。"""
        out, at = [], []
        for i, c in enumerate(text):
            c = self.map.get(c, c)
            code = ord(c)
            if any(lo <= code <= hi for lo, hi in self.keep):
                out.append(c)
                at.append(i)
        return "".join(out), at

    def sounds(self, folded: str) -> list[str]:
        return [self.syllable.get(c, c) for c in folded]


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fold_table(variants: dict[str, str] | None = None) -> dict:
    """內建對照表，加上 `search_synonyms.json` 補充的異體字。"""
    table = read(TABLES / "fold.json")
    if variants:
        flat = {c: row[0] for row in table["rows"] for c in row[1:]}
        for source, target in variants.items():
            target = flat.get(target, target)
            flat[source] = target
            for c in [c for c, t in flat.items() if t == source]:
                flat[c] = target
            flat.pop(target, None)
        table["rows"] = group(flat)
    return table


def group(flat: dict[str, str]) -> list[str]:
    """{來源: 目標} → 每列「目標＋各來源」，依碼位排序。"""
    rows: dict[str, list[str]] = {}
    for source, target in flat.items():
        rows.setdefault(target, []).append(source)
    return [t + "".join(sorted(rows[t])) for t in sorted(rows)]


def pairs(folded: str) -> list[str]:
    return [folded[i:i + 2] for i in range(len(folded) - 1)]


def sound_pairs(sounds: list[str]) -> list[str]:
    return [f"{a}'{b}" for a, b in zip(sounds, sounds[1:])]


def shard(term: str) -> str:
    h = 2166136261
    for c in term:
        h = ((h ^ ord(c)) * 16777619) & 0xFFFFFFFF
    return f"{(h ^ (h >> 16)) % SHARDS:02x}"


def pack(numbers: list[int]) -> str:
    """遞增序號 → 相鄰差的文字表示。"""
    out, last = [], 0
    for n in numbers:
        d, last = n - last, n
        digits = [DIGITS[32 + d % 32]]
        d //= 32
        while d:
            digits.append(DIGITS[d % 32])
            d //= 32
        out.append("".join(reversed(digits)))
    return "".join(out)


def unpack(text: str) -> list[int]:
    out, last, acc = [], 0, 0
    for c in text:
        v = DIGITS.index(c)
        acc = acc * 32 + v % 32
        if v >= 32:
            last += acc
            out.append(last)
            acc = 0
    return out
