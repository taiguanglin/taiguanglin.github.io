"""發布版固定 12 章：PDF 條目覆蓋率守門。

stage 2 抽出的每一則 PDF 問答都必須在版控分類結果
（``classified/batch_*.jsonl``）中有紀錄。新 PDF 月份若尚未分類，
stage 3 必須失敗，不能靜默漏掉——否則線上電子書會少幾個月。
"""

import json

import pytest

import gen_classified as gc


def _write_items(path, rows):
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def _write_batches(directory, rows):
    (directory / "batch_001.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def test_unclassified_pdf_item_aborts(monkeypatch, tmp_path):
    build = tmp_path / "build"
    classified = tmp_path / "classified"
    build.mkdir()
    classified.mkdir()
    _write_items(build / "items.jsonl", [{"seq": 1, "qid": "question-new"}])
    _write_batches(classified, [{"i": 2, "ch": 12}])

    monkeypatch.setattr(gc, "BUILD", build)
    monkeypatch.setattr(gc, "CLASSIFIED_DIR", classified)

    with pytest.raises(SystemExit) as exc:
        gc.extract_pdf_items({})
    assert exc.value.code == 1


def test_all_pdf_items_classified_are_merged(monkeypatch, tmp_path):
    build = tmp_path / "build"
    classified = tmp_path / "classified"
    build.mkdir()
    classified.mkdir()
    _write_items(
        build / "items.jsonl",
        [
            {
                "seq": 1,
                "qid": "question-1",
                "aid": "answer-1",
                "q_parts": ["問"],
                "a_parts": ["答"],
                "time": "2025-06-09",
                "who": "某某",
            }
        ],
    )
    _write_batches(classified, [{"i": 1, "ch": 12, "l2": 1, "l3": 13}])

    monkeypatch.setattr(gc, "BUILD", build)
    monkeypatch.setattr(gc, "CLASSIFIED_DIR", classified)

    items = gc.extract_pdf_items({})
    assert len(items) == 1
    assert items[0]["qid"] == "question-1"
    assert items[0]["path"] == "12-01-13"

def test_pdf_merge_group_combines_parts(monkeypatch, tmp_path):
    build = tmp_path / "build"
    classified = tmp_path / "classified"
    build.mkdir()
    classified.mkdir()
    _write_items(
        build / "items.jsonl",
        [
            {"seq": 1, "qid": "question-adece2c8513c", "aid": "answer-882e51fd2ff4",
             "q_parts": ["第一問"], "a_parts": ["第一答"], "time": "2026-01-05", "who": "甲"},
            {"seq": 2, "qid": "question-a0951a205496", "aid": "answer-56a0f25c8663",
             "q_parts": ["第二問"], "a_parts": ["第二答"], "time": "2026-01-05", "who": "甲"},
        ],
    )
    _write_batches(classified, [
        {"i": 1, "ch": 12, "l2": 1, "l3": 9},
        {"i": 2, "ch": 11, "l2": 3, "l3": 2, "l4": 1},
    ])
    monkeypatch.setattr(gc, "BUILD", build)
    monkeypatch.setattr(gc, "CLASSIFIED_DIR", classified)

    items = gc.extract_pdf_items({})
    assert len(items) == 1
    item = items[0]
    assert item["qid"] == "question-adece2c8513c"
    assert item["aid"] == "answer-882e51fd2ff4"
    assert "第一問" in item["q_html"] and "第二問" in item["q_html"]
    assert "第一答" in item["a_html"] and "第二答" in item["a_html"]


def test_word_qa_trim_cuts_duplicate_followup():
    q = ('<div class="question" id="question-992802302559">'
         '<div class="question-text">第一題<br/>在佛经中出现无生法忍</div></div>')
    a = ('<div class="answer" id="answer-d6bb336d4304">'
         '<div class="answer-text">第一答<br/>下一个问题，无生法忍</div></div>')
    q2 = ('<div class="question" id="question-other">'
          '<div class="question-text">保留</div></div>')
    a2 = ('<div class="answer" id="answer-other">'
          '<div class="answer-text">保留</div></div>')
    q_out, a_out = gc.fix_word_pair(q, a)
    assert "第一題" in q_out and "无生法忍" not in q_out
    assert "第一答" in a_out and "下一个问题" not in a_out
    assert gc.fix_word_pair(q2, a2) == (q2, a2)
