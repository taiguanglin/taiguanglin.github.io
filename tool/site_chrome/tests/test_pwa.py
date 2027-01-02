"""PWA 入口與根目錄 service worker 對新版問答錄的覆蓋守門。"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_manifest_launches_new_qa2_entry():
    manifest = json.loads((ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["start_url"] == "/qa2/index_trad.html"
    assert manifest["scope"] == "/"
    assert manifest["display"] == "standalone"
    for icon in manifest["icons"]:
        assert (ROOT / icon["src"].lstrip("/")).is_file(), icon["src"]
    for path in ("index.html", "index_trad.html"):
        assert (ROOT / "qa2" / path).is_file()


def test_root_service_worker_covers_qa2_pages_and_data():
    sw = (ROOT / "sw.js").read_text(encoding="utf-8")
    assert "/^\\/(wenda2_ebook|ebook|qa2)\\/.*\\.html$/" in sw, "service worker 的 HTML 規則未包含 qa2"
    assert "/^\\/qa2\\/data\\/.*\\.(json|txt)$/" in sw, "service worker 的資料規則未包含 qa2/data"
    assert "/qa2/index.html" in sw and "/qa2/index_trad.html" in sw, "service worker 未預先快取新版兩個入口"
    assert "VERSION =" in sw and "2027-01-02" in sw
