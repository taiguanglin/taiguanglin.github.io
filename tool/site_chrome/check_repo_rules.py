#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repo 級「AI 導向文件規則」的可執行守門（2026-12-26）。

把 AGENTS.md / audio_map2 AGENTS.md 裡「過去只有文字、沒有程式守門」的規則
轉成檢查。每一項檢查都對應一條曾經（或差點）被違反的規則：

- CH-1  頁面顯示圖片一律 WebP（root AGENTS.md 規則 11；PNG 僅限
        crawler／manifest 消費的白名單檔）。
- CH-2  `audio` 是本機 symlink，永不進版控（規則 4）。
- CH-3  `draft_store.js` 三份副本必須逐 byte 相同（audio_map2/AGENTS.md
        「防遺失機制」：/audio_map/、/audio_map3/ 各一份相同副本）。
- CH-4  `lang-switch.js` 與 `i18n_utils.py` 的一對多誤轉修正層同字集
        （root AGENTS.md lang-switch 段：「兩份須同步維護」）。
- CH-5  `hidden/` 不得復活（規則 10：2026-10-11 已全數移除，commit 15bbfd7）。
- CH-6  root `script.js` 不得復活（規則 5：已由 shared.js 取代）。
- CH-7  文件引用的 `tool/...` 路徑必須真實存在（2026-12-26 稽核發現 root
        AGENTS.md 引用從未進版控的 `tool/infographic2webp.sh`、README 寫錯
        `fix_lengyan_dropged_glyphs.py`／`html_templates.py`——文件漂移是
        agent 維護的第一大坑，一律自動守門）。
- CH-8  `tool/` 下每個目錄與頂層腳本都必須出現在 `tool/AGENTS.md`——
        新增工具而不寫文件，等於對下一個 agent 隱藏它。
- CH-9  root 的每個 `*.html` 頁面都必須出現在 root `AGENTS.md` 目錄地圖——
        未記錄的頁面（如 2026-12 稽核時的 `world_model.html`／`cosmos.html`）
        會被 agent 誤判為孤兒或垃圾。
- CH-10 可索引的 root 頁面必須列入 `sitemap.xml`（`noindex`／meta refresh 頁除外）。
- CH-11 每個工具目錄頂層的腳本（`*.py`／`*.sh`，`__init__.py` 除外）都必須
        出現在該工具自己的 README／AGENTS／SKILL 文件——未寫文件的腳本對下一個
        agent 等同不存在（延續 CH-8 的「不讓工具隱形」）。
- CH-12 每個 `tool/` 子目錄都必須有 README.md 或 AGENTS.md（工具的入口文件）。
- CH-13 `tool/` 以外的長尾輔助腳本也必須有文件：`audio_map2/tools/*.py` 全數列在
        該目錄的 `README.md`；`audio_map3/skills/<skill>/scripts/*` 全數列在該 skill
        的 Markdown 文件。這些腳本過去大量未列入入口文件，等於對下一個 agent 隱形。
- CH-14 現役程式與文件不得寫死使用者 home 路徑（`/Users/<name>/…`、`/home/<name>/…`）；
        改用 `Path.home()`／`~`／`$HOME`。歷史報告與資料 JSON 不在此守門範圍。

用法：
    python3 tool/site_chrome/check_repo_rules.py          # 全部檢查，違規 exit 1
    python3 -m pytest tool/site_chrome/tests/test_repo_rules.py
"""

from __future__ import annotations

import ast
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# CH-1: WebP 政策。白名單＝被 crawler／manifest 消費、不支援 WebP 的檔案
# （og:image、PWA icon、中國搜尋引擎驗證圖）。新增 PNG/JPG 必須有意識地
# 加進這張表——這正是把「規則 11 的兩個例外」變成可審計的清單。
# ---------------------------------------------------------------------------
RASTER_ALLOWLIST = {
    "images/taiguanglin.png": "og:image（社群 crawler 不支援 WebP）",
    "images/og-default.jpg": "og:image fallback（同上）",
    "images/buddha.png": "manifest.webmanifest PWA icon",
    "images/buddha-192.png": "manifest PWA icon 192",
    "images/buddha-512.png": "manifest PWA icon 512",
    "images/baidu.png": "百度站長驗證",
    "images/qq.png": "QQ／騰訊驗證",
    "images/quark.jpg": "夸克驗證",
    "images/2021_Facebook_icon_svg.png": "外部服務（Facebook）連結圖示",
    "images/askTaiGuangLin.png": "外部服務連結圖示",
}

# 手工維護、會被瀏覽器直接顯示的頁面（生成目錄的圖片政策由產生器測試守門）
HAND_HTML_DIRS = ("wenda2", "stories")


def check_webp_policy() -> list[str]:
    errors: list[str] = []
    for d in ("images", "infographic"):
        base = REPO / d
        if not base.is_dir():
            continue
        for f in base.rglob("*"):
            if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif"):
                rel = f.relative_to(REPO).as_posix()
                if rel not in RASTER_ALLOWLIST:
                    errors.append(
                        f"CH-1 {rel}: 頁面顯示圖片必須 WebP；"
                        "crawler/manifest 例外請加進 RASTER_ALLOWLIST 並寫明理由"
                    )
    # 手工頁面不得以 <img>／CSS url() 引用點陣圖
    targets = [p for p in REPO.glob("*.html")]
    for d in HAND_HTML_DIRS:
        base = REPO / d
        if base.is_dir():
            targets.extend(base.rglob("*.html"))
    for p in targets:
        text = p.read_text(encoding="utf-8", errors="replace")
        rel = p.relative_to(REPO).as_posix()
        for m in re.finditer(r'<img[^>]+src="([^"]+\.(?:png|jpe?g|gif))"', text, re.I):
            errors.append(f"CH-1 {rel}: <img> 引用點陣圖 {m.group(1)}（應為 .webp）")
        for m in re.finditer(r"url\(\s*['\"]?([^'\")]+\.(?:png|jpe?g|gif))", text, re.I):
            errors.append(f"CH-1 {rel}: CSS url() 引用點陣圖 {m.group(1)}（應為 .webp）")
    return errors


def check_audio_symlink() -> list[str]:
    errors: list[str] = []
    tracked = subprocess.run(
        ["git", "ls-files", "--", "audio/"], cwd=REPO,
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    if tracked:
        errors.append(f"CH-2 audio/ 有 {len(tracked.splitlines())} 個檔案被版控（規則 4：永不 commit）")
    gitignore = (REPO / ".gitignore").read_text(encoding="utf-8")
    if not re.search(r"^/audio\s*$", gitignore, re.M):
        errors.append("CH-2 .gitignore 缺少 '/audio'（防 audio blob 誤 commit）")
    audio = REPO / "audio"
    if audio.exists() and not audio.is_symlink():
        errors.append("CH-2 audio 存在但不是 symlink（規則 4：本機 symlink，不放實體檔）")
    return errors


DRAFT_STORE_COPIES = (
    "audio_map/assets/draft_store.js",
    "audio_map2/assets/draft_store.js",
    "audio_map3/assets/draft_store.js",
)


def check_draft_store_parity() -> list[str]:
    errors: list[str] = []
    hashes: dict[str, str] = {}
    for rel in DRAFT_STORE_COPIES:
        p = REPO / rel
        if not p.is_file():
            errors.append(f"CH-3 {rel} 不存在（三份副本必須同時在）")
            continue
        hashes[rel] = hashlib.md5(p.read_bytes()).hexdigest()
    if len(set(hashes.values())) > 1:
        errors.append(
            "CH-3 draft_store.js 三份副本內容分歧："
            + ", ".join(f"{k}={v[:8]}" for k, v in sorted(hashes.items()))
            + "（共用同一 IndexedDB database，語意不同步會互相覆蓋草稿）"
        )
    return errors


# ---------------------------------------------------------------------------
# CH-4: lang-switch.js ↔ i18n_utils.py 一對多誤轉修正層同字集。
# ---------------------------------------------------------------------------
JS_SET_NAMES = (
    "ZHI_MEASURE", "ZHI_FOLLOWER", "FA_FOLLOWER", "FA_HAIR_PREV",
    "FA_HAIR_NEXT", "QUEEN_PREV", "QUEEN_NEXT", "LI_INSIDE_PREV",
    "MIAN_FACE_NEXT", "XIAN_ALL_FOLLOWER", "YUN_SAY_NEXT",
)

# JS 變數 → i18n_utils.py 對應定義
PY_SET_NAMES = {
    "ZHI_MEASURE": "_MEASURE_PREFIX",
    "ZHI_FOLLOWER": "_ONLY_FOLLOWER",
    "FA_FOLLOWER": "_FA_FOLLOWER",
    "FA_HAIR_PREV": "_FA_HAIR_PREV",
    "FA_HAIR_NEXT": "_FA_HAIR_NEXT",
    "QUEEN_PREV": "_QUEEN_PREV",
    "QUEEN_NEXT": "_QUEEN_NEXT",
    "LI_INSIDE_PREV": "_LI_INSIDE_PREV",
    "MIAN_FACE_NEXT": "_MIAN_FACE_RE",   # 由 regex 字元類別 [..] 取出
    "XIAN_ALL_FOLLOWER": "_XIAN_ALL_FOLLOWER",
    "YUN_SAY_NEXT": "_YUN_SAY_RE",       # 由 regex 字元類別 [..] 取出
}


def _extract_js_sets(text: str) -> dict[str, str]:
    sets: dict[str, str] = {}
    for name in JS_SET_NAMES:
        m = re.search(r"var\s+" + name + r"\s*=\s*(.*?);", text, re.S)
        if not m:
            continue
        sets[name] = "".join(re.findall(r"'([^']*)'", m.group(1)))
    return sets


def _literal_str(node: ast.AST) -> str | None:
    """從 ast 節點取出「字串常數、串接、tuple、set('...')」的合成字串。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _literal_str(node.left), _literal_str(node.right)
        return None if left is None or right is None else left + right
    if isinstance(node, (ast.Tuple, ast.List)):
        parts = [_literal_str(e) for e in node.elts]
        return None if any(p is None for p in parts) else "".join(parts)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "set":
        return _literal_str(node.args[0]) if node.args else ""
    return None


def _extract_py_sets(source: str) -> dict[str, str]:
    tree = ast.parse(source)
    raw: dict[str, str] = {}
    for node in ast.walk(tree):
        targets: list[ast.expr] = []
        value = None
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        if value is None:
            continue
        for t in targets:
            if isinstance(t, ast.Name):
                s = _literal_str(value)
                if s is not None:
                    raw[t.id] = s
                    continue
                # re.compile(r"...[字集]...")：取出字元類別
                if (isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)
                        and value.func.attr == "compile" and value.args):
                    pat = _literal_str(value.args[0])
                    if pat:
                        m = re.search(r"\[([^\]]+)\]", pat)
                        if m:
                            raw[t.id] = m.group(1)
    return raw


def check_i18n_wordset_parity() -> list[str]:
    js_text = (REPO / "lang-switch.js").read_text(encoding="utf-8")
    py_source = (REPO / "tool/word2ebook/utils/i18n_utils.py").read_text(encoding="utf-8")
    js_sets, py_sets = _extract_js_sets(js_text), _extract_py_sets(py_source)
    errors: list[str] = []
    for js_name, py_name in PY_SET_NAMES.items():
        if js_name not in js_sets:
            errors.append(f"CH-4 lang-switch.js 缺少變數 {js_name}（一對多修正層不完整）")
            continue
        if py_name not in py_sets:
            errors.append(f"CH-4 i18n_utils.py 缺少定義 {py_name}（一對多修正層不完整）")
            continue
        if sorted(js_sets[js_name]) != sorted(py_sets[py_name]):
            only_js = sorted(set(js_sets[js_name]) - set(py_sets[py_name]))
            only_py = sorted(set(py_sets[py_name]) - set(js_sets[js_name]))
            errors.append(
                f"CH-4 字集不同步 {js_name}(lang-switch.js) vs {py_name}(i18n_utils.py)："
                f"僅JS={only_js} 僅PY={only_py}（root AGENTS.md：兩份須同步維護）"
            )
    return errors


def check_hidden_not_reintroduced() -> list[str]:
    errors: list[str] = []
    if (REPO / "hidden").exists():
        errors.append(
            "CH-5 hidden/ 重新出現（規則 10：2026-10-11 已下線，commit 15bbfd7；"
            "重新上線須先恢復 noindex／不列 sitemap／robots Disallow 三重守門）"
        )
    sitemap = (REPO / "sitemap.xml")
    if sitemap.is_file() and "/hidden/" in sitemap.read_text(encoding="utf-8"):
        errors.append("CH-5 sitemap.xml 出現 /hidden/ URL（規則 10）")
    return errors


def check_root_script_js_retired() -> list[str]:
    errors: list[str] = []
    if (REPO / "script.js").is_file():
        errors.append("CH-6 root script.js 不得復活（規則 5：root chrome JS 是 shared.js）")
    targets = [p for p in REPO.glob("*.html")]
    for d in HAND_HTML_DIRS:
        base = REPO / d
        if base.is_dir():
            targets.extend(base.rglob("*.html"))
    for p in targets:
        text = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r'<script[^>]+src="/?script\.js"', text):
            errors.append(f"CH-6 {p.relative_to(REPO)} 引用 root script.js（已除役，改用 shared.js）")
    return errors


# ---------------------------------------------------------------------------
# CH-7: 文件引用的 `tool/...` 路徑必須真實存在。掃所有 agent 會讀的文件
# （root／tool AGENTS.md、各工具 README.md／AGENTS.md）。刻意只驗「tool/ 開頭」
# 的引用——對檔案系統無歧義；相對路徑與佔位樣板（NN、YYYY-MM、*、..）不在
# 範圍。含「移除／刪除／~~／回溯」的行是歷史紀錄（描述已刪的工具），跳過。
# ---------------------------------------------------------------------------
_DOC_RULE_FILES = ("AGENTS.md", "tool/AGENTS.md")
_DOC_PATH_RE = re.compile(
    r"tool/[\w\u4e00-\u9fff./\-]+\.(?:jsonl|json|yaml|yml|html|css|txt|py|sh|md|js)"
)
_DOC_SKIP_RE = re.compile(r"~~|移除|刪除|回溯")


def _agent_doc_files() -> list[Path]:
    docs = [REPO / name for name in _DOC_RULE_FILES]
    tool_dir = REPO / "tool"
    if tool_dir.is_dir():
        for d in sorted(tool_dir.iterdir()):
            if d.is_dir():
                for name in ("README.md", "AGENTS.md"):
                    p = d / name
                    if p.is_file():
                        docs.append(p)
    return docs


def check_doc_paths_exist() -> list[str]:
    errors: list[str] = []
    for doc in _agent_doc_files():
        rel = doc.relative_to(REPO).as_posix()
        for lineno, line in enumerate(
            doc.read_text(encoding="utf-8").splitlines(), 1
        ):
            if _DOC_SKIP_RE.search(line):
                continue
            for tok in _DOC_PATH_RE.findall(line):
                if "*" in tok or ".." in tok:
                    continue
                if any(seg.startswith(".") for seg in tok.split("/")):
                    continue  # dotfile／dotdir（.venv、.pylibs…）不是文件引用
                if not (REPO / tok).exists():
                    errors.append(
                        f"CH-7 {rel}:{lineno} 引用不存在的路徑 {tok}"
                        "（改文件，或把工具補回來）"
                    )
    return errors


def check_tool_doc_coverage() -> list[str]:
    """tool/ 下每個目錄與頂層腳本都必須寫進 tool/AGENTS.md。"""
    text = (REPO / "tool/AGENTS.md").read_text(encoding="utf-8")
    errors: list[str] = []
    tool_dir = REPO / "tool"
    entries = sorted(
        p.name
        for p in tool_dir.iterdir()
        if p.name not in ("AGENTS.md",)
        and not p.name.startswith((".", "__"))
        and (p.is_dir() or (p.is_file() and p.suffix in (".py", ".sh")))
    )
    for name in entries:
        if name not in text:
            errors.append(
                f"CH-8 tool/{name} 未出現在 tool/AGENTS.md"
                "（新增工具必須同步目錄指南，否則對下一個 agent 隱形）"
            )
    return errors


def check_root_page_doc_coverage() -> list[str]:
    """root 的每個 *.html 都必須寫進 root AGENTS.md 的目錄地圖。"""
    text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    errors: list[str] = []
    for p in sorted(REPO.glob("*.html")):
        if p.name not in text:
            errors.append(
                f"CH-9 {p.name} 未出現在 root AGENTS.md 目錄地圖"
                "（新增頁面必須同步文件：來源／產生、索引政策）"
            )
    return errors


_TOOL_DOC_NAMES = ("README.md", "AGENTS.md", "SKILL.md")


def _tool_dirs() -> list[Path]:
    tool_dir = REPO / "tool"
    return [
        d for d in sorted(tool_dir.iterdir())
        if d.is_dir() and not d.name.startswith(".") and not d.name.startswith("__")
    ]


def _doc_mentions(docs: str, filename: str) -> bool:
    """文件名稱是否以獨立詞彙出現在文件中（避免 prefix/suffix 誤命中）。"""
    pattern = r"(?<![\w.-])" + re.escape(filename) + r"(?![\w.-])"
    return re.search(pattern, docs) is not None


def check_tool_script_doc_coverage() -> list[str]:
    """各工具頂層腳本必須在該工具有自己的文件中出現（CH-11）。"""
    errors: list[str] = []
    for d in _tool_dirs():
        docs = "\n".join(
            (d / name).read_text(encoding="utf-8")
            for name in _TOOL_DOC_NAMES
            if (d / name).is_file()
        )
        for p in sorted(d.iterdir()):
            if not p.is_file() or p.suffix not in (".py", ".sh"):
                continue
            if p.name == "__init__.py":
                continue
            if not _doc_mentions(docs, p.name):
                errors.append(
                    f"CH-11 tool/{d.name}/{p.name} 未出現在 tool/{d.name}/ 的"
                    " README／AGENTS 文件（新增或保留腳本都要寫清楚它的用途）"
                )
    return errors


def check_tool_doc_present() -> list[str]:
    """每個工具目錄都要有入口文件（CH-12）。"""
    errors: list[str] = []
    for d in _tool_dirs():
        if not any((d / name).is_file() for name in _TOOL_DOC_NAMES):
            errors.append(
                f"CH-12 tool/{d.name}/ 缺少 README.md／AGENTS.md"
                "（新增工具必須有入口文件，列出用途、輸入輸出與指令）"
            )
    return errors


def check_helper_script_doc_coverage() -> list[str]:
    """tool/ 以外的長尾輔助腳本也必須有文件（CH-13）。"""
    errors: list[str] = []

    tools_dir = REPO / "audio_map2" / "tools"
    if tools_dir.is_dir():
        scripts = [
            p for p in sorted(tools_dir.iterdir())
            if p.is_file() and p.suffix in (".py", ".sh") and p.name != "__init__.py"
        ]
        if scripts and not (tools_dir / "README.md").is_file():
            errors.append(
                "CH-13 audio_map2/tools/README.md 不存在"
                "（人工輔助腳本目錄必須有腳本清單）"
            )
        else:
            readme = tools_dir / "README.md"
            docs = readme.read_text(encoding="utf-8") if readme.is_file() else ""
            for p in scripts:
                if not _doc_mentions(docs, p.name):
                    errors.append(
                        f"CH-13 audio_map2/tools/{p.name} 未出現在"
                        " audio_map2/tools/README.md（長尾腳本也必須列用途）"
                    )

    skills_dir = REPO / "audio_map3" / "skills"
    if skills_dir.is_dir():
        for skill in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
            scripts_dir = skill / "scripts"
            if not scripts_dir.is_dir():
                continue
            docs_paths = sorted(skill.glob("*.md")) + sorted(scripts_dir.glob("*.md"))
            docs = "\n".join(
                p.read_text(encoding="utf-8") for p in docs_paths if p.is_file()
            )
            for p in sorted(scripts_dir.iterdir()):
                if not p.is_file() or p.suffix not in (".py", ".sh"):
                    continue
                if not _doc_mentions(docs, p.name):
                    rel_skill = skill.relative_to(REPO).as_posix()
                    errors.append(
                        f"CH-13 {p.relative_to(REPO).as_posix()} 未出現在"
                        f" {rel_skill}/ 的 Markdown 文件（skill 腳本必須可被發現）"
                    )
    return errors


_PORTABLE_SCAN_ROOTS = ("tool", "audio_map", "audio_map2", "audio_map3")
_PORTABLE_SCAN_SUFFIXES = {".py", ".sh", ".md", ".js", ".html", ".css"}
_PORTABLE_SKIP_DIRS = {
    ".git", ".venv", ".pylibs", ".pytest_cache", "__pycache__",
    "node_modules", "reports", "build", "dist",
}
_HARDCODED_HOME_RE = re.compile(r"(?<![\w./-])/(?:Users|home)/[A-Za-z0-9._-]+")


def check_no_hardcoded_home_paths() -> list[str]:
    """現役程式與文件不得寫死個人 home 路徑（CH-14）。"""
    errors: list[str] = []
    for root_name in _PORTABLE_SCAN_ROOTS:
        base = REPO / root_name
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in _PORTABLE_SKIP_DIRS
                and not d.startswith(".")
            )
            for filename in sorted(filenames):
                p = Path(dirpath) / filename
                if p.suffix not in _PORTABLE_SCAN_SUFFIXES:
                    continue
                rel = p.relative_to(REPO).as_posix()
                text = p.read_text(encoding="utf-8", errors="replace")
                for lineno, line in enumerate(text.splitlines(), 1):
                    m = _HARDCODED_HOME_RE.search(line)
                    if m:
                        errors.append(
                            f"CH-14 {rel}:{lineno} 寫死個人 home 路徑 {m.group(0)}"
                            "（改用 Path.home()／~／$HOME）"
                        )
    return errors


def check_root_pages_in_sitemap() -> list[str]:
    """可索引的 root 頁面（無 noindex／meta refresh）必須在 sitemap.xml。"""
    sitemap = REPO / "sitemap.xml"
    if not sitemap.is_file():
        return ["CH-10 sitemap.xml 不存在（tool/site_chrome/sitemap.py）"]
    text = sitemap.read_text(encoding="utf-8")
    errors: list[str] = []
    for p in sorted(REPO.glob("*.html")):
        html = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r'<meta\s+name="robots"[^>]*noindex', html, re.I):
            continue
        if re.search(r'<meta\s+http-equiv="refresh"', html, re.I):
            continue
        if p.name == "index.html":
            expected = "https://taiguanglin.info/</loc>"
        else:
            expected = f"https://taiguanglin.info/{p.name}</loc>"
        if expected not in text:
            errors.append(
                f"CH-10 {p.name} 可索引但不在 sitemap.xml"
                "（加入 tool/site_chrome/sitemap.py 的 ROOT_PAGES，或改成 noindex）"
            )
    return errors


CHECKS = (
    ("CH-1 webp-policy", check_webp_policy),
    ("CH-2 audio-symlink", check_audio_symlink),
    ("CH-3 draft-store-parity", check_draft_store_parity),
    ("CH-4 i18n-wordset-parity", check_i18n_wordset_parity),
    ("CH-5 hidden-not-reintroduced", check_hidden_not_reintroduced),
    ("CH-6 root-script-js-retired", check_root_script_js_retired),
    ("CH-7 doc-paths-exist", check_doc_paths_exist),
    ("CH-8 tool-dir-doc-coverage", check_tool_doc_coverage),
    ("CH-9 root-page-doc-coverage", check_root_page_doc_coverage),
    ("CH-10 root-pages-in-sitemap", check_root_pages_in_sitemap),
    ("CH-11 tool-script-doc-coverage", check_tool_script_doc_coverage),
    ("CH-12 tool-doc-present", check_tool_doc_present),
    ("CH-13 helper-script-doc-coverage", check_helper_script_doc_coverage),
    ("CH-14 portable-home-paths", check_no_hardcoded_home_paths),
)


def run_all() -> list[str]:
    errors: list[str] = []
    for _name, fn in CHECKS:
        errors.extend(fn())
    return errors


def main() -> int:
    errors = run_all()
    if errors:
        print(f"✗ {len(errors)} 項 repo 規則違規：")
        for e in errors:
            print("  " + e)
        return 1
    print(
        "✓ repo rules OK — WebP 政策、audio symlink、draft_store 三副本、"
        "lang-switch/i18n 字集同步、hidden/ 不復活、root script.js 不復活、"
        "文件路徑真實性、tool/ 與 root 頁文件涵蓋、root 頁 sitemap 涵蓋、"
        "工具腳本與入口文件涵蓋、長尾輔助腳本文件涵蓋、可攜 home 路徑"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
