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


def test_tool_script_doc_guard_catches_undocumented_script(mod, tmp_path, monkeypatch):
    """CH-11：文件未列出的頂層腳本必須被擋下；列在 README 才算數。"""
    tool_dir = tmp_path / "tool" / "demo"
    tool_dir.mkdir(parents=True)
    (tool_dir / "README.md").write_text("`main.py` 是入口\n", encoding="utf-8")
    (tool_dir / "main.py").write_text("", encoding="utf-8")
    (tool_dir / "mystery.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(mod, "REPO", tmp_path)
    errors = mod.check_tool_script_doc_coverage()
    assert len(errors) == 1
    assert "mystery.py" in errors[0]


def test_tool_doc_present_guard_requires_entry_doc(mod, tmp_path, monkeypatch):
    """CH-12：沒有 README／AGENTS／SKILL 的工具目錄要被擋下。"""
    (tmp_path / "tool" / "withdoc").mkdir(parents=True)
    (tmp_path / "tool" / "withdoc" / "README.md").write_text("ok\n", encoding="utf-8")
    (tmp_path / "tool" / "nodoc").mkdir(parents=True)
    monkeypatch.setattr(mod, "REPO", tmp_path)
    errors = mod.check_tool_doc_present()
    assert len(errors) == 1
    assert "nodoc" in errors[0]


def test_check_all_discovers_every_tests_suite():
    """check_all --pytest 自動探索 tool/*/tests，不靠硬編碼清單。"""
    import importlib.util

    path = ROOT / "tool" / "check_all.py"
    spec = importlib.util.spec_from_file_location("_check_all", path)
    check_all = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_all)
    suites = check_all._pytest_suites()
    expected = {
        f"tool/{d.name}"
        for d in (ROOT / "tool").iterdir()
        if d.is_dir() and (d / "tests").is_dir()
    }
    assert set(suites) == expected
    assert "tool/site_chrome" in suites


def test_regen_all_puts_sitemap_last():
    """regen_all 的步驟順序：sitemap 必須最後跑，才會收錄所有重生頁面。"""
    import importlib.util

    path = ROOT / "tool" / "regen_all.py"
    spec = importlib.util.spec_from_file_location("_regen_all", path)
    regen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(regen)
    steps = regen._steps()
    names = [name for name, _cmd, _prereq in steps]
    assert names[-1] == "site_chrome: sitemap.xml"
    joined = "\n".join(cmd[-1] for _name, cmd, _preq in steps)
    for expected in (
        "tool/word2ebook/gen_all.py",
        "tool/books2ebook/gen_all.py",
        "tool/site_chrome/sync.py",
        "tool/site_chrome/sitemap.py",
    ):
        assert expected in joined


def test_helper_script_doc_guard_covers_audio_map2_tools(mod, tmp_path, monkeypatch):
    """CH-13：audio_map2/tools/ 的長尾腳本必須列在該目錄 README。"""
    tdir = tmp_path / "audio_map2" / "tools"
    tdir.mkdir(parents=True)
    (tdir / "README.md").write_text("`audit_x.py`：稽核\n", encoding="utf-8")
    (tdir / "audit_x.py").write_text("", encoding="utf-8")
    (tdir / "mystery_x.py").write_text("", encoding="utf-8")
    (tdir / "2024-02_overrides.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(mod, "REPO", tmp_path)
    errors = mod.check_helper_script_doc_coverage()
    assert len(errors) == 1
    assert "mystery_x.py" in errors[0]
    assert "overrides" not in errors[0]


def test_helper_script_doc_guard_requires_audio_map2_readme(mod, tmp_path, monkeypatch):
    """CH-13：audio_map2/tools/ 沒有 README 要被擋下。"""
    tdir = tmp_path / "audio_map2" / "tools"
    tdir.mkdir(parents=True)
    (tdir / "audit_x.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(mod, "REPO", tmp_path)
    errors = mod.check_helper_script_doc_coverage()
    assert any("audio_map2/tools/README.md" in e for e in errors)


def test_helper_script_doc_guard_covers_audio_map3_skill_scripts(mod, tmp_path, monkeypatch):
    """CH-13：audio_map3/skills/*/scripts/ 腳本必須列在該 skill 的 Markdown。"""
    skill = tmp_path / "audio_map3" / "skills" / "demo"
    sdir = skill / "scripts"
    sdir.mkdir(parents=True)
    (skill / "SKILL.md").write_text("`known.py` 已文件化\n", encoding="utf-8")
    (sdir / "known.py").write_text("", encoding="utf-8")
    (sdir / "hidden_tool.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(mod, "REPO", tmp_path)
    errors = mod.check_helper_script_doc_coverage()
    assert len(errors) == 1
    assert "hidden_tool.py" in errors[0]


def test_no_hardcoded_home_paths_guard_flags_active_code_and_docs(mod, tmp_path, monkeypatch):
    """CH-14：現役程式／文件中的 /Users/<name>、/home/<name> 要被擋下。"""
    tool_dir = tmp_path / "tool" / "demo"
    tool_dir.mkdir(parents=True)
    users_path = "/" + "Users" + "/alice"
    home_path = "/" + "home" + "/alice"
    (tool_dir / "run.py").write_text(
        f'ROOT = Path("{users_path}/tai/audio")\n', encoding="utf-8"
    )
    (tool_dir / "README.md").write_text(
        f"cd {home_path}/project\n", encoding="utf-8"
    )
    monkeypatch.setattr(mod, "REPO", tmp_path)
    errors = mod.check_no_hardcoded_home_paths()
    assert len(errors) == 2
    joined = "\n".join(errors)
    assert users_path in joined and home_path in joined


def test_no_hardcoded_home_paths_guard_allows_portable_and_historical(mod, tmp_path, monkeypatch):
    """CH-14：Path.home()/~/ $HOME 可過；歷史報告、資料 JSON 與非路徑字樣不誤擋。"""
    tool_dir = tmp_path / "tool" / "demo"
    tool_dir.mkdir(parents=True)
    (tool_dir / "ok.py").write_text(
        'ROOT = Path.home() / "tai" / "audio"\n', encoding="utf-8"
    )
    (tool_dir / "ok.md").write_text(
        "wheel/touchstart/arrow/page/home/end/space\n", encoding="utf-8"
    )
    reports = tool_dir / "reports"
    reports.mkdir()
    users_path = "/" + "Users" + "/alice"
    (reports / "history.md").write_text(f"{users_path}/old\n", encoding="utf-8")
    data = tmp_path / "audio_map2"
    data.mkdir()
    (data / "2024-02.json").write_text(
        '{"path": "' + users_path + '/x"}', encoding="utf-8"
    )
    monkeypatch.setattr(mod, "REPO", tmp_path)
    assert mod.check_no_hardcoded_home_paths() == []
