"""Audio-map integrity guards and regression checks for migrated data."""

from __future__ import annotations

import json

import pytest

import extract as stage2_extract
import gen_classified as gc
from core.audio_map_guard import AudioMapConflictError
from core.audio_map_injector import (
    load_word_answer_maps_from_audio_map2,
    load_word_maps_from_audio_map2,
)


def _write_pdf_map(directory, segments):
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "month": "2025-06",
        "sessions": [{
            "session_id": "2025-06-12-main",
            "date": "2025-06-12",
            "audio_file": "2025年6月12日Tai師父答疑.opus",
            "segments": segments,
        }],
    }
    (directory / "2025-06.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


def _pdf_seg(qid, index, start, end):
    return {
        "index": index,
        "question_id": qid,
        "start": start,
        "end": end,
        "start_label": "00:00:10.000",
        "end_label": "00:00:20.000",
    }


def test_stage2_rejects_duplicate_pdf_question_id(monkeypatch, tmp_path):
    map_dir = tmp_path / "audio_map"
    _write_pdf_map(map_dir, [
        _pdf_seg("question-dup", 1, 10.0, 20.0),
        _pdf_seg("question-dup", 2, 30.0, 40.0),
    ])
    monkeypatch.setattr(stage2_extract, "AUDIO_DIR", map_dir)
    with pytest.raises(AudioMapConflictError, match="question-dup"):
        stage2_extract.load_audio_map()


def test_stage3_rejects_duplicate_pdf_question_id(monkeypatch, tmp_path):
    map_dir = tmp_path / "audio_map"
    _write_pdf_map(map_dir, [
        _pdf_seg("question-dup", 1, 10.0, 20.0),
        _pdf_seg("question-dup", 2, 30.0, 40.0),
    ])
    monkeypatch.setattr(gc, "_AUDIO_MAP_DIR", map_dir)
    with pytest.raises(AudioMapConflictError, match="question-dup"):
        gc.load_audio_map_for_play()


def test_audio_for_does_not_fall_back_to_base_id():
    qmap = {
        "question-aaa": {
            "file": "x.opus", "start": 1.0, "end": 2.0, "sl": "", "el": "",
        }
    }
    assert stage2_extract.audio_for("question-aaa", qmap) is qmap["question-aaa"]
    assert stage2_extract.audio_for("question-aaa-2", qmap) is None


def test_repo_maps_pass_all_guards(repo_root):
    pdf_map = stage2_extract.load_audio_map()
    assert pdf_map
    play_map = gc.load_audio_map_for_play()
    assert play_map
    word_maps = load_word_maps_from_audio_map2(repo_root / "audio_map2")
    answer_maps = load_word_answer_maps_from_audio_map2(repo_root / "audio_map2")
    assert word_maps and answer_maps


@pytest.mark.parametrize(
    "qid, aid",
    [
        ("question-a62175a00bf3-2", "answer-1f8e8f54ae3c"),
        ("question-e0e6dbbb1889-2", "answer-bb0981284bfc"),
        ("question-0f5e7dc35062-2", "answer-207ffcda281a"),
        ("question-f1d99ca0f31f-2", "answer-71324a89f47d"),
    ],
)
def test_migrated_suffixed_word_qids_resolve_to_second_card(
    repo_root, qid, aid
):
    found = None
    for path in sorted((repo_root / "audio_map2").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for session in data.get("sessions", []):
            for seg in session.get("segments", []):
                if qid in (seg.get("chapter_question_ids") or []):
                    found = seg
    assert found is not None, qid
    assert aid in (found.get("chapter_answer_ids") or [])


def test_removed_cross_date_duplicate_link(repo_root):
    data = json.loads(
        (repo_root / "audio_map2" / "2024-04.json").read_text(encoding="utf-8")
    )
    for session in data.get("sessions", []):
        if session.get("date") == "2024-04-25":
            seg = next(s for s in session["segments"] if s.get("index") == 7)
            assert seg["chapter_question_ids"] == ["question-2f127a5f0b9a"]
            assert seg["chapter_answer_ids"] == ["answer-a181fabf7b49"]
            return
    pytest.fail("2024-04-25#7 segment not found")
