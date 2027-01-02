"""發布問答錄2的讀者網站與管理員網站（IMPLEMENTATION §9）。

  python3 tool/qa2/publish.py          只預覽（不寫入、不提交、不推送）
  python3 tool/qa2/publish.py --push   重建 qa2/、qa2_admin/、sitemap.xml，檢查後逐檔提交並推送

任何一步失敗就停止；遠端更新只允許快轉，推送不使用 force。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = REPO / "qa2_data"
SITE = REPO / "qa2"
ADMIN = REPO / "qa2_admin"
SITEMAP = REPO / "sitemap.xml"
SITE_BUILD = HERE / "site/build.py"
ADMIN_BUILD = HERE / "admin/build.py"
CHECK_DATA = HERE / "schema/check_data.py"
SITEMAP_PY = REPO / "tool/site_chrome/sitemap.py"
CHECK_ALL = REPO / "tool/check_all.py"
VENV_PY = REPO / "tool/word_audio_map2/.venv/bin/python"
MANAGED = ("qa2_data", "qa2", "qa2_admin", "sitemap.xml")
PUBLISHED = ("qa2", "qa2_admin", "sitemap.xml")
ADMIN_PUBLIC = ("index.html", "admin.css", "js", "shared")


def use_locked_venv() -> None:
    """系統 python3 沒有 opencc；有鎖版 venv 時改用它重跑。"""
    if not VENV_PY.is_file():
        return
    try:
        if Path(sys.prefix).resolve() == VENV_PY.parents[1].resolve():
            return
    except OSError:
        pass
    os.execv(str(VENV_PY), [str(VENV_PY), str(Path(__file__).resolve()), *sys.argv[1:]])


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], text=True, capture_output=True, check=check)


def fail(message: str, detail: str = "") -> int:
    print("✗", message)
    if detail.strip():
        print(detail.rstrip())
    return 1


def current_branch(repo: Path) -> str | None:
    done = git(repo, "symbolic-ref", "--short", "-q", "HEAD", check=False)
    return done.stdout.strip() if done.returncode == 0 else None


def dirty_managed(repo: Path) -> list[str]:
    done = git(repo, "status", "--porcelain", "--untracked-files=all", "--", *MANAGED, check=False)
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or "git status 失敗")
    return [line.rstrip() for line in done.stdout.splitlines() if line.strip()]


def fetch_ff(repo: Path, branch: str) -> None:
    fetch = git(repo, "fetch", "origin", branch, check=False)
    if fetch.returncode:
        raise RuntimeError(f"git fetch origin {branch} 失敗：{fetch.stderr.strip() or fetch.stdout.strip()}")
    merge = git(repo, "merge", "--ff-only", f"origin/{branch}", check=False)
    if merge.returncode:
        raise RuntimeError(f"無法快轉到 origin/{branch}：{merge.stderr.strip() or merge.stdout.strip()}")


def run_step(args: list[str], *, cwd: Path, capture: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=str(cwd), text=True,
                          capture_output=capture, env={**os.environ, "PYTHONUNBUFFERED": "1"})


def load_published_statuses(site_dir: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    folder = site_dir / "data/s"
    if not folder.is_dir():
        return result
    for path in sorted(folder.glob("*.json")):
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for row in rows:
            if isinstance(row, dict) and isinstance(row.get("id"), str):
                result[row["id"]] = str(row.get("status", ""))
    return result


def load_published_manifest(site_dir: Path) -> dict[str, str]:
    path = site_dir / "build_manifest.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    segments = value.get("segments") if isinstance(value, dict) else None
    return segments if isinstance(segments, dict) else {}


def summarize(site, files: dict, old_manifest: dict[str, str], old_statuses: dict[str, str]) -> dict:
    new_manifest = json.loads(files["build_manifest.json"]).get("segments", {})
    ids = set(old_manifest) | set(new_manifest)
    changed = sum(1 for key in ids if old_manifest.get(key) != new_manifest.get(key))
    newly_reviewed = sum(1 for seg in site.segs
                         if seg.status == "reviewed" and old_statuses.get(seg.id) != "reviewed")
    return {
        "segments": site.report["segments"],
        "changed_segments": changed,
        "newly_reviewed": newly_reviewed,
        "lost_overrides": site.report.get("lost_trad_overrides", []),
    }


def compare_files(files: dict[str, str | bytes], out: Path) -> Counter:
    old = {p.relative_to(out).as_posix(): p for p in out.rglob("*") if p.is_file()} if out.is_dir() else {}
    result: Counter = Counter()
    for rel, value in files.items():
        raw = value.encode("utf-8") if isinstance(value, str) else value
        path = old.get(rel)
        if path is None:
            result["added"] += 1
        elif path.read_bytes() != raw:
            result["modified"] += 1
    for rel in set(old) - set(files):
        result["deleted"] += 1
    return result


def admin_source_files() -> dict[str, bytes]:
    source = HERE / "admin"
    result: dict[str, bytes] = {}
    for name in ADMIN_PUBLIC:
        path = source / name
        if path.is_dir():
            for item in sorted(p for p in path.rglob("*") if p.is_file()):
                result[item.relative_to(source).as_posix()] = item.read_bytes()
        else:
            result[name] = path.read_bytes()
    return result


def compare_tree(source: dict[str, bytes], out: Path) -> Counter:
    old = {p.relative_to(out).as_posix(): p for p in out.rglob("*") if p.is_file()} if out.is_dir() else {}
    result: Counter = Counter()
    for rel, raw in source.items():
        path = old.get(rel)
        if path is None:
            result["added"] += 1
        elif path.read_bytes() != raw:
            result["modified"] += 1
    for rel in set(old) - set(source):
        result["deleted"] += 1
    return result


def managed_paths(repo: Path) -> list[str]:
    done = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *PUBLISHED],
        text=True, capture_output=True, check=False,
    )
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or "git status 失敗")
    tokens = done.stdout.split("\0")
    paths: list[str] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        i += 1
        if not token:
            continue
        code, path = token[:2], token[3:]
        paths.append(path)
        if "R" in code or "C" in code:
            other = tokens[i] if i < len(tokens) else ""
            i += 1
            if other:
                paths.append(other)
    return sorted(set(paths))


def stage_paths(repo: Path, paths: list[str]) -> None:
    # 規則：逐檔 add，不可用 git add -A 或 git add :/（同一 repo 可能有其他工作）。
    for path in paths:
        git(repo, "add", "--", path)


def print_summary(summary: dict, site_changes: Counter, admin_changes: Counter) -> None:
    lost = summary["lost_overrides"]
    print(f"段落總數：{summary['segments']}")
    print("讀者網站變動：" + (f"{sum(site_changes.values())} 檔" if site_changes else "0 檔")
          + (f"（新增 {site_changes['added']}、修改 {site_changes['modified']}、刪除 {site_changes['deleted']}）"
             if site_changes else ""))
    print("管理員網站變動：" + (f"{sum(admin_changes.values())} 檔" if admin_changes else "0 檔"))
    print(f"改動段數：{summary['changed_segments']}")
    print(f"新增已校對段數：{summary['newly_reviewed']}")
    print(f"失效的繁體例外：{len(lost)}" + (f"　{'、'.join(str(x[0]) for x in lost)}" if lost else ""))


def render_site():
    site_dir = HERE / "site"
    if str(site_dir) not in sys.path:
        sys.path.insert(0, str(site_dir))
    import build as site_build  # noqa: E402
    try:
        files, site = site_build.render(DATA)
    except SystemExit as exc:
        raise RuntimeError(f"讀者網站建置失敗：{exc.code}") from exc
    return site_build, files, site


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--push", action="store_true", help="重建、提交並推送；未加時只預覽，不改動工作樹")
    args = parser.parse_args(argv)
    use_locked_venv()
    repo = REPO

    branch = current_branch(repo)
    if not branch:
        return fail("目前不在任何分支，停止發布。")
    dirty = dirty_managed(repo)
    if dirty:
        return fail("發布範圍有未提交修改，先處理後再執行：", "\n".join(dirty))
    try:
        fetch_ff(repo, branch)
    except RuntimeError as exc:
        return fail(str(exc))

    check = run_step([sys.executable, str(CHECK_DATA)], cwd=repo)
    if check.returncode:
        return fail("qa2_data 檢查未通過。", check.stdout + check.stderr)
    print("✓ qa2_data 檢查通過")

    admin_check = run_step([sys.executable, str(ADMIN_BUILD), "--check"], cwd=repo)
    if admin_check.returncode:
        return fail("管理員網站共用檔不是最新（先執行 admin/build.py 並提交）；", admin_check.stdout + admin_check.stderr)
    print("✓ 管理員網站共用檔最新")

    old_manifest = load_published_manifest(SITE)
    old_statuses = load_published_statuses(SITE)
    try:
        site_build, files, site = render_site()
    except RuntimeError as exc:
        return fail(str(exc))
    summary = summarize(site, files, old_manifest, old_statuses)
    site_changes = compare_files(files, SITE)
    admin_changes = compare_tree(admin_source_files(), ADMIN)

    if not args.push:
        print_summary(summary, site_changes, admin_changes)
        check_all = run_step([sys.executable, str(CHECK_ALL)], cwd=repo)
        if check_all.returncode:
            return fail("check_all 未通過。", check_all.stdout + check_all.stderr)
        print("✓ check_all 通過")
        print("預覽完成：未寫入、未提交、未推送（加 --push 才會發布）。")
        return 0

    site_changes = Counter()
    for action, rel, _size in site_build.write(files, SITE):
        site_changes["added" if action == "增" else "modified" if action == "改" else "deleted"] += 1
    admin_build = run_step([sys.executable, str(ADMIN_BUILD), "--out", str(ADMIN)], cwd=repo)
    if admin_build.returncode:
        return fail("管理員網站建置失敗。", admin_build.stdout + admin_build.stderr)
    admin_changes = compare_tree(admin_source_files(), ADMIN)
    sitemap = run_step([sys.executable, str(SITEMAP_PY)], cwd=repo)
    if sitemap.returncode:
        return fail("sitemap 產生失敗。", sitemap.stdout + sitemap.stderr)

    check_all = run_step([sys.executable, str(CHECK_ALL)], cwd=repo)
    if check_all.returncode:
        return fail("check_all 未通過，沒有提交或推送。", check_all.stdout + check_all.stderr)
    print("✓ check_all 通過")
    print_summary(summary, site_changes, admin_changes)

    paths = managed_paths(repo)
    if not paths:
        print("沒有需要發布的變更（未建立提交、未推送）。")
        return 0
    try:
        stage_paths(repo, paths)
    except subprocess.CalledProcessError as exc:
        return fail("git add 失敗。", exc.stderr)
    commit = git(repo, "commit", "-m", "qa2: publish reader and admin sites", check=False)
    if commit.returncode:
        return fail("git commit 失敗。", commit.stdout + commit.stderr)
    push = git(repo, "push", "origin", branch, check=False)
    if push.returncode:
        return fail("推送被拒；沒有強制推送，請先處理遠端變更。", push.stdout + push.stderr)
    print(f"✓ 已提交並推送到 origin/{branch}：{commit.stdout.splitlines()[0] if commit.stdout else ''}".rstrip("："))
    return 0


if __name__ == "__main__":
    sys.exit(main())
