"""qa2_data 的序列化一致性與資料檢查。"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "schema"))
import canonical  # noqa: E402
import check_data  # noqa: E402

CASES = json.loads((ROOT / "tests/fixtures/canonical_cases.json").read_text(encoding="utf-8"))

NODE = """
import { readFileSync } from 'node:fs';
const { dumps } = await import(process.argv[1]);
const jobs = JSON.parse(readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(jobs.map((j) => dumps(j.value, j.schema))));
"""


def run_node(jobs: list[dict]) -> list[str]:
    if not shutil.which("node"):
        pytest.skip("沒有 node")
    out = subprocess.run(
        ["node", "--input-type=module", "-e", NODE, (ROOT / "schema/canonical.mjs").as_uri()],
        input=json.dumps(jobs), capture_output=True, text=True, check=True, encoding="utf-8")
    return json.loads(out.stdout)


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_python_output(case):
    assert canonical.dumps(case["value"], case["schema"]) == case["text"]


def test_javascript_output_matches():
    assert run_node(CASES) == [c["text"] for c in CASES]


def test_javascript_rewrites_real_files_unchanged():
    files = [(p, "segments") for p in sorted((check_data.DATA / "segments").glob("*.json"))]
    files += [(check_data.DATA / f"toc/{n}.json", "toc") for n in ("new", "legacy")]
    files.append((check_data.DATA / "legacy_redirects.json", "redirects"))
    texts = [p.read_text(encoding="utf-8") for p, _ in files]
    jobs = [{"value": json.loads(t), "schema": canonical.load_schema(s)} for t, (_, s) in zip(texts, files)]
    different = [p.name for (p, _), a, b in zip(files, texts, run_node(jobs)) if a != b]
    assert different == []


def test_published_data_is_valid():
    assert check_data.check() == []

def test_every_legacy_qa2_card_is_included_in_book():
    """wenda2_ebook/ 舊卡片能轉址到的段落都必須收入書稿（使用者 2027-01-02 決定）。"""
    redirects = json.loads((check_data.DATA / "legacy_redirects.json").read_text(encoding="utf-8"))
    segs = {}
    for path in sorted((check_data.DATA / "segments").glob("*.json")):
        for seg in json.loads(path.read_text(encoding="utf-8"))["segments"]:
            segs[seg["id"]] = seg
    targets = {v for kind in ("anchors", "merged") for v in redirects[kind].values() if v in segs}
    assert len(targets) == 9271
    missing = sorted(t for t in targets if not segs[t]["publish"]["in_book"])
    assert missing == []




@pytest.fixture
def small(tmp_path):
    """只含一場的可修改副本；轉址清空以免指向其他場次。"""
    shutil.copytree(check_data.DATA / "toc", tmp_path / "toc")
    (tmp_path / "segments").mkdir()
    (tmp_path / "images").mkdir()
    source = next(p for p in sorted((check_data.DATA / "segments").glob("*.json"))
                  if not any(s["images"] for s in json.loads(p.read_text(encoding="utf-8"))["segments"]))
    shutil.copy(source, tmp_path / "segments")
    (tmp_path / "legacy_redirects.json").write_text(
        canonical.dumps({"anchors": {}, "merged": {}}, canonical.load_schema("redirects")), encoding="utf-8")
    path = tmp_path / "segments" / source.name

    def edit(change):
        value = json.loads(path.read_text(encoding="utf-8"))
        change(value["segments"])
        path.write_text(canonical.dumps(value, canonical.load_schema("segments")), encoding="utf-8")
        return check_data.check(tmp_path)

    return edit


def test_small_copy_is_valid(small):
    assert small(lambda segs: None) == []


@pytest.mark.parametrize("change, message", [
    (lambda s: s[1].update(id=s[0]["id"]), "段落 ID 重複"),
    (lambda s: s[1].update(n=s[0]["n"]), "序號"),
    (lambda s: s[0]["audio"].update(none=not s[0]["audio"]["none"]), "無音訊標記"),
    (lambda s: s[0]["toc"].update(new="t-not-there"), "目錄節點不存在"),
    (lambda s: s[0]["book"].update(status="ai", origin="ai", checks=None), "沒有檢查結果"),
    (lambda s: s[0].update(extra=1), "多出 extra"),
    (lambda s: s[0]["verbatim"].update(q="问\x00"), "含控制字元"),
])
def test_problems_are_reported(small, change, message):
    assert any(message in e for e in small(change))
