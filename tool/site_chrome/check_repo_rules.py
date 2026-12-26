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

用法：
    python3 tool/site_chrome/check_repo_rules.py          # 全部檢查，違規 exit 1
    python3 -m pytest tool/site_chrome/tests/test_repo_rules.py
"""

from __future__ import annotations

import ast
import hashlib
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


CHECKS = (
    ("CH-1 webp-policy", check_webp_policy),
    ("CH-2 audio-symlink", check_audio_symlink),
    ("CH-3 draft-store-parity", check_draft_store_parity),
    ("CH-4 i18n-wordset-parity", check_i18n_wordset_parity),
    ("CH-5 hidden-not-reintroduced", check_hidden_not_reintroduced),
    ("CH-6 root-script-js-retired", check_root_script_js_retired),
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
        "lang-switch/i18n 字集同步、hidden/ 不復活、root script.js 不復活"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
