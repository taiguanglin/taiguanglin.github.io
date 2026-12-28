#!/usr/bin/env python3
"""一鍵重建全部站台 HTML 產物（canonical rebuild entry）。

把「改完來源／產生器後要跑的產生器」串成一條命令，避免 agent 忘記其中
任何一步或跑錯順序（尤其 sitemap 必須最後跑）：

    python3 tool/regen_all.py            # 全部重建
    python3 tool/regen_all.py --list     # 列出會跑什麼
    python3 tool/regen_all.py --only stories   # 只跑名稱含子字串的步驟

步驟（依序）：
  1. tool/word2ebook/gen_all.py      Word＋PDF → wenda2_ebook/（固定 12 章發布版）
  2. tool/books2ebook/gen_all.py     books/*.pdf → ebook/
  3. tool/site_chrome/sync.py        共用導覽／JSON-LD 寫回 root、wenda2/、stories/
  4. tool/audio_index/build_index.py 掃描 audio/ → audio/index.html（需 audio symlink）
  5. tool/stories2html/extract.py    stories/ 原始檔 → build/*.json＋內文圖
  6. tool/stories2html/build.py      → stories/<slug>.html
  7. tool/stories2html/build_index.py → stories.html／index.html 故事卡
  8. tool/site_chrome/sitemap.py     → sitemap.xml（最後，收錄所有重生的頁面）

影像縮圖（`tool/infographic2webp.sh`）刻意不在預設流程內：它需要外部
`cwebp`，不同 libwebp 版本會把 61 張 `infographic/thumbs/*.webp` 重編碼成
不同位元組，讓例行重建出現無關的 binary diff。只有新增／替換圖解原圖時才
另行執行該腳本。

電子書重建一律使用鎖版 venv（tool/word_audio_map2/.venv）；gen_all.py 內建
env_guard 也會在非鎖版直譯器自動 re-exec 並驗 PyMuPDF 版本。daily_quotes
不在這裡跑——只有改了電子書「文字內容」時才需要依 tool/AGENTS.md 重跑
build_quotes → select_1095 → audit_quotes。

跑完後請執行：python3 tool/check_all.py --pytest
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
VENV_PY = REPO / "tool/word_audio_map2/.venv/bin/python"


def _python() -> str:
    return str(VENV_PY) if VENV_PY.exists() else sys.executable


def _steps() -> list[tuple[str, list[str], str | None]]:
    """(名稱, 指令, 前置資源相對路徑；缺少資源時跳過並提示)。"""
    py = _python()
    return [
        ("word2ebook: wenda2_ebook", [py, "tool/word2ebook/gen_all.py"], None),
        ("books2ebook: ebook", [py, "tool/books2ebook/gen_all.py"], None),
        ("site_chrome: sync navigation", [py, "tool/site_chrome/sync.py"], None),
        (
            "audio_index: audio/index.html",
            [py, "tool/audio_index/build_index.py"],
            "audio",
        ),
        ("stories: extract", [py, "tool/stories2html/extract.py"], None),
        ("stories: build pages", [py, "tool/stories2html/build.py"], None),
        ("stories: build index", [py, "tool/stories2html/build_index.py"], None),
        ("site_chrome: sitemap.xml", [py, "tool/site_chrome/sitemap.py"], None),
    ]


def _prereq_ok(prereq: str | None) -> bool:
    if prereq is None:
        return True
    if prereq == "cwebp":
        return shutil.which("cwebp") is not None
    return (REPO / prereq).exists()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="一鍵重建全部站台 HTML 產物")
    parser.add_argument("--only", metavar="SUBSTR", help="只跑名稱含此子字串的步驟")
    parser.add_argument("--list", action="store_true", help="列出步驟，不執行")
    args = parser.parse_args(argv)

    steps = [
        (name, cmd, prereq)
        for name, cmd, prereq in _steps()
        if not args.only or args.only in name
    ]
    if not steps:
        print(f"沒有名稱含 {args.only!r} 的步驟", file=sys.stderr)
        return 2
    if args.list:
        for name, _cmd, prereq in steps:
            suffix = f"  (需要 {prereq})" if prereq else ""
            print(f"{name}{suffix}")
        return 0

    for name, cmd, prereq in steps:
        if not _prereq_ok(prereq):
            print(f"→ {name}（跳過：找不到 {prereq}）", flush=True)
            continue
        print(f"→ {name}", flush=True)
        result = subprocess.run(cmd, cwd=REPO)
        if result.returncode:
            print(f"✗ 步驟失敗：{name}", file=sys.stderr)
            return result.returncode

    print("\n✓ 全部 HTML 產物已重建；接著跑：python3 tool/check_all.py --pytest")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
