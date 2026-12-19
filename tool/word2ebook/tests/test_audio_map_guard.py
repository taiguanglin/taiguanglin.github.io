"""Tests for audio-map ID validation and fail-fast duplicate guards."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.audio_map_guard import (
    AudioMapConflictError,
    base_stable_id,
    validate_audio_map2_records,
    validate_pdf_records,
)
from core.audio_map_injector import _base_id, _load_word_maps, load_maps


class TestBaseStableId:
    def test_strips_real_suffix(self):
        assert base_stable_id("question-abcdef123456-2") == "question-abcdef123456"
        assert base_stable_id("answer-abcdef123456-3") == "answer-abcdef123456"
        assert _base_id("question-aaa-2") == "question-aaa"

    def test_does_not_strip_all_numeric_hash(self):
        # 12 位全數字 hash 不是「question 的 -977776 後綴」。
        assert base_stable_id("question-917197977776") == "question-917197977776"
        assert _base_id("question-917197977776") == "question-917197977776"

    def test_preserves_non_numeric_id(self):
        assert base_stable_id("question-orphan-abc") == "question-orphan-abc"
        assert base_stable_id(None) is None


class TestPdfMapGuard:
    def test_unique_qids_pass(self):
        validate_pdf_records([
            ("question-a", "2025-06.json 2025-06-12#1"),
            ("question-b", "2025-06.json 2025-06-12#2"),
        ])

    def test_duplicate_qid_rejected_with_locations(self):
        with pytest.raises(AudioMapConflictError) as exc:
            validate_pdf_records([
                ("question-dup", "2025-06.json 2025-06-12#1"),
                ("question-dup", "2025-07.json 2025-07-01#2"),
            ])
        msg = str(exc.value)
        assert "question-dup" in msg
        assert "2025-06.json" in msg and "2025-07.json" in msg


class TestWordMapGuard:
    def test_two_part_group_duplicates_are_legacy_compatible(self):
        seg = {
            "chapter_question_ids": ["question-a"],
            "chapter_answer_ids": ["answer-a"],
            "two_part_group": "question-a",
        }
        validate_audio_map2_records([
            ("file.json 2024-02-15#19", seg),
            ("file.json 2024-02-15#50", seg),
        ])

    def test_same_qid_distinct_answer_ids_allowed(self):
        validate_audio_map2_records([
            ("file.json 2024-02-15#1", {
                "chapter_question_ids": ["question-a"],
                "chapter_answer_ids": ["answer-a"],
            }),
            ("file.json 2024-02-15#2", {
                "chapter_question_ids": ["question-a"],
                "chapter_answer_ids": ["answer-b"],
            }),
        ])

    def test_same_qid_same_answer_without_two_part_rejected(self):
        with pytest.raises(AudioMapConflictError, match="question-dup"):
            validate_audio_map2_records([
                ("2024-02.json 2024-02-14#3", {
                    "chapter_question_ids": ["question-dup"],
                    "chapter_answer_ids": ["answer-base"],
                }),
                ("2024-02.json 2024-02-15#48", {
                    "chapter_question_ids": ["question-dup"],
                    "chapter_answer_ids": ["answer-base"],
                }),
            ])

    def test_duplicate_answer_id_cross_session_rejected(self):
        with pytest.raises(AudioMapConflictError, match="answer-dup"):
            validate_audio_map2_records([
                ("2024-04.json 2024-04-24#2", {
                    "chapter_question_ids": ["question-b"],
                    "chapter_answer_ids": ["answer-dup"],
                }),
                ("2024-04.json 2024-04-25#7", {
                    "chapter_question_ids": ["question-a", "question-b"],
                    "chapter_answer_ids": ["answer-a", "answer-dup"],
                }),
            ])


def _write_map(tmp_path: Path, segments):
    payload = {
        "month": "2024-03",
        "sessions": [{
            "session_id": "2024-03-01-main",
            "date": "2024-03-01",
            "audio_file": "2024年3月1日Tai師父答疑.opus",
            "segments": segments,
        }],
    }
    (tmp_path / "2024-03.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


def _seg(qid, aid, index, start, end, group=None):
    seg = {
        "index": index,
        "chapter_question_ids": [qid],
        "chapter_answer_ids": [aid],
        "start": start,
        "end": end,
        "start_label": f"00:00:{start:06.3f}",
        "end_label": f"00:00:{end:06.3f}",
        "meta": {"lastPlayed": "2026-12-19 10:00"},
    }
    if group:
        seg["two_part_group"] = group
    return seg


def test_loader_rejects_ambiguous_duplicate_qid(tmp_path):
    # Same qid + same answer id and no two_part_group: ambiguous duplicate.
    _write_map(tmp_path, [
        _seg("question-dup", "answer-one", 1, 10.0, 20.0),
        _seg("question-dup", "answer-one", 2, 30.0, 40.0),
    ])
    with pytest.raises(AudioMapConflictError, match="question-dup"):
        _load_word_maps(tmp_path)


def test_loader_joins_legacy_two_part_group(tmp_path):
    _write_map(tmp_path, [
        _seg("question-a", "answer-a", 1, 10.0, 20.0, group="question-a"),
        _seg("question-a", "answer-a", 2, 30.0, 40.0, group="question-a"),
    ])
    by_qid, by_answer = _load_word_maps(tmp_path)
    assert by_qid["question-a"]["start"] == 10.0
    assert by_qid["question-a"]["parts"] == [(10.0, 20.0), (30.0, 40.0)]
    assert by_answer["answer-a"]["parts"] == [(10.0, 20.0), (30.0, 40.0)]


def test_pdf_loader_rejects_duplicate_qid(tmp_path):
    payload = {
        "sessions": [{
            "section_id": "sec",
            "date": "2025-06-12",
            "segments": [
                {"index": 1, "question_id": "question-dup", "start": 10.0, "end": 20.0},
                {"index": 2, "question_id": "question-dup", "start": 30.0, "end": 40.0},
            ],
        }],
    }
    (tmp_path / "2025-06.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )
    with pytest.raises(AudioMapConflictError, match="question-dup"):
        load_maps(tmp_path)


def test_date_supplement_does_not_strip_numeric_hash(monkeypatch):
    from core import date_supplement

    dates = {
        "question-abcdef123456": "2024-01-01",
        "question-917197977776": "2024-02-02",
    }
    monkeypatch.setattr(date_supplement, "_load", lambda: dates)
    assert date_supplement.lookup_date("question-917197977776") == "2024-02-02"
    assert date_supplement.lookup_date("question-abcdef123456-2") == "2024-01-01"
