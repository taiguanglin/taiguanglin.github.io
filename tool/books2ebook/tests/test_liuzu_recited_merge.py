"""六祖壇經 L15〈無相頌〉前兩首偈：經文與講解各接成一段。

書面排版是「偈1 解1 偈2 解2」，但師父在音檔裡是
「偈1 → 偈2（1303.7–1310.0）→ 一起講解（1310.6–1341.8）」，順序相反。
段落跟播以**文件順序**對音檔，因此必須依音檔接成
「一段經文（兩首偈）＋一段講解（兩段併一）」，否則第 2 首偈的時間會落在
第 1 段講解裡、跟播跳來跳去。其餘偈句（師父念一句講一句）一律不動。

守門：
* 合成區塊（單元層）：只合併 `_LZ_RECITED_TOGETHER` 列的兩組，字元不增減，
  講次開頭那份「全章經文」同樣以該句開頭，**不可**被當成合併目標。
* 建置產物（端到端）：`ebook/09.html` 真的有合併後的段落，且原本的單句段
  已不存在（缺 `ebook/` 時 skip）。
"""

import re

from conftest import book_html
from parsers import _LZ_RECITED_TOGETHER, _merge_recited_together

VERSE1 = "迷人修福不修道，只言修福便是道。"
VERSE2 = "布施供养福无边，心中三恶元来造。"
EXPL1 = "迷闷的人只知道修福，但不修行，都说修福的过程便是修行。"
EXPL2 = "布施和供养的功德、福德都很多，但是心中的三恶——贪、嗔、痴，还一直在造，也就是心中不断地造恶。"
# 講次開頭另有一份全章經文，以同一句開頭（極易被誤認成合併目標）
FULL_TEXT = VERSE1 + VERSE2 + "拟将修福欲灭罪，后世得福罪还在。"


def _norm(blocks):
    return re.sub(r"\s+", "", "".join(b["text"] for b in blocks))


def _blocks(lecture, body):
    return [{"kind": "h2", "text": "坛经（%d）" % lecture, "lecture": lecture}] + body


def test_l15_first_two_verses_are_merged():
    body = [
        {"kind": "quote", "text": FULL_TEXT},                      # 章首全文（不動）
        {"kind": "para", "text": "上一期講到四弘誓願。"},
        {"kind": "quote", "text": VERSE1},
        {"kind": "para", "text": EXPL1},
        {"kind": "quote", "text": VERSE2},
        {"kind": "para", "text": EXPL2},
        {"kind": "quote", "text": "拟将修福欲灭罪，后世得福罪还在。"},
        {"kind": "para", "text": "他們都希望用修福來滅掉已經造的惡業。"},
    ]
    before = _blocks(15, body)
    out = _merge_recited_together(before)

    texts = [b["text"] for b in out]
    assert texts[1] == FULL_TEXT                          # 章首全文沒有被併
    assert texts[3] == VERSE1 + VERSE2                    # 兩首偈接成一段
    assert texts[4] == EXPL1 + EXPL2                      # 兩段講解接成一段
    assert VERSE1 not in texts and VERSE2 not in texts
    assert EXPL1 not in texts and EXPL2 not in texts
    # 後面「念一句講一句」的偈句維持原樣
    assert texts[5:] == ["拟将修福欲灭罪，后世得福罪还在。", "他們都希望用修福來滅掉已經造的惡業。"]
    assert len(out) == len(before) - 2
    assert sorted(_norm(out)) == sorted(_norm(before))     # 字元不增減


def test_other_lectures_untouched():
    body = [
        {"kind": "quote", "text": VERSE1},
        {"kind": "para", "text": EXPL1},
        {"kind": "quote", "text": VERSE2},
        {"kind": "para", "text": EXPL2},
    ]
    for lecture in (14, 16):
        blocks = _blocks(lecture, body)
        assert _merge_recited_together(blocks) == blocks


def test_merge_table_only_targets_lecture_15():
    assert set(_LZ_RECITED_TOGETHER) == {15}


def test_built_ebook_has_merged_verses(ebook_dir):
    html = book_html(ebook_dir, "09")
    # reviewed 講次會注入 data-start／data-end，zero 段也有 data-para-zero；
    # 這些合法屬性不得讓併段守門誤判為「段落不存在」。
    paras = re.findall(r'<p id="p-[^"]+" class="para-block[^"]*"[^>]*>(.*?)</p>', html, re.S)
    sutras = re.findall(r'<div class="sutra-text para-block[^"]*" id="p-[^"]+"[^>]*>(.*?)</div>', html, re.S)
    flat = [re.sub(r"<[^>]+>", "", t) for t in paras + sutras]
    assert VERSE1 + VERSE2 in flat
    assert EXPL1 + EXPL2 in flat
    assert VERSE1 not in flat          # 單句段已被合併
    assert EXPL1 not in flat
