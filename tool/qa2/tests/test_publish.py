"""發布工具 publish.py 的核心邏輯測試（不呼叫遠端）。"""

import importlib.util
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("_qa2_publish", ROOT / "publish.py")
publish = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publish)


def test_summarize_counts_changed_and_newly_reviewed():
    site = SimpleNamespace(
        segs=[
            SimpleNamespace(id="a", status="reviewed"),
            SimpleNamespace(id="b", status="reviewed"),
            SimpleNamespace(id="c", status="ai"),
        ],
        report={"segments": 3, "lost_trad_overrides": [["c", ["q"]]]},
    )
    files = {"build_manifest.json": json.dumps({"segments": {"a": "new", "b": "same", "c": "c"}})}
    old_manifest = {"a": "old", "b": "same", "c": "c", "gone": "gone"}
    old_statuses = {"a": "ai", "b": "reviewed", "c": "ai"}
    result = publish.summarize(site, files, old_manifest, old_statuses)
    assert result == {
        "segments": 3,
        "changed_segments": 2,       # a 的雜湊變了、gone 被刪除
        "newly_reviewed": 1,          # a 由 ai 變成 reviewed
        "lost_overrides": [["c", ["q"]]],
    }


def test_compare_files_and_tree(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "same.txt").write_text("x", encoding="utf-8")
    (out / "modified.txt").write_text("old", encoding="utf-8")
    (out / "deleted.txt").write_text("gone", encoding="utf-8")
    files = {"same.txt": "x", "modified.txt": "new", "added.txt": "y"}
    assert publish.compare_files(files, out) == Counter({"modified": 1, "added": 1, "deleted": 1})
    tree = {"same.txt": b"x", "js/app.js": b"new"}
    assert publish.compare_tree(tree, out) == Counter({"added": 1, "deleted": 2})


def test_load_published_manifest_and_statuses(tmp_path):
    site = tmp_path / "qa2"
    (site / "data/s").mkdir(parents=True)
    (site / "build_manifest.json").write_text('{"segments": {"a": "abc"}}', encoding="utf-8")
    (site / "data/s/0.json").write_text(
        json.dumps([{"id": "a", "status": "reviewed"}, {"id": "b", "status": "ai"}]), encoding="utf-8")
    assert publish.load_published_manifest(site) == {"a": "abc"}
    assert publish.load_published_statuses(site) == {"a": "reviewed", "b": "ai"}
    assert publish.load_published_manifest(tmp_path / "missing") == {}
    assert publish.load_published_statuses(tmp_path / "missing") == {}


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], text=True, capture_output=True, check=True).stdout


def _repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    for rel in ("qa2/a.html", "qa2_admin/index.html", "sitemap.xml", "other.txt"):
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("a", encoding="utf-8")
    for rel in ("qa2/a.html", "qa2_admin/index.html", "sitemap.xml", "other.txt"):
        _git(repo, "add", "--", rel)
    _git(repo, "commit", "-qm", "init")
    return repo


def test_managed_paths_and_stage_only_published_artifacts(tmp_path):
    repo = _repo(tmp_path)
    for rel in ("qa2/a.html", "qa2_admin/index.html", "sitemap.xml", "other.txt"):
        (repo / rel).write_text("b", encoding="utf-8")
    (repo / "qa2/new.html").write_text("new", encoding="utf-8")
    assert publish.dirty_managed(repo) != []
    paths = publish.managed_paths(repo)
    assert "other.txt" not in paths
    assert set(paths) >= {"qa2/a.html", "qa2/new.html", "qa2_admin/index.html", "sitemap.xml"}
    publish.stage_paths(repo, paths)
    staged = set(_git(repo, "diff", "--cached", "--name-only").split())
    assert staged == {"qa2/a.html", "qa2/new.html", "qa2_admin/index.html", "sitemap.xml"}
    status = _git(repo, "status", "--porcelain").splitlines()
    assert " M other.txt" in status
