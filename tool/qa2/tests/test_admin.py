"""管理頁：共用檔是否最新、安全設定、JavaScript 測試，以及與 Python 端的一致性。"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ADMIN = ROOT / "admin"
sys.path.insert(0, str(ROOT / "schema"))
sys.path.insert(0, str(ROOT.parents[1] / "tool/word2ebook"))
import canonical  # noqa: E402
import check_data  # noqa: E402

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="沒有 node")


def node(*args, **kwargs):
    return subprocess.run(["node", *args], capture_output=True, text=True, encoding="utf-8", **kwargs)


def test_shared_files_are_current():
    out = subprocess.run([sys.executable, str(ADMIN / "build.py"), "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout


def test_out_copies_only_public_files(tmp_path):
    subprocess.run([sys.executable, str(ADMIN / "build.py"), "--out", str(tmp_path / "x")], check=True, capture_output=True)
    assert sorted(p.name for p in (tmp_path / "x").iterdir()) == ["admin.css", "index.html", "js", "shared"]
    assert "MOCK = false" in (tmp_path / "x/js/api_root.js").read_text(encoding="utf-8")


def test_page_is_locked_down():
    html = (ADMIN / "index.html").read_text(encoding="utf-8")
    assert re.search(r'name="robots" content="noindex', html)
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', html)[1]
    assert "default-src 'none'" in policy and "unsafe" not in policy
    hosts = set()
    for path in [ADMIN / "index.html", ADMIN / "admin.css", *sorted((ADMIN / "js").glob("*.js"))]:
        text = path.read_text(encoding="utf-8")
        hosts |= set(re.findall(r"https?://([\w.-]+)", text))
        code = re.sub(r"//.*", "", text)
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|console\.", code), path.name
    assert hosts == {"api.github.com"}


@needs_node
@pytest.mark.parametrize("name", ["logic", "browser"])
def test_javascript(name):
    out = node("--test", "--test-reporter=spec", str(ADMIN / f"dev/{name}.test.mjs"))
    assert out.returncode == 0, out.stdout[-6000:]


SAVE = """
const at = process.argv[1];
const { fixture, write, TAGS, pathOf, SESSIONS } = await import(at + '/dev/fixture.mjs');
const m = await import(at + '/js/model.js');
const files = fixture();
const doc = JSON.parse(files.get(pathOf(SESSIONS[2])));
const [a, b, c] = doc.segments;
m.startFromVerbatim(a, m.clone(a)); m.approve(a, { played: true });
m.setBook(b, m.clone(b), 'a', '人工改到一半'); m.toggleTag(b, 'tag-x');
m.setEdge(c, 0, 'end', 12.3456, 60); m.place(c, 't-xiuxin-01', 1); c.asker.anonymous = true;
files.set(pathOf(SESSIONS[2]), write('segment', doc));
files.set(TAGS, write('tag', { tags: [{ id: 'tag-x', name: '双盘', group: '修行方法', definition: '', synonyms: ['跏趺坐'] }] }));
process.stdout.write(JSON.stringify([...files]));
"""


@needs_node
def test_python_accepts_what_the_page_writes(tmp_path):
    out = node("--input-type=module", "-e", SAVE, ADMIN.as_uri())
    assert out.returncode == 0, out.stderr
    for name, text in json.loads(out.stdout):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    data = tmp_path / "qa2_data"
    (data / "toc/legacy.json").write_text(canonical.dumps({"name": "legacy", "nodes": []}, canonical.load_schema("toc")), encoding="utf-8")
    (data / "legacy_redirects.json").write_text(canonical.dumps({"anchors": {}, "merged": {}}, canonical.load_schema("redirects")), encoding="utf-8")
    assert check_data.check(data) == []


TRAD = """
import { readFileSync } from 'node:fs';
const { Trad } = await import(process.argv[1] + '/js/trad.js');
const trad = new Trad(JSON.parse(readFileSync(new URL(process.argv[1] + '/shared/s2t.json'), 'utf8')));
process.stdout.write(JSON.stringify(JSON.parse(readFileSync(0, 'utf8')).map((t) => trad.convert(t))));
"""


@needs_node
def test_traditional_preview_is_close_to_published():
    """預覽不要求完全相同，但差異必須罕見，否則使用者會去修不存在的錯字。"""
    from utils.i18n_utils import I18nProcessor

    segments = [s for d in check_data.load_segments() for s in d["segments"]][::40]
    texts = [s["verbatim"]["a"] for s in segments]
    out = node("--input-type=module", "-e", TRAD, ADMIN.as_uri(), input=json.dumps(texts))
    assert out.returncode == 0, out.stderr
    convert = I18nProcessor().to_traditional
    wrong = total = 0
    for text, mine in zip(texts, json.loads(out.stdout)):
        right = convert(text)
        total += len(right)
        wrong += abs(len(right) - len(mine)) + sum(a != b for a, b in zip(right, mine))
    print(f"{total} 字中 {wrong} 字不同")
    assert wrong / total < 0.0005
