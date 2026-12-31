"""量測每個答疑音檔的實際長度 → `reference/audio_durations.json`。

音檔不在本 repo，量測結果要進版控，匯入才能在沒有音檔的機器上重跑。
"""
from __future__ import annotations

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

from sources import REFERENCE, REPO, load_sessions, session_files


def probe(name: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(REPO / "audio" / name)],
        check=True, capture_output=True, text=True,
    ).stdout
    return round(float(out), 3)


def main() -> None:
    names = sorted({f["file"] for _, s in load_sessions() for f in session_files(s)})
    with ThreadPoolExecutor(8) as pool:
        durations = dict(zip(names, pool.map(probe, names)))
    REFERENCE.mkdir(parents=True, exist_ok=True)
    path = REFERENCE / "audio_durations.json"
    path.write_text(json.dumps(durations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(durations)} 個音檔 → {path.relative_to(REPO)}")


if __name__ == "__main__":
    main()
