"""audio_map/audio_map2 → qa2_data 時間同步腳本測試。"""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "schema"))
import canonical  # noqa: E402

spec = importlib.util.spec_from_file_location("_sync_from_maps", ROOT / "audio_tail/sync_from_maps.py")
sync_maps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_maps)


def _write_segment(folder: Path, seg_id: str, parts: list[dict], tail=None):
    data = {
        "session_id": "2024-02-26-main", "date": "2024-02-26", "source": "main",
        "audio_files": [{"file": p["file"], "duration": 2000} for p in parts],
        "opening": None, "closing": None,
        "segments": [{
            "id": seg_id, "n": 1, "seq": 1,
            "asker": {"name": "甲", "anonymous": False},
            "asked_on": None, "asked_time": None, "answered_on": "2024-02-26",
            "verbatim": {"q": "问", "a": "答"}, "book": {"q": "问", "a": "答", "status": "none", "origin": None,
                "model": None, "rules_version": None, "reviewed_at": None, "checks": None},
            "publish": {"in_book": True, "suggest_exclude": None},
            "toc": {"new": None, "new_order": None, "legacy": None, "legacy_order": None},
            "tags": [], "flags": [], "trad_overrides": [],
            "audio": {"none": False, "parts": parts, "tail": tail, "heard_at": None},
            "images": [],
        }],
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "session.json").write_text(canonical.dumps(data, canonical.load_schema("segments")), encoding="utf-8")


def _write_map(path: Path, qid: str, start: float, end: float, media_parts=None):
    data = {"month": "2024-02", "version": 1, "sessions": [{
        "session_id": "2024-02-26-main", "audio_file": "a.opus", "media_parts": media_parts or [],
        "segments": [{"question_id": qid, "start": start, "end": end}],
    }]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def test_sync_preview_and_apply(tmp_path):
    data = tmp_path / "qa2_data"
    maps = tmp_path / "audio_map2"
    qid = "question-aaaaaaaaaaaa"
    tail = {"original_end": 100.0, "tier": "A1", "suggested_end": None, "checked_at": None}
    _write_segment(data / "segments", qid, [{"file": "a.opus", "start": 10.0, "end": 100.0}], tail)
    _write_map(maps / "2024-02.json", qid, 10.0, 95.5)
    before = (data / "segments/session.json").read_text(encoding="utf-8")
    preview = sync_maps.sync(data, (maps,), apply=False)
    assert preview["stats"]["changed"] == 1
    assert (data / "segments/session.json").read_text(encoding="utf-8") == before
    done = sync_maps.sync(data, (maps,), apply=True)
    assert done["stats"]["changed"] == 1
    seg = json.loads((data / "segments/session.json").read_text(encoding="utf-8"))["segments"][0]
    assert seg["audio"]["parts"][0]["end"] == 95.5
    assert seg["audio"]["tail"]["checked_at"]


def test_sync_skips_split_and_multipart(tmp_path):
    data = tmp_path / "qa2_data"
    maps = tmp_path / "audio_map2"
    split_id = next(iter(sync_maps.SPLIT_DIFF))
    _write_segment(data / "segments", split_id, [{"file": "a.opus", "start": 10.0, "end": 100.0}])
    multi_id = "question-bbbbbbbbbbbb"
    # 第二段替換成 multi-part：用同一場次 append 不了，另建資料夾較簡單
    data2 = tmp_path / "qa2_data2"
    _write_segment(data2 / "segments", multi_id,
                   [{"file": "a.opus", "start": 10.0, "end": 50.0}, {"file": "a.opus", "start": 60.0, "end": 90.0}])
    _write_map(maps / "2024-02.json", split_id, 10.0, 100.0)
    maps2 = tmp_path / "audio_map2_b"
    _write_map(maps2 / "2024-02.json", multi_id, 10.0, 90.0)
    done = sync_maps.sync(data, (maps,), apply=True)
    assert done["stats"]["skipped_split"] == 1 and done["changed"] == []
    done2 = sync_maps.sync(data2, (maps2,), apply=True)
    assert done2["stats"]["skipped_split"] == 1 and done2["changed"] == []


def test_sync_converts_multi_file_timeline(tmp_path):
    data = tmp_path / "qa2_data"
    maps = tmp_path / "audio_map2"
    qid = "question-cccccccccccc"
    _write_segment(data / "segments", qid, [{"file": "b.opus", "start": 15.0, "end": 80.0}])
    media = [{"audio_file": "a.opus", "duration_est": 1000.0}, {"audio_file": "b.opus", "duration_est": 2000.0}]
    _write_map(maps / "2024-12.json", qid, 1015.0, 1075.0, media)
    done = sync_maps.sync(data, (maps,), apply=True)
    seg = json.loads((data / "segments/session.json").read_text(encoding="utf-8"))["segments"][0]
    assert done["stats"]["changed"] == 1
    assert seg["audio"]["parts"][0] == {"file": "b.opus", "start": 15.0, "end": 75.0}
