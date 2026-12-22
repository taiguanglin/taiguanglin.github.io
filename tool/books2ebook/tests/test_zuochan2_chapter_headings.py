"""《坐禅2》（書 03）章節標題守門——「意识」章不得再消失。

背景（2026-12-22）
------------------
原書印刷樣式不一：各章隔頁的章名是 18pt（FZYANS_DAJW），唯獨「意识」一章的
隔頁章名誤排成 16pt——與「第0X节」小節標題同級。parse_zuochan2 舊邏輯只把
16pt DAJW 且帶「第X节」前綴的行當 h3，其餘整行丟棄 → 電子書缺「意识」章，
「第01节 妄想」以下全部錯掛在上一章「真相」之下。

守門：建置產物 ebook/03.html 的 h2 序列必須與原書目錄一致（10 章），且
「意识」h2 之後才是「第01节 妄想」h3。
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
HTML = ROOT / "ebook" / "03.html"

EXPECTED_H2 = [
    "序章",
    "真相",
    "意识",
    "羯磨",
    "起源",
    "创世",
    "设计",
    "职业",
    "其它",
    "总论",
]


def _h2_titles(html):
    return re.findall(r'<h2 id="s[0-9a-f]+">([^<]+)', html)


def test_zuochan2_h2_sequence():
    if not HTML.exists():
        pytest.skip("ebook/03.html 不存在（未建置）")
    html = HTML.read_text(encoding="utf-8")
    titles = _h2_titles(html)
    assert titles == EXPECTED_H2, f"h2 序列不符：{titles}"


def test_yishi_heading_precedes_wangxiang_h3():
    if not HTML.exists():
        pytest.skip("ebook/03.html 不存在（未建置）")
    html = HTML.read_text(encoding="utf-8")
    i_yishi = html.find('<h2 id="s')
    titles = _h2_titles(html)
    i_yishi = html.find(f">{titles[2]}<") if len(titles) > 2 else -1
    i_wangxiang = html.find("第01节 妄想")
    assert 0 <= i_yishi < i_wangxiang, "「意识」h2 必須在「第01节 妄想」之前"
