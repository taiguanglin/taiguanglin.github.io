"""extract._TYPO_LINE_FIXES（來源 PDF 印刷錯字建置期修正表）單元測試。"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from extract import apply_typo_line_fixes  # noqa: E402


def test_ziji_vs_chengyu():
    # 右腿自已掉下去 → 自己；成語「不能自已」不動
    assert apply_typo_line_fixes("右腿自已掉下去很多") == "右腿自己掉下去很多"
    assert apply_typo_line_fixes("在梦里哭的不能自已特别伤心") == "在梦里哭的不能自已特别伤心"


def test_duixiang_vs_dui_xiang():
    # 报复对像 → 对象；「对＋像我这样的人」不動
    assert apply_typo_line_fixes("这叫“报复对像存在于这个世界的执着”") == (
        "这叫“报复对象存在于这个世界的执着”"
    )
    assert apply_typo_line_fixes("对像我这样的人来说，我每天只是") == (
        "对像我这样的人来说，我每天只是"
    )


def test_jin_gang_jing_fen_name():
    assert apply_typo_line_fixes("威仪寂净分第二十九") == "威仪寂静分第二十九"


def test_lengqie_hengyan_quote_rare_chars():
    assert apply_typo_line_fixes("恶见分别习氯所熏") == "恶见分别习气所熏"
    assert apply_typo_line_fixes("是名靳陀含") == "是名斯陀含"


def test_liuzutanjing_sancan():
    assert apply_typo_line_fixes("是慧可、僧灿、道信、弘忍到惠能") == (
        "是慧可、僧璨、道信、弘忍到惠能"
    )


def test_misc_rare_chars():
    assert apply_typo_line_fixes("练青跬趴") == "练青蛙趴"
    assert apply_typo_line_fixes("知道应该根椐个人的情况") == "知道应该根椐个人的情况".replace("根椐", "根据")
    assert apply_typo_line_fixes("修练贵在每天坚持") == "修炼贵在每天坚持"
    assert apply_typo_line_fixes("感到发慌和烦燥") == "感到发慌和烦躁"
    assert apply_typo_line_fixes("徜若衣食往行都想着阿弥陀佛") == "倘若衣食往行都想着阿弥陀佛"


def test_huibao_le_wang():
    # 「了」為句末助詞，非「瞭望」（2026-12-22 使用者裁定）
    assert apply_typo_line_fixes("汇报了望您给点评下。当我注意力比") == (
        "汇报了，望您给点评下。当我注意力比"
    )
