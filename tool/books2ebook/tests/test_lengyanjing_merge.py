"""《楞嚴經》超過 120 段的合併規則。

沿用六祖壇經的半句／整句合併，但只對超過 120 段的講次啟用；
合併後段數不超過 130，且段落總字數（去空白）不變。
"""

import re
from collections import Counter

from parsers import _merge_sutra_clauses, _lz_resegment


def _lecture(n, count):
    blocks = [{"kind": "h2", "text": "楞严经（%d）" % n, "lecture": n}]
    for _ in range(count):
        blocks.extend([
            {"kind": "quote", "text": "经文，"},
            {"kind": "para", "text": "讲解。"},
        ])
    return blocks


def _norm(blocks):
    return re.sub(r"\s+", "", "".join(b["text"] for b in blocks))


def test_lengyanjing_merges_only_over_120_to_at_most_130():
    blocks = _lecture(19, 70)
    out = _merge_sutra_clauses(blocks, series="lengyanjing")
    assert len(out) <= 130
    # 合併會把相鄰經文／講解各自集中，順序可變，但字元不得增減。
    assert Counter(_norm(out)) == Counter(_norm(blocks))
    assert _lz_resegment(121, "lengyanjing")
    # 120 段以下的講次由 _merge_sutra_clauses 的段數 gate 保護，見下一測試。


def test_lengyanjing_under_120_is_untouched():
    blocks = _lecture(18, 60)
    assert _merge_sutra_clauses(blocks, series="lengyanjing") == blocks


def test_liuzutanjing_default_scope_is_preserved():
    blocks = _lecture(15, 70)
    assert _merge_sutra_clauses(blocks) == blocks
