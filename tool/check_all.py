#!/usr/bin/env python3
"""Agent 一鍵全站驗證入口。

把散在多個工具的守門檢查串成一條命令；任何一項失敗即 exit 1。
改完產生器／來源／文件之後，跑這支等於跑完全部守門（快檢數秒）：

    python3 tool/check_all.py              # 靜態檢查＋JS harness（快）
    python3 tool/check_all.py --pytest     # 再加全部 tool/*/tests 套件（較慢）
    python3 tool/check_all.py --list       # 只列出會跑什麼

包含：

  1. tool/site_chrome/check_repo_rules.py   repo 級規則 CH-1..CH-12
  2. tool/site_chrome/sync.py --check       共用導覽 chrome 與 SoT 一致
  3. tool/site_chrome/sitemap.py --check    sitemap.xml 與產生器一致（lastmod）
  4. tool/site_chrome/check_site.py         全站一致性＋每日精選稽核＋電子書 SEO
  5. 三支 node harness（dropdown／lang-switch／每日精選觸控滑動；無 node 時略過）

--pytest 會用**鎖版 venv**（tool/word_audio_map2/.venv，唯一有 pytest 的環境）
自動探索並逐一跑 tool/*/tests 套件（新增工具測試目錄會自動納入，不必改本檔）。
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
VENV_PY = REPO / "tool/word_audio_map2/.venv/bin/python"

CHECKS: list[tuple[str, list[str]]] = [
    ("repo-rules CH-1..CH-12", [sys.executable, "tool/site_chrome/check_repo_rules.py"]),
    ("site-chrome sync --check", [sys.executable, "tool/site_chrome/sync.py", "--check"]),
    ("sitemap generator consistency", [sys.executable, "tool/site_chrome/sitemap.py", "--check"]),
    ("site consistency + daily quotes + ebook SEO", [sys.executable, "tool/site_chrome/check_site.py"]),
]

NODE_HARNESSES: tuple[tuple[str, str], ...] = (
    ("node harness dropdown", "tool/site_chrome/dropdown_harness.js"),
    ("node harness lang-switch", "tool/site_chrome/lang_switch_harness.js"),
    ("node harness daily-quote swipe", "tool/site_chrome/daily_quote_swipe_harness.js"),
)


def _pytest_suites() -> tuple[str, ...]:
    """自動探索 tool/*/tests（排序固定，新增測試目錄不必改本檔）。"""
    tool_dir = REPO / "tool"
    return tuple(
        f"tool/{d.name}"
        for d in sorted(tool_dir.iterdir(), key=lambda p: p.name)
        if d.is_dir() and (d / "tests").is_dir()
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="一鍵跑完全站守門檢查（詳見檔首 docstring）"
    )
    parser.add_argument("--pytest", action="store_true", help="加跑 tool/*/tests 全部 pytest 套件（較慢）")
    parser.add_argument("--list", action="store_true", help="只列出檢查項，不執行")
    parser.add_argument("--only", metavar="SUBSTR", help="只跑名稱含此子字串的項目")
    args = parser.parse_args()

    plan: list[tuple[str, list[str] | None, Path]] = []
    for name, cmd in CHECKS:
        if args.only and args.only not in name:
            continue
        plan.append((name, cmd, REPO))
    if shutil.which("node"):
        for name, script in NODE_HARNESSES:
            if args.only and args.only not in name:
                continue
            plan.append((name, ["node", script], REPO))
    else:
        print("（略過 node harness：找不到 node）", flush=True)
    if args.pytest:
        py = str(VENV_PY) if VENV_PY.exists() else sys.executable
        for suite in _pytest_suites():
            if args.only and args.only not in suite:
                continue
            plan.append((f"pytest {suite}", [py, "-m", "pytest", "tests/", "-q"], REPO / suite))

    if args.list:
        for name, _cmd, cwd in plan:
            print(f"{name}   (cwd={cwd.relative_to(REPO)})")
        return 0
    if not plan:
        print(f"沒有名稱含 {args.only!r} 的檢查項", file=sys.stderr)
        return 2

    failures: list[str] = []
    for name, cmd, cwd in plan:
        print(f"→ {name}", flush=True)
        result = subprocess.run(cmd, cwd=cwd)
        if result.returncode:
            failures.append(name)

    print()
    if failures:
        print(f"✗ {len(failures)}/{len(plan)} 項檢查失敗：")
        for name in failures:
            print(f"  - {name}")
        return 1
    print(f"✓ 全部 {len(plan)} 項檢查通過")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
