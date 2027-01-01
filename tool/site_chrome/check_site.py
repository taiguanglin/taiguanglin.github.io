#!/usr/bin/env python3
"""Fast checks for shared chrome and content invariants.

每個檢查都是獨立函式（``check_*``），回傳錯誤訊息清單；``main()`` 只負責
呼叫並彙總。要新增／修改一條站台不變量時，改對應的單一函式即可，不必在
400 行的 main 裡找位置：

- 共用 chrome：``check_sync``／``check_chrome_markup``／``check_links``
- 圖解頁：``check_ai_pages``／``check_knowledge_pages``／``check_seo_pages``／
  ``check_mindmap_branch``
- 內部頁與 SEO：``check_internal_pages``／``check_sitemap_targets``／
  ``check_ebook_seo``／``check_sitemap_policy``／``check_search_index_robots``
- 內容／圖片：``check_daily_quotes``／``check_image_attrs``
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
AI_NOTICE = "本頁圖解由 AI 生成，內容僅供參考，請以 Tai 師父原文教導為準。"
# root AGENTS.md 規則 7：AI 生成圖解頁都必須帶這句免責聲明。
AI_PAGES = (
    "infographic.html", "mindmap.html",
    "wenda2_mindmap.html",
    "world_model.html", "cosmos.html",
)
KNOWLEDGE_PAGES = (
    "mindmap.html", "wenda2_mindmap.html",
)
SEO_PAGES = ("infographic.html",) + KNOWLEDGE_PAGES
# 內部頁：部署於公開 Pages，但不得被搜尋引擎索引。
# 必須同時滿足 (a) 頁面自帶 noindex、(b) 不在 sitemap.xml、(c) robots.txt 有 Disallow。
# 注意 (a) 與 (c) 不可互相取代：robots.txt 封鎖會讓爬蟲讀不到 noindex，反而殘留索引。
NOINDEX_PAGES = (
    "audio_map/index.html",
    "audio_map2/index.html",
    "audio_map3/index.html",
    # 問答錄2 校對網站（發布產物與產生器目錄各一份；無權杖不能寫入，
    # 但任何人都能打開，故與校稿工具同一套三守門）
    "qa2_admin/index.html",
    "tool/qa2/admin/index.html",
)
ROBOTS_TXT_DISALLOW = (
    "/audio_map/",
    "/audio_map2/",
    "/audio_map3/",
    "/qa2_admin/",
    "/tool/qa2/admin/",
)
# 兩套電子書的輸出目錄（建置產物；SEO 守門針對產物，不針對產生器）
EBOOK_DIRS = ("wenda2_ebook", "ebook")
# 站內全文搜尋索引 JSON：只供站內搜尋使用，不該被爬蟲抓取
SEARCH_INDEX_FILES = (
    "wenda2_ebook/search_index.json",
    "wenda2_ebook/search_index_trad.json",
    "wenda2_ebook/search_index.json.hash",
    "wenda2_ebook/search_index_trad.json.hash",
    "ebook/search_index.json",
    "ebook/search_index_trad.json",
    "ebook/search_index.json.hash",
    "ebook/search_index_trad.json.hash",
)


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self.links.append(href)


class HeadParser(HTMLParser):
    """收集 <meta> / <link> 的屬性。

    屬性順序不固定（電子書的分類合併流程會重排 head 標籤的屬性），
    因此不能用 ``<meta name="x" content="y">`` 這種字串比對，必須解析成
    dict 再查。
    """

    def __init__(self) -> None:
        super().__init__()
        self.metas: list[dict[str, str]] = []
        self.links: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): (value or "") for key, value in attrs}
        if tag == "meta":
            self.metas.append(values)
        elif tag == "link":
            self.links.append(values)

    def meta_content(self, name: str) -> list[str]:
        return [
            m.get("content", "")
            for m in self.metas
            if m.get("name", "").lower() == name.lower()
        ]

    def links_with_rel(self, rel: str) -> list[dict[str, str]]:
        return [
            link
            for link in self.links
            if rel.lower() in link.get("rel", "").lower().split()
        ]


def _run_tool(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / script), *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )


def check_sync(errors: list[str]) -> None:
    result = _run_tool("tool/site_chrome/sync.py", "--check")
    if result.returncode:
        errors.append(result.stdout.strip() or result.stderr.strip())


def check_daily_quotes(errors: list[str]) -> None:
    """首頁「每日精選」的「前往原文」連結：電子書重建搬動段落／錨點後，
    舊的 daily_quotes.json 會悄悄斷鏈或跳到不相干的段落（id 仍存在）。
    站級守門必須連語意一起驗，不可只看檔案存在。"""
    result = _run_tool("tool/daily_quotes/audit_quotes.py")
    if result.returncode:
        detail = result.stdout.strip() or result.stderr.strip()
        failures = [
            line.strip() for line in detail.splitlines()
            if line.strip().startswith("✗")
        ]
        errors.extend(f"daily_quotes.json: {line}" for line in failures)
        if not failures:
            errors.append("daily_quotes.json: 每日精選稽核未通過")


def check_sitemap_consistency(errors: list[str]) -> None:
    """sitemap.xml 必須與產生器一致（<lastmod> 由 git log 反推；內容 commit 後忘了
    重產 sitemap 時，lastmod 會停在舊日期，Google 因此持續顯示舊版）。
    此檢查取代舊版 OK 橫幅裡「sitemap freshness」的空話——橫幅說有、程式卻沒驗。"""
    result = _run_tool("tool/site_chrome/sitemap.py", "--check")
    if result.returncode:
        errors.append(
            "sitemap.xml: 與產生器不一致（執行 python3 tool/site_chrome/sitemap.py 重產）；"
            "差異細節見上方 sitemap.py 輸出"
        )
        print(result.stdout.strip() or result.stderr.strip())


def check_ai_pages(errors: list[str]) -> None:
    for rel in AI_PAGES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        if AI_NOTICE not in text:
            errors.append(f"{rel}: missing AI notice")


def check_noindex_pages(errors: list[str], sitemap_text: str, robots_text: str) -> None:
    for rel in NOINDEX_PAGES:
        path = ROOT / rel
        # exists() 護欄：容忍只重建單一產物的工作區。
        # 存在時才驗 noindex——沒有檔案就沒東西可被索引。
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        if not re.search(r'<meta\s+name="robots"[^>]*noindex', text, re.I):
            errors.append(f"{rel}: internal page missing noindex")
        if f"taiguanglin.info/{rel}" in sitemap_text:
            errors.append(f"{rel}: internal page must not be in sitemap.xml")
    for path in ROBOTS_TXT_DISALLOW:
        if f"Disallow: {path}" not in robots_text:
            errors.append(f"robots.txt: missing 'Disallow: {path}'")


def check_knowledge_pages(errors: list[str]) -> None:
    for rel in KNOWLEDGE_PAGES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        if f"https://taiguanglin.info/{rel}" not in text:
            errors.append(f"{rel}: missing self canonical")
        if "/lang-switch.js" not in text:
            errors.append(f"{rel}: missing lang-switch.js")


def check_seo_pages(errors: list[str]) -> None:
    for rel in SEO_PAGES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        if text.count('type="application/ld+json"') != 1:
            errors.append(f"{rel}: expected one JSON-LD block")
        if text.count("STRUCTURED-DATA:START") != 1:
            errors.append(f"{rel}: structured-data marker missing or duplicated")
        if '"@type":"WebPage"' not in text:
            errors.append(f"{rel}: WebPage structured data missing")
        if '"@type":"BreadcrumbList"' not in text:
            errors.append(f"{rel}: BreadcrumbList structured data missing")


def shared_chrome_paths() -> list[Path]:
    paths = list(ROOT.glob("*.html"))
    paths += list((ROOT / "wenda2").glob("*.html"))
    paths += list((ROOT / "stories").glob("*.html"))
    return paths


def check_chrome_markup(errors: list[str], chrome_paths: list[Path]) -> int:
    """驗共用 chrome 頁面的 dropdown 標記與 id 唯一性，回傳檢查頁數。"""
    checked = 0
    for path in chrome_paths:
        text = path.read_text(encoding="utf-8", errors="ignore")
        if 'id="navbar"' not in text or "shared.js" not in text:
            continue
        checked += 1
        rel = path.relative_to(ROOT)
        ids = re.findall(r'\bid="([^"]+)"', text)
        duplicates = sorted(k for k, count in Counter(ids).items() if count > 1)
        if duplicates:
            errors.append(f"{rel}: duplicate ids {duplicates}")
        if text.count('class="nav-dropdown-item') != 3:
            errors.append(f"{rel}: expected 3 knowledge menu items")
        toggle = re.search(
            r'<button[^>]*class="[^"]*\bnav-dropdown-toggle\b[^"]*"[^>]*>',
            text,
        )
        if not toggle:
            errors.append(f"{rel}: accessible dropdown button missing")
        else:
            tag = toggle.group(0)
            for required in (
                'type="button"',
                'aria-expanded="false"',
                'aria-controls="nav-knowledge-menu"',
            ):
                if required not in tag:
                    errors.append(f"{rel}: {required} missing")
        if 'id="nav-knowledge-menu"' not in text:
            errors.append(f"{rel}: controlled dropdown menu missing")
    return checked


def check_links(errors: list[str], chrome_paths: list[Path]) -> None:
    link_cache: dict[Path, set[str]] = {}
    broken_links: list[str] = []
    for path in chrome_paths:
        text = path.read_text(encoding="utf-8", errors="ignore")
        if 'id="navbar"' not in text or "shared.js" not in text:
            continue
        parser = LinkParser()
        parser.feed(text)
        for href in parser.links:
            parsed = urlsplit(href)
            if parsed.scheme or href.startswith("//"):
                continue
            if href.startswith(("mailto:", "tel:", "javascript:")):
                continue
            raw_path = unquote(parsed.path)
            if raw_path.startswith("/"):
                # 站內絕對路徑（404.html 在任意不存在路徑下渲染，連結一律用 /…）
                target = ROOT / raw_path.lstrip("/")
            else:
                target = path if not raw_path else path.parent / raw_path
            if not target.exists():
                broken_links.append(
                    f"{path.relative_to(ROOT)} -> {href} (missing target)"
                )
                continue
            if parsed.fragment and target.is_file() and target.suffix == ".html":
                target = target.resolve()
                if target not in link_cache:
                    target_text = target.read_text(encoding="utf-8", errors="ignore")
                    ids = set(re.findall(r'\b(?:id|name)="([^"]+)"', target_text))
                    link_cache[target] = ids
                fragment = unquote(parsed.fragment)
                if fragment not in link_cache[target]:
                    broken_links.append(
                        f"{path.relative_to(ROOT)} -> {href} (missing anchor)"
                    )
    for broken in broken_links:
        errors.append(broken)


def check_sitemap_targets(errors: list[str], sitemap_text: str) -> None:
    for url in re.findall(r"<loc>(.*?)</loc>", sitemap_text):
        rel = unquote(urlsplit(url).path).lstrip("/") or "index.html"
        target = ROOT / rel
        if rel.endswith("/"):
            target = target / "index.html"
        if not target.exists():
            errors.append(f"sitemap.xml -> {url} (missing target)")


def check_image_attrs(errors: list[str]) -> None:
    for rel in ("index.html", "infographic.html", "stories.html"):
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"<img\b[^>]*>", text):
            tag = match.group(0)
            src_match = re.search(r'\bsrc="([^"]*)"', tag)
            if not src_match:
                continue
            src = src_match.group(1)
            if src.startswith(("http:", "https:", "//", "data:")):
                continue
            element_id = re.search(r'\bid="([^"]*)"', tag)
            element_id = element_id.group(1) if element_id else ""
            if element_id == "lightbox-img":
                if "decoding=" not in tag:
                    errors.append(f"{rel}: lightbox img missing decoding")
                continue
            for required in ("width=", "height=", "decoding="):
                if required not in tag:
                    errors.append(f"{rel}: <img src=\"{src}\"> missing {required}")
            # 首屏主圖可刻意 eager，但必須明示優先序；其餘內容圖一律延後載入。
            if "loading=" not in tag and 'fetchpriority="high"' not in tag:
                errors.append(
                    f"{rel}: <img src=\"{src}\"> needs loading=lazy or fetchpriority=high"
                )


def check_mindmap_branch(errors: list[str]) -> None:
    mindmap = (ROOT / "mindmap.html").read_text(encoding="utf-8")
    branch_start = mindmap.find("id: 'b-truth'")
    next_branch = mindmap.find("\n            {\n                id:", branch_start + 1)
    if branch_start < 0 or next_branch < 0:
        errors.append("mindmap.html: cannot locate the complete b-truth branch")
        return
    branch = mindmap[branch_start:next_branch]
    leaves_start = branch.find("leaves: [")
    if leaves_start < 0:
        errors.append("mindmap.html: b-truth has no leaves array")
        return
    leaf_block = branch[leaves_start:]
    children = re.findall(r"\bid:\s*'([^']+)'", leaf_block)
    expected = ["axiom-eternal", "axiom-firstthought", "axiom-onebody"]
    if children != expected:
        errors.append(
            f"mindmap.html: b-truth leaves are {children}, expected {expected}"
        )


def check_ebook_seo(errors: list[str], sitemap_text: str) -> None:
    """電子書 SEO 守門（2026-10-28）。

    1) 實質頁：唯一 JSON-LD（Book／Chapter／BreadcrumbList）、description
       長度合理、self-canonical、簡繁 hreflang 三件套，且都在 sitemap。
    2) 舊章跳轉頁（帶 meta refresh）：必須 noindex, follow ＋ canonical，
       且不得出現在 sitemap（否則公開搜尋結果會一直是舊標題）。
    """
    sitemap_locs = set(re.findall(r"<loc>(.*?)</loc>", sitemap_text))
    for dirname in EBOOK_DIRS:
        folder = ROOT / dirname
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.html")):
            rel = f"{dirname}/{path.name}"
            text = path.read_text(encoding="utf-8", errors="ignore")
            url = f"https://taiguanglin.info/{rel}"
            head = HeadParser()
            head.feed(text)
            is_redirect = bool(
                re.search(r'<meta\s+http-equiv="refresh"', text, re.I)
            )
            if is_redirect:
                robots = " ".join(head.meta_content("robots")).lower()
                if "noindex" not in robots or "follow" not in robots:
                    errors.append(f"{rel}: redirect stub missing 'noindex, follow'")
                canonicals = [
                    link.get("href", "") for link in head.links_with_rel("canonical")
                ]
                if not canonicals:
                    errors.append(f"{rel}: redirect stub missing canonical")
                if url in sitemap_locs:
                    errors.append(f"{rel}: redirect stub must not be in sitemap.xml")
                continue
            ld_blocks = text.count('type="application/ld+json"')
            if ld_blocks != 1:
                errors.append(f"{rel}: expected one JSON-LD block (got {ld_blocks})")
            for node_type in ("Book", "Chapter", "BreadcrumbList"):
                if not re.search(r'"@type"\s*:\s*"%s"' % node_type, text):
                    errors.append(f"{rel}: JSON-LD {node_type} missing")
            descriptions = head.meta_content("description")
            if not descriptions:
                errors.append(f"{rel}: missing meta description")
            elif len(descriptions[0]) < 30:
                errors.append(
                    f"{rel}: meta description too short ({len(descriptions[0])} chars)"
                )
            canonicals = [
                link.get("href", "") for link in head.links_with_rel("canonical")
            ]
            if not canonicals:
                errors.append(f"{rel}: missing canonical")
            elif canonicals[0] != url:
                errors.append(f"{rel}: canonical is not self-referencing")
            hreflangs = {
                link.get("hreflang", "")
                for link in head.links_with_rel("alternate")
                if link.get("hreflang")
            }
            for lang in ("zh-Hant", "zh-Hans", "x-default"):
                if lang not in hreflangs:
                    errors.append(f"{rel}: missing hreflang {lang}")
            if url not in sitemap_locs:
                errors.append(f"{rel}: substantive page missing from sitemap.xml")


def check_sitemap_policy(errors: list[str], sitemap_text: str) -> None:
    if "<priority>" in sitemap_text:
        errors.append("sitemap.xml: <priority> is ignored by Google — remove it")
    if "<changefreq>" in sitemap_text:
        errors.append("sitemap.xml: <changefreq> is ignored by Google — remove it")


def check_search_index_robots(errors: list[str], robots_text: str) -> None:
    for rel in SEARCH_INDEX_FILES:
        if f"Disallow: /{rel}" not in robots_text:
            errors.append(f"robots.txt: missing 'Disallow: /{rel}'")


def main() -> int:
    errors: list[str] = []

    check_sync(errors)
    check_daily_quotes(errors)
    check_sitemap_consistency(errors)
    check_ai_pages(errors)

    sitemap_text = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    robots_text = (ROOT / "robots.txt").read_text(encoding="utf-8")
    check_noindex_pages(errors, sitemap_text, robots_text)
    check_knowledge_pages(errors)
    check_seo_pages(errors)

    chrome_paths = shared_chrome_paths()
    checked = check_chrome_markup(errors, chrome_paths)
    check_links(errors, chrome_paths)
    check_sitemap_targets(errors, sitemap_text)
    check_image_attrs(errors)
    check_mindmap_branch(errors)
    check_ebook_seo(errors, sitemap_text)
    check_sitemap_policy(errors, sitemap_text)
    check_search_index_robots(errors, robots_text)

    if errors:
        print("SITE CHECK FAILED")
        for error in errors:
            print(f"  - {error}")
        return 1

    print(
        f"SITE CHECK OK: {checked} shared-chrome pages, 3 menu entries, "
        f"{len(AI_PAGES)} AI-notice pages, SEO JSON-LD, local links/anchors, "
        "sitemap generator consistency, image attrs, canonical/lang checks, "
        "unique IDs, b-truth=3, ebook SEO/JSON-LD, robots search-index blocks"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
