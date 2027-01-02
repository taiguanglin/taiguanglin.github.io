"""結尾修剪的套用、還原與檢查。"""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "audio_tail"))
import apply as tail  # noqa: E402

DATA = ROOT.parents[1] / "qa2_data/segments"
SESSION = "2024-02-26-main"


@pytest.fixture
def folder(tmp_path):
    """乾淨副本：把正式資料已套用的 tail（含 checked_at）還原成未套用狀態。"""
    shutil.copy(DATA / f"{SESSION}.json", tmp_path)
    path = tmp_path / f"{SESSION}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for seg in data["segments"]:
        tail_data = seg["audio"]["tail"]
        if tail_data:
            seg["audio"]["parts"][-1]["end"] = tail_data["original_end"]
            seg["audio"]["tail"] = None
    tail.save(path, data)
    return tmp_path


def segments(folder):
    return json.loads((folder / f"{SESSION}.json").read_text(encoding="utf-8"))["segments"]


def candidates(folder, cut=0.1):
    rows = []
    for seg in segments(folder):
        if seg["audio"]["parts"]:
            last = seg["audio"]["parts"][-1]
            rows.append({"id": seg["id"], "file": last["file"], "start": last["start"], "old_end": last["end"],
                         "end": round(last["end"] - cut, 3), "tier": "A1", "suggested": None})
    return rows


def test_apply_check_revert(folder):
    before = (folder / f"{SESSION}.json").read_text(encoding="utf-8")
    rows = candidates(folder)
    assert tail.apply(folder, rows) == {"A1": len(rows)}
    once = (folder / f"{SESSION}.json").read_text(encoding="utf-8")
    assert tail.check(folder)[0] == []
    tail.apply(folder, rows)
    assert (folder / f"{SESSION}.json").read_text(encoding="utf-8") == once
    assert tail.revert(folder) == len(rows)
    assert (folder / f"{SESSION}.json").read_text(encoding="utf-8") == before


def test_only_last_part_changes(folder):
    before = {s["id"]: s["audio"]["parts"] for s in segments(folder)}
    tail.apply(folder, candidates(folder))
    many = [s for s in segments(folder) if len(s["audio"]["parts"]) > 1]
    assert many
    for seg in many:
        assert seg["audio"]["parts"][:-1] == before[seg["id"]][:-1]


def test_confirmed_and_stale_are_left_alone(folder):
    rows = candidates(folder)
    data = json.loads((folder / f"{SESSION}.json").read_text(encoding="utf-8"))
    seg = next(s for s in data["segments"] if s["id"] == rows[0]["id"])
    seg["audio"]["tail"] = {"original_end": rows[0]["old_end"], "tier": "R", "suggested_end": None, "checked_at": "2027-01-01 09:00"}
    tail.save(folder / f"{SESSION}.json", data)
    rows[1]["start"] += 1
    result = tail.apply(folder, rows)
    assert result["使用者已確認，略過"] == result["起訖已改，候選值過期"] == 1


def test_check_finds_missing_and_bad_end(folder):
    assert any("尚未分級" in e for e in tail.check(folder)[0])
    rows = candidates(folder)
    rows[0]["end"] = rows[0]["start"] - 1
    tail.apply(folder, rows)
    assert any("不在起點與原結尾之間" in e for e in tail.check(folder)[0])
