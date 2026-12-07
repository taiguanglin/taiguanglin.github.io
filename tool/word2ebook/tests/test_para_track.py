"""09b-para-track.js 的段落點擊行為測試（以 node 執行真正模組）。"""

import shutil
import subprocess
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parent / "para_track_harness.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="需要 node 才能執行 JS harness")
def test_zero_length_paragraph_click_starts_next_playable_paragraph():
    result = subprocess.run(
        ["node", str(HARNESS)], capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
