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


def _segment(seg_id: str, parts: list[dict], tail=None, n: int = 1, seq: int = 1):
    return {
        "id": seg_id, "n": n, "seq": seq,
        "asker": {"name": "甲", "anonymous": False},
        "asked_on": None, "asked_time": None, "answered_on": "2024-02-26",
        "verbatim": {"q": "问", "a": "答"}, "book": {"q": "问", "a": "答", "status": "none", "origin": None,
            "model": None, "rules_version": None, "reviewed_at": None, "checks": None},
        "publish": {"in_book": True, "suggest_exclude": None},
        "toc": {"new": None, "new_order": None, "legacy": None, "legacy_order": None},
        "tags": [], "flags": [], "trad_overrides": [],
        "audio": {"none": not parts, "parts": parts, "tail": tail, "heard_at": None},
        "images": [],
    }


def _write_segment(folder: Path, seg_id: str, parts: list[dict], tail=None):
    _write_segments(folder, [_segment(seg_id, parts, tail)])


def _write_segments(folder: Path, segments: list[dict], audio_files=None):
    files = audio_files or [
        {"file": p["file"], "duration": 2000}
        for s in segments for p in s["audio"]["parts"]
    ]
    seen, uniq = set(), []
    for item in files:
        if item["file"] not in seen:
            seen.add(item["file"])
            uniq.append(item)
    data = {
        "session_id": "2024-02-26-main", "date": "2024-02-26", "source": "main",
        "audio_files": uniq,
        "opening": None, "closing": None,
        "segments": segments,
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "session.json").write_text(canonical.dumps(data, canonical.load_schema("segments")), encoding="utf-8")


def _write_map(path: Path, entries, media_parts=None):
    """entries: [(qid, start, end)] 或 [(qid, start, end, parts)]。"""
    segs = []
    for item in entries:
        qid, start, end = item[:3]
        seg = {"question_id": qid, "start": start, "end": end}
        if len(item) > 3 and item[3] is not None:
            seg["parts"] = item[3]
        segs.append(seg)
    data = {"month": "2024-02", "version": 1, "sessions": [{
        "session_id": "2024-02-26-main", "audio_file": "a.opus", "media_parts": media_parts or [],
        "segments": segs,
    }]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_segments(data: Path) -> list[dict]:
    return json.loads((data / "segments/session.json").read_text(encoding="utf-8"))["segments"]


def test_sync_preview_and_apply(tmp_path):
    data = tmp_path / "qa2_data"
    maps = tmp_path / "audio_map2"
    qid = "question-aaaaaaaaaaaa"
    tail = {"original_end": 100.0, "tier": "A1", "suggested_end": None, "checked_at": None}
    _write_segment(data / "segments", qid, [{"file": "a.opus", "start": 10.0, "end": 100.0}], tail)
    _write_map(maps / "2024-02.json", [(qid, 10.0, 95.5)])
    before = (data / "segments/session.json").read_text(encoding="utf-8")
    preview = sync_maps.sync(data, (maps,), apply=False)
    assert preview["stats"]["changed"] == 1
    assert (data / "segments/session.json").read_text(encoding="utf-8") == before
    done = sync_maps.sync(data, (maps,), apply=True)
    assert done["stats"]["changed"] == 1
    seg = _read_segments(data)[0]
    assert seg["audio"]["parts"][0]["end"] == 95.5
    assert seg["audio"]["tail"]["checked_at"]


def test_sync_multipart_old_map(tmp_path):
    data = tmp_path / "qa2_data"
    maps = tmp_path / "audio_map2"
    qid = "question-bbbbbbbbbbbb"
    _write_segment(data / "segments", qid,
                   [{"file": "a.opus", "start": 10.0, "end": 20.0},
                    {"file": "a.opus", "start": 30.0, "end": 40.0}])
    _write_map(maps / "2024-02.json", [(qid, 10.0, 20.0, [[10.0, 20.0], [30.0, 38.0]])])
    done = sync_maps.sync(data, (maps,), apply=True)
    assert done["stats"]["changed"] == 1 and done["skipped"] == []
    seg = _read_segments(data)[0]
    assert seg["audio"]["parts"] == [
        {"file": "a.opus", "start": 10.0, "end": 20.0},
        {"file": "a.opus", "start": 30.0, "end": 38.0},
    ]


def test_sync_split_group_only_outer_edges(tmp_path):
    data = tmp_path / "qa2_data"
    maps = tmp_path / "audio_map2"
    old_id, first_id, second_id = next(
        (k, v[0], v[1]) for k, v in sync_maps.SPLIT_GROUPS.items() if len(v) == 2
    )
    _write_segments(data / "segments", [
        _segment(first_id, [{"file": "a.opus", "start": 10.0, "end": 50.0}], n=1, seq=1),
        _segment(second_id, [{"file": "a.opus", "start": 50.0, "end": 90.0}], n=2, seq=2),
    ])
    _write_map(maps / "2024-02.json", [(old_id, 12.0, 88.0)])
    preview = sync_maps.sync(data, (maps,), apply=False)
    assert preview["stats"]["changed"] == 2 and preview["skipped"] == []
    done = sync_maps.sync(data, (maps,), apply=True)
    assert done["stats"]["changed"] == 2
    first, second = _read_segments(data)
    assert first["audio"]["parts"][0] == {"file": "a.opus", "start": 12.0, "end": 50.0}
    assert second["audio"]["parts"][0] == {"file": "a.opus", "start": 50.0, "end": 88.0}


def test_sync_merged_old_entries_map_to_parts(tmp_path):
    data = tmp_path / "qa2_data"
    maps = tmp_path / "audio_map2"
    old_first = "question-cccccccccccc"
    old_second = "question-dddddddddddd"
    _write_segment(data / "segments", old_first,
                   [{"file": "a.opus", "start": 10.0, "end": 20.0},
                    {"file": "a.opus", "start": 30.0, "end": 40.0}])
    _write_map(maps / "2024-02.json", [
        (old_first, 10.0, 20.0),
        (old_second, 30.0, 35.0),
    ])
    (data / "legacy_redirects.json").write_text(json.dumps(
        {"anchors": {}, "merged": {old_second: old_first}}, ensure_ascii=False), encoding="utf-8")
    done = sync_maps.sync(data, (maps,), apply=True)
    assert done["stats"]["changed"] == 1 and done["skipped"] == []
    seg = _read_segments(data)[0]
    assert seg["audio"]["parts"] == [
        {"file": "a.opus", "start": 10.0, "end": 20.0},
        {"file": "a.opus", "start": 30.0, "end": 35.0},
    ]


def test_sync_converts_multi_file_timeline(tmp_path):
    data = tmp_path / "qa2_data"
    maps = tmp_path / "audio_map2"
    qid = "question-eeeeeeeeeeee"
    _write_segment(data / "segments", qid, [{"file": "b.opus", "start": 15.0, "end": 80.0}])
    media = [{"audio_file": "a.opus", "duration_est": 1000.0}, {"audio_file": "b.opus", "duration_est": 2000.0}]
    _write_map(maps / "2024-12.json", [(qid, 1015.0, 1075.0)], media)
    done = sync_maps.sync(data, (maps,), apply=True)
    seg = _read_segments(data)[0]
    assert done["stats"]["changed"] == 1
    assert seg["audio"]["parts"][0] == {"file": "b.opus", "start": 15.0, "end": 75.0}
