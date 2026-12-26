"""refine_onsets.refine_guard 的守門測試。

背景（2026-12-26 AI 導向文件稽核）：audio_map2/AGENTS.md 用 2024-06…12
七個月的逐月實驗記錄下一條規則——「合併錨點覆蓋率 >85% 的月份不要跑
refine_onsets」。該規則過去只是文字，2026-10-03 在 2024-11／12 又各踩一次
（06：7→13 … 12：8→18）。文件最終結論「2024-06 起預設不跑」原先是建議；
本檔把白名單制（2024-03/04/05 以外拒跑）釘進 pytest，
--allow-high-coverage 是唯一出口。
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "audio_map2" / "tools" / "refine_onsets.py"


def _load():
    spec = importlib.util.spec_from_file_location("_refine_onsets", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_refine_onsets"] = mod
    spec.loader.exec_module(mod)
    return mod


def _synth_data(n_seg=10):
    return {"sessions": [{"session_id": "s", "segments": [
        {"index": i, "start": 10.0 * i} for i in range(1, n_seg + 1)]}]}


def test_guard_blocks_when_coverage_over_cap(tmp_path):
    mod = _load()
    ov = tmp_path / "ov.json"
    ov.write_text(json.dumps({f"s|#{i}": 1.0 * i for i in range(1, 10)}))  # 9/10 = 90%
    msg = mod.refine_guard(_synth_data(10), "TEST", ov_path=ov)
    assert msg is not None and "ABORT" in msg
    assert "--allow-high-coverage" in msg and "白名單" in msg


def test_guard_denies_untested_month_even_at_low_coverage(tmp_path):
    """預設拒絕制：未實證過的月份，覆蓋率再低也要顯式繞過。"""
    mod = _load()
    ov = tmp_path / "ov.json"
    ov.write_text(json.dumps({f"s|#{i}": 1.0 * i for i in range(1, 9)}))  # 8/10 = 80%
    assert mod.refine_guard(_synth_data(10), "TEST", ov_path=ov) is not None


def test_guard_forced_bypasses(tmp_path):
    mod = _load()
    ov = tmp_path / "ov.json"
    ov.write_text(json.dumps({f"s|#{i}": 1.0 * i for i in range(1, 10)}))
    assert mod.refine_guard(_synth_data(10), "TEST", ov_path=ov, forced=True) is None


def test_guard_denies_untested_month_without_overrides(tmp_path):
    mod = _load()
    assert mod.refine_guard(_synth_data(10), "TEST",
                            ov_path=tmp_path / "absent.json") is not None


def test_documented_high_coverage_month_is_blocked():
    """實證回歸：文件記載 2024-11（人名覆蓋 89.5%）套 refine 後 7→14，必須擋。"""
    mod = _load()
    data = json.load(open(ROOT / "audio_map2" / "2024-11.json", encoding="utf-8"))
    msg = mod.refine_guard(data, "2024-11")
    assert msg is not None


def test_documented_harmful_month_2024_12_is_blocked():
    """文件記載 2024-12 套 refine 後 8→18（第六次有害），必須擋。"""
    mod = _load()
    data = json.load(open(ROOT / "audio_map2" / "2024-12.json", encoding="utf-8"))
    assert mod.refine_guard(data, "2024-12") is not None


def test_documented_low_coverage_month_is_allowed():
    """2024-03 是文件記載 refine 有用的月份（低覆蓋），guard 必須放行。"""
    mod = _load()
    data = json.load(open(ROOT / "audio_map2" / "2024-03.json", encoding="utf-8"))
    assert mod.refine_guard(data, "2024-03") is None


def test_whitelist_months_2024_04_and_05_are_allowed():
    """文件記載 04（191 人名錨＋25 精修）、05 有用——白名單必須含它們。"""
    mod = _load()
    assert set(mod.PROVEN_USEFUL_MONTHS) == {"2024-03", "2024-04", "2024-05"}


def test_cli_exits_2_on_high_coverage_month():
    """CLI 端到端：高覆蓋月份直接 exit 2，不產出檔案。"""
    out = Path("/tmp/_refine_guard_should_not_exist.json")
    if out.exists():
        out.unlink()
    r = subprocess.run(
        [sys.executable, str(TOOL), "--month", "2024-11", "--out", str(out)],
        capture_output=True, text=True, cwd=ROOT,
    )
    assert r.returncode == 2, r.stdout + r.stderr
    assert "ABORT" in r.stdout
    assert not out.exists()
