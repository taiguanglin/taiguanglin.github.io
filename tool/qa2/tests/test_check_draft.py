"""draft/check_draft.py：數字寫法不同不算新增數字，真的多出數字要擋下；內容都是虛構的。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "draft"))
import check_draft  # noqa: E402


def fails(source, book):
    segment = {"verbatim": {"q": "", "a": source}, "asker": {"name": ""}}
    return check_draft.check(segment, "", book)[0]


@pytest.mark.parametrize("source, book", [
    ("孩子初三十六岁", "孩子初三，十六岁"),
    ("过了5百年", "过了五百年"),
    ("大约36万亿", "大约三十六万亿"),
    ("5千万人", "五千万人"),
    ("5,000万人", "五千万人"),
    ("次有500百", "次有五百"),
    ("花了一两、百块", "花了一两百块"),
])
def test_same_number_written_differently(source, book):
    assert fails(source, book) == []


@pytest.mark.parametrize("source, book", [
    ("孩子三十六岁", "孩子十六岁"),
    ("过了5百年", "过了五千年"),
    ("大约36万", "大约三十六万亿"),
])
def test_changed_number_fails(source, book):
    assert any("新增數字" in f for f in fails(source, book))


def test_zha_is_not_traditional():
    assert fails("哪吒的故事", "哪吒的故事") == []
