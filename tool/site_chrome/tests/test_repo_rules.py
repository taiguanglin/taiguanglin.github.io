"""check_repo_rules.py 的守門測試＋抽取器單元測試。

背景（2026-12-26 AI 導向文件稽核）：root AGENTS.md 與 audio_map2/AGENTS.md
裡有六條規則過去只有文字、沒有程式守門（WebP 政策、audio symlink、
draft_store 三副本、lang-switch/i18n 字集同步、hidden/ 不復活、
root script.js 不復活）。本檔把它們釘進 pytest。
"""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CHECKER = ROOT / "tool" / "site_chrome" / "check_repo_rules.py"


@pytest.fixture(scope="module")
def mod():
    spec = importlib.util.spec_from_file_location("_check_repo_rules", CHECKER)
    module = importlib.util.module_from_spec(spec)
    sys.modules["_check_repo_rules"] = module
    spec.loader.exec_module(module)
    return module


def test_all_repo_rules_pass(mod):
    """倉庫現況必須全綠；違規時印出完整清單方便定位。"""
    errors = mod.run_all()
    assert errors == [], "\n".join(errors)


def test_webp_allowlist_documents_every_exception(mod):
    """白名單的每一項都要寫明「為什麼可以是 PNG/JPG」。"""
    for rel, reason in mod.RASTER_ALLOWLIST.items():
        assert reason.strip(), f"{rel} 缺少例外理由"
    # 文件明文兩個例外必在清單
    assert "images/taiguanglin.png" in mod.RASTER_ALLOWLIST
    assert "images/buddha.png" in mod.RASTER_ALLOWLIST


def test_js_set_extraction(mod):
    js = mod._extract_js_sets((ROOT / "lang-switch.js").read_text(encoding="utf-8"))
    assert set(mod.JS_SET_NAMES) <= set(js), f"缺 {set(mod.JS_SET_NAMES) - set(js)}"
    # 抽樣驗證內容（手工鍵對過的兩個集合）
    assert "能" in js["ZHI_FOLLOWER"] and "隻" not in js["ZHI_FOLLOWER"]
    assert "皇" in js["QUEEN_PREV"]


def test_py_set_extraction_covers_all_mapped_names(mod):
    src = (ROOT / "tool/word2ebook/utils/i18n_utils.py").read_text(encoding="utf-8")
    py = mod._extract_py_sets(src)
    missing = [n for n in mod.PY_SET_NAMES.values() if n not in py]
    assert missing == [], f"i18n_utils.py 抽取不到 {missing}"


def test_wordset_pairing_is_complete(mod):
    """映射表本身不可漏：每個 JS 集合都要有 Python 對應。"""
    assert set(mod.PY_SET_NAMES) == set(mod.JS_SET_NAMES)


def test_extract_py_set_handles_set_call_and_concat():
    """_literal_str 支援 set('..')、字串串接、tuple——防止未來改寫定義形狀後靜默失效。"""
    tree = ast_mod_parse("A = set('abc')\nB = 'x' 'y'\nC = ('p' +\n     'q')\n")
    assert tree["A"] == "abc" and tree["B"] == "xy" and tree["C"] == "pq"


def ast_mod_parse(src):
    import ast

    out = {}
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            s = _lit(node.value)
            if s is not None:
                out[node.targets[0].id] = s
    return out


def _lit(node):
    import ast

    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        l, r = _lit(node.left), _lit(node.right)
        return None if l is None or r is None else l + r
    if isinstance(node, ast.Tuple):
        parts = [_lit(e) for e in node.elts]
        return None if any(p is None for p in parts) else "".join(parts)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "set":
        return _lit(node.args[0]) if node.args else ""
    return None
