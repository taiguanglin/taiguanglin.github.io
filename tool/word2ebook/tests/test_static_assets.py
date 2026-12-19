"""Tests for templates/static_assets.py"""

import pytest
import re
from pathlib import Path

from templates.static_assets import (
    StaticAssetsManager,
    CSSAssets,
    JSAssets,
    JS_WRAPPER_OPEN,
    JS_WRAPPER_CLOSE,
)
from templates.i18n_templates import I18nTemplateManager


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def assets_root(tmp_path):
    """Create a minimal asset directory tree."""
    css_dir = tmp_path / "assets" / "css"
    js_dir = tmp_path / "assets" / "js"
    css_dir.mkdir(parents=True)
    js_dir.mkdir(parents=True)
    return tmp_path


@pytest.fixture
def module_assets(assets_root):
    """Split module files in assets/css/modules/ and assets/js/modules/."""
    css_mods = assets_root / "assets" / "css" / "modules"
    js_mods = assets_root / "assets" / "js" / "modules"
    css_mods.mkdir()
    js_mods.mkdir()

    (css_mods / "00-base.css").write_text(":root { --c: red; }\n", encoding="utf-8")
    (css_mods / "01-layout.css").write_text(".header { display: flex; }\n", encoding="utf-8")
    (css_mods / "02-search.css").write_text(".search { color: blue; }\n", encoding="utf-8")

    (js_mods / "00-base.js").write_text("// base\nlet x = 1;\n", encoding="utf-8")
    (js_mods / "01-search.js").write_text("// search\nlet y = 2;\n", encoding="utf-8")

    return assets_root


@pytest.fixture
def single_file_assets(assets_root):
    """No modules/ directory – only monolithic files."""
    (assets_root / "assets" / "css" / "style.css").write_text(
        "body { color: red; }\n", encoding="utf-8"
    )
    (assets_root / "assets" / "js" / "script.js").write_text(
        "document.addEventListener('DOMContentLoaded', function() { });\n",
        encoding="utf-8",
    )
    return assets_root


def _make_mgr(assets_root: Path) -> StaticAssetsManager:
    mgr = StaticAssetsManager()
    mgr._assets_base = assets_root / "assets"
    return mgr


# ---------------------------------------------------------------------------
# CSSAssets
# ---------------------------------------------------------------------------

class TestCSSAssets:
    def test_get_css_content_returns_string(self):
        result = CSSAssets().get_css_content()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_get_css_content_cached(self):
        css = CSSAssets()
        first = css.get_css_content()
        second = css.get_css_content()
        assert first is second

    def test_css_contains_body_selector(self):
        assert "body" in CSSAssets().get_css_content()


# ---------------------------------------------------------------------------
# JSAssets
# ---------------------------------------------------------------------------

class TestJSAssets:
    def test_get_js_content_returns_string(self):
        result = JSAssets().get_js_content()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_get_js_content_cached(self):
        js = JSAssets()
        first = js.get_js_content()
        second = js.get_js_content()
        assert first is second

    def test_js_contains_domcontentloaded(self):
        assert "DOMContentLoaded" in JSAssets().get_js_content()


# ---------------------------------------------------------------------------
# StaticAssetsManager – module-based loading
# ---------------------------------------------------------------------------

class TestStaticAssetsManagerModules:
    def test_css_from_modules_contains_all_modules(self, module_assets):
        mgr = _make_mgr(module_assets)
        css = mgr.get_full_css_content()
        assert ":root" in css
        assert ".header" in css
        assert ".search" in css

    def test_css_modules_in_sorted_order(self, module_assets):
        mgr = _make_mgr(module_assets)
        css = mgr.get_full_css_content()
        pos_base = css.index(":root")
        pos_layout = css.index(".header")
        pos_search = css.index(".search")
        assert pos_base < pos_layout < pos_search

    def test_js_from_modules_wrapped_in_domcontentloaded(self, module_assets):
        mgr = _make_mgr(module_assets)
        js = mgr.get_full_js_content()
        assert js.startswith(JS_WRAPPER_OPEN)
        assert js.endswith(JS_WRAPPER_CLOSE)

    def test_js_from_modules_contains_inner_content(self, module_assets):
        mgr = _make_mgr(module_assets)
        js = mgr.get_full_js_content()
        assert "let x = 1" in js
        assert "let y = 2" in js

    def test_js_modules_in_sorted_order(self, module_assets):
        mgr = _make_mgr(module_assets)
        js = mgr.get_full_js_content()
        pos_base = js.index("// base")
        pos_search = js.index("// search")
        assert pos_base < pos_search

    def test_adding_new_css_module_appears_in_output(self, module_assets):
        new_mod = module_assets / "assets" / "css" / "modules" / "99-extra.css"
        new_mod.write_text(".extra { display: none; }\n", encoding="utf-8")
        mgr = _make_mgr(module_assets)
        css = mgr.get_full_css_content()
        assert ".extra" in css

    def test_concat_files_static_method(self, module_assets):
        css_dir = module_assets / "assets" / "css" / "modules"
        result = StaticAssetsManager._concat_files(css_dir, "*.css")
        assert ":root" in result
        assert ".header" in result


# ---------------------------------------------------------------------------
# StaticAssetsManager – fallback to single file
# ---------------------------------------------------------------------------

class TestStaticAssetsManagerSingleFile:
    def test_css_fallback_to_single_file(self, single_file_assets):
        mgr = _make_mgr(single_file_assets)
        css = mgr.get_full_css_content()
        assert "body { color: red; }" in css

    def test_js_fallback_to_single_file(self, single_file_assets):
        mgr = _make_mgr(single_file_assets)
        js = mgr.get_full_js_content()
        assert "DOMContentLoaded" in js

    def test_fallback_to_stub_when_nothing_exists(self, assets_root):
        mgr = _make_mgr(assets_root)
        css = mgr.get_full_css_content()
        js = mgr.get_full_js_content()
        assert isinstance(css, str) and len(css) > 0
        assert isinstance(js, str) and len(js) > 0


# ---------------------------------------------------------------------------
# StaticAssetsManager – integration with real source modules
# ---------------------------------------------------------------------------

class TestStaticAssetsManagerRealModules:
    """Verify the real assets/js/modules and assets/css/modules produce correct output."""

    @staticmethod
    def _prepaint_js() -> str:
        """閱讀設置引擎（首繪前執行，standalone，不進 script.js）。

        字級／行距／內容寬度的真相來源已從 modules/03d 搬到這裡，讓它能在
        <head> 同步執行、首繪前套用。斷言字級規則時要讀這份，不是 script.js。
        """
        return (
            Path(__file__).parent.parent / "assets" / "js" / "reading-prepaint.js"
        ).read_text(encoding="utf-8")

    def test_real_css_content_length(self):
        mgr = StaticAssetsManager()
        css = mgr.get_full_css_content()
        assert len(css) > 50_000

    def test_real_js_content_length(self):
        mgr = StaticAssetsManager()
        js = mgr.get_full_js_content()
        assert len(js) > 100_000

    def test_real_css_has_body_selector(self):
        css = StaticAssetsManager().get_full_css_content()
        assert "body {" in css or "body{" in css

    def test_real_js_starts_with_domcontentloaded(self):
        js = StaticAssetsManager().get_full_js_content()
        assert js.startswith(JS_WRAPPER_OPEN)

    def test_real_js_ends_with_wrapper_close(self):
        js = StaticAssetsManager().get_full_js_content()
        assert js.rstrip().endswith("});")

    def test_real_css_has_dark_mode(self):
        css = StaticAssetsManager().get_full_css_content()
        assert "dark-mode" in css

    def test_real_js_has_minisearch_reference(self):
        js = StaticAssetsManager().get_full_js_content()
        assert "MiniSearch" in js or "minisearch" in js.lower()

    def test_real_js_module_order_base_before_search(self):
        js = StaticAssetsManager().get_full_js_content()
        # 00-base.js content (darkMode init) comes before 01-search-init.js content
        pos_darkmode = js.find("darkMode")
        pos_minisearch = js.find("searchIndex")
        assert pos_darkmode < pos_minisearch, "base module should come before search module"

    def test_real_js_has_search_init_content(self):
        js = StaticAssetsManager().get_full_js_content()
        assert "activateSearch" in js
        assert "loadSearchIndexWithProgress" in js
        assert "segmentWithJieba" in js

    def test_real_js_has_search_core_content(self):
        js = StaticAssetsManager().get_full_js_content()
        assert "initSearch" in js
        assert "updateLoadMoreButtons" in js

    def test_real_js_has_reader_ux_content(self):
        js = StaticAssetsManager().get_full_js_content()
        assert "createReadingToolbar" in js
        assert "createFloatingTOC" in js
        assert "addQAActions" in js

    def test_real_js_search_results_open_new_tab(self):
        js = StaticAssetsManager().get_full_js_content()
        # Search results open in a new tab (keeps index page + results intact)
        assert "window.open(openUrl, '_blank', 'noopener')" in js  # 01e 改以 openUrl（含 ?q= 高亮參數）開啟
        assert "window.location.href = item.dataset.url" not in js

    def test_real_js_search_state_hash_roundtrip(self):
        js = StaticAssetsManager().get_full_js_content()
        # performSearch mirrors query/scope into URL hash; init restores it
        assert "updateSearchQueryHash" in js
        assert "readSearchStateFromHash" in js
        assert "restoreSearchFromHash" in js
        assert "history.replaceState" in js

    def test_real_js_toc_expand_snapshot(self):
        js = StaticAssetsManager().get_full_js_content()
        # TOC manual expand state is snapshotted to sessionStorage and restored
        assert "saveTocExpandSnapshot" in js
        assert "restoreTocExpandSnapshot" in js
        assert "sessionStorage.setItem(key, JSON.stringify(expanded))" in js
        assert "tocExpandState:" in js
        # Snapshot hook fires before page unload and on toggle
        assert "pagehide" in js
        # Only the index page writes TOC snapshots (chapter pages must not pollute)
        assert "if (!isIndexPage()) return;" in js

    def test_real_js_search_return_module(self):
        js = StaticAssetsManager().get_full_js_content()
        # 「回到搜尋結果」按鈕已移除（2026-09）；index 快照機制保留
        assert "initSearchReturnButton" not in js
        assert "captureSearchSnapshot" in js
        assert "restoreSearchScroll" in js

    def test_real_js_search_state_restores_displayed_and_scroll(self):
        js = StaticAssetsManager().get_full_js_content()
        # performSearch accepts a target displayed count; restore path uses it
        assert "function performSearch(query, targetDisplayedCount)" in js
        assert "captureSearchSnapshot" in js
        assert "restoreSearchScroll" in js
        # index honours ?q= query params (return button deep link)
        assert "location.search" in js

    def test_real_css_has_no_search_return_button(self):
        # 「回到搜尋結果」浮動按鈕已於 2026-09 移除（快照跨分頁複製不穩）
        css = StaticAssetsManager().get_full_css_content()
        assert ".search-return-btn" not in css
        js = StaticAssetsManager().get_full_js_content()
        assert "initSearchReturnButton" not in js

    def test_real_css_has_qa_audio_module(self):
        css = StaticAssetsManager().get_full_css_content()
        assert ".qa-source-banner" in css
        assert ".qa-play" in css
        assert ".qa-status" in css
        assert ".qa-player" in css
        assert ".qa-player-skip" in css
        assert ".qa-player-progress-thumb" in css
        assert ".qa-player-range-row" in css
        assert ".qa-player-jump" in css
        assert ".qa-play.loading" in css
        assert "qa-play-icon--spinner" in css
        assert ".qa-player.is-loading" in css
        assert "body.dark-mode .qa-play.loading" in css
        assert "body.dark-mode .qa-play-icon--spinner" in css
        assert "body.dark-mode .qa-player-toggle.is-loading" in css
        assert "body.dark-mode .qa-player.is-loading .qa-player-range" in css
        assert "body.dark-mode .qa-player-progress.is-indeterminate" in css
        assert "body.dark-mode .qa-player-jump" in css
        assert "body.dark-mode.dark-neutral .qa-player-jump" in css

    def test_real_js_has_qa_audio_module(self):
        js = StaticAssetsManager().get_full_js_content()
        # 08-qa-audio.js 內容（逐段播放 + 底部浮動播放器 + 拖拉/±5s + 載入進度）
        assert "qa-play" in js
        assert "qa-player" in js
        assert "qa-player-skip" in js
        assert "qa-player-jump" in js
        assert "resolveSegmentTarget" in js
        assert "qaAudio.jumpToSegment" in js
        assert "settleInPageAnchor" in js
        assert "seekFromClientX" in js
        assert "decodeURIComponent" in js
        assert "beginLoading" in js
        assert "getBufferPercent" in js
        assert "qaAudio.loading" in js

    def test_real_css_has_image_lightbox_module(self):
        css = StaticAssetsManager().get_full_css_content()
        assert ".img-lightbox" in css
        assert ".img-lightbox.is-open" in css
        assert "img[src*=\"assets/images/\"]" in css
        assert "cursor: zoom-in" in css

    def test_real_js_has_image_lightbox_module(self):
        js = StaticAssetsManager().get_full_js_content()
        assert "img-lightbox" in js
        assert "openImageLightbox" in js
        assert "assets/images/" in js
        assert "jumpToSource" in js
        assert "跳到问答" in js or "跳到問答" in js

    def test_real_js_has_bookmark_ui_content(self):
        js = StaticAssetsManager().get_full_js_content()
        assert "renderBookmarks" in js
        assert "updateBookmarkCount" in js
        assert "showBookmarkLoadingIndicator" in js

    def test_real_js_has_reading_settings_content(self):
        js = StaticAssetsManager().get_full_js_content()
        assert "getDefaultFontSize" in js
        assert "applyReadingSettings" in js
        assert "handleInitialAnchor" in js
        assert "classList.add('anchor-target-highlight')" in js

    def test_real_js_default_font_size_is_boosted_per_device(self):
        """閱讀設置預設字級：電腦 +2 級（A+ 兩次）、平板 +1 級（A+ 一次）、手機不加。

        規則住在 reading-prepaint.js（首繪前套用）；03d 只保留 A+／A- 的接線。
        """
        js = self._prepaint_js()
        assert "const FONT_SIZE_STEP = 2;" in js
        assert "const FONT_STEPS_SMALL_PHONE = 0;" in js
        assert "const FONT_STEPS_PHONE = 0;" in js
        assert "const FONT_STEPS_TABLET = 1;" in js
        assert "const FONT_STEPS_DESKTOP = 2;" in js
        # 中文下限 14px（12px 的中文字形在非 Retina 上會糊）
        assert "const FONT_SIZE_MIN = 14;" in js
        assert "const FONT_SIZE_MAX = 28;" in js
        # 內文頁實際預設：19 / 18 / 19 / 20 px
        assert "return base + FONT_SIZE_STEP * getFontBoostSteps(screenWidth);" in js
        # 觸控為主的裝置一律算平板級（不吃桌面的基礎值與 +2 級）
        assert "function isHandheldPointer()" in js
        assert "matchMedia('(pointer: coarse)')" in js
        assert "isHandheldPointer() ? FONT_BASE_TABLET : FONT_BASE_DESKTOP" in js
        assert "isHandheldPointer() ? FONT_STEPS_TABLET : FONT_STEPS_DESKTOP" in js
        assert "function clampFontSize(size) {" in js
        assert "return Math.max(FONT_SIZE_MIN, Math.min(FONT_SIZE_MAX, size));" in js

        # A+／A- 的接線留在 03d，但夾限改由引擎收斂（同一支 clampFontSize）
        bundle = StaticAssetsManager().get_full_js_content()
        assert "updateFontSize(FONT_SIZE_STEP)" in bundle
        assert "updateFontSize(-FONT_SIZE_STEP)" in bundle
        assert "({ fontSize, fontStep } = R.setFontSize(fontSize + change));" in bundle
        assert "state.fontSize = clampFontSize(px);" in js

    def test_prepaint_js_applies_before_first_paint(self):
        """reading-prepaint.js 必須在 <head> 同步載入並立即套用。

        這是章節頁不整頁重排的唯一依據：若改成 defer（或 03d 才套用），
        body 會先以 16px/800px 畫出來，script.js 到位後再跳到 20px/834px。
        """
        js = self._prepaint_js()
        # 立即套用（檔尾自我調用），不是等 DOMContentLoaded
        assert "apply();" in js          # 檔尾立即套用
        assert "document.addEventListener" not in js
        assert "document.readyState" not in js
        # 狀態寫在 <html> 的 CSS 自訂屬性上 —— <body> 此刻還不存在
        assert "root.setProperty('--w2e-font-size', fontSize + 'px');" in js
        assert "root.setProperty('--w2e-content-width', getContentWidth() + 'px');" in js
        assert "root.setProperty('--line-height', lineHeight);" in js
        # 程式碼（去掉註解後）不得碰 document.body.style —— <body> 尚未建立
        code = re.sub(r"//[^\n]*", "", js)
        assert "document.body.style" not in code

    def test_prepaint_js_is_loaded_synchronously_after_stylesheets(self):
        """模板必須同步 <script src>（無 defer），且排在樣式表「之後」。

        順序是對的關鍵，不是偏好：
        · 不可 defer —— 否則首繪後才套字級，章節頁會整頁重排；
        · 必須在樣式表之後 —— 它注入的 dynamic-toc-styles 與 04a 的
          `.toc > ul > li { line-height: 1.4 !important }` 權重相同、同為
          !important（動態樣式給 1.6），勝負由來源順序決定。插在樣式表之前
          會讓目錄行距在 script.js 重套時改變（實測 li 30.8px → 35.2px）。
        """
        for name in ("chapter", "index"):
            tmpl = I18nTemplateManager().get_template(name)
            tag = '<script src="assets/js/reading-prepaint.js"></script>'
            assert tag in tmpl, name
            assert "defer" not in tag, f"{name}: 閱讀設置不可 defer"
            head = tmpl.split("</head>")[0]
            assert head.index(tag) > head.rindex('<link rel="stylesheet"'), (
                f"{name}: reading-prepaint.js 必須排在最後一個 stylesheet 之後"
            )

    def test_css_body_reads_prepaint_variables(self):
        """00-base.css 的 body 規則消費 pre-paint 變數（無 JS 時退回原值）。"""
        css = StaticAssetsManager().get_full_css_content()
        assert "max-width: var(--w2e-content-width, 800px)" in css
        assert "font-size: var(--w2e-font-size, 16px)" in css

    def test_03d_delegates_to_shared_reading_engine(self):
        """03d 不得自帶一份字級引擎，否則兩份會漂移。"""
        bundle = StaticAssetsManager().get_full_js_content()
        assert "const R = window.W2EReading;" in bundle
        assert "function applyReadingSettings() {" in bundle
        # 引擎的常數／算法不得留在 bundle 裡（否則會有第二份真相）
        for leaked in ("const MEASURE_TARGET_CHARS = 40;", "const CONTENT_CHROME_PX = 34;",
                       "const FONT_STEPS_DESKTOP = 2;", "function getBaseFontSize(screenWidth) {",
                       "function getFontBoostSteps(screenWidth) {"):
            assert leaked not in bundle, leaked
        # 03d 只留轉呼叫
        assert "const FONT_SIZE_STEP = R.FONT_SIZE_STEP;" in bundle
        assert "function getDefaultFontSize() { return R.getDefaultFontSize(); }" in bundle
        # 動態 TOC／搜尋樣式改由引擎注入，03d 不再自建
        assert "dynamic-toc-styles" not in bundle
        assert "applySearchFontStyles" not in bundle

    def test_real_js_content_width_follows_font_size(self):  # noqa: D401
        """內容寬度依行長目標連動：舊版寬螢幕固定 1000px，20px 下等於每行 48 字。"""
        js = self._prepaint_js()
        # 行長聯動的引擎只存在於 pre-paint 檔，bundle 內不得有第二份
        assert "const MEASURE_TARGET_CHARS = 40;" in js
        assert "MEASURE_TARGET_CHARS" not in StaticAssetsManager().get_full_js_content()
        assert "const CONTENT_CHROME_PX = 34;" in js
        # 字級改由參數帶入（引擎在套用時呼叫），不再是 module-scope 變數
        assert "function getDefaultContentWidth(fontSize) {" in js
        assert (
            "return Math.max(CONTENT_WIDTH_MIN, Math.min(CONTENT_WIDTH_MAX, Math.round(byMeasure)));" in js
        )
        # 目錄頁維持 800px 固定寬度；內文才跟字級連動
        assert "return TOC_CONTENT_WIDTH;" in js
        assert (
            "contentWidth: parseInt(readStorage('contentWidth'), 10) || getDefaultContentWidth(fontSize)" in js
        )
        # 舊的視窗寬度特例必須消失
        assert "window.innerWidth >= 1400 ? 1000 : 800" not in js

    def test_real_js_index_page_keeps_unboosted_default_font_size(self):
        """總目錄頁（index / index_trad）不加大預設字級：目錄要多行才好看得完。"""
        js = self._prepaint_js()
        assert "function getBaseFontSize(screenWidth)" in js
        assert "function getFontBoostSteps(screenWidth)" in js
        assert "if (isIndexPage()) {" in js
        # 本檔獨立於 script.js，故自帶頁型判斷，規則須與 00-base.js 相同
        assert "f === 'index.html' || f === 'index_trad.html'" in js
        # 加強級數只在非目錄頁加總；目錄頁直接回傳基礎值
        assert "return base + FONT_SIZE_STEP * getFontBoostSteps(screenWidth);" in js
        idx = js.find("function getDefaultFontSize()")
        base = js.find("return base;", idx)
        boosted = js.find("getFontBoostSteps(screenWidth);", idx)
        assert idx < base < boosted, "目錄頁應先 return base，再走加強分支"

    def test_real_js_font_normal_resets_the_step_to_zero(self):
        """「A」= 回到預設：寫入級數 0。改存級數後不再需要頁型守衛——
        舊版存絕對 px 時，目錄頁寫入會把內文鎖死在緊湊字級。"""
        js = StaticAssetsManager().get_full_js_content()
        idx = js.find("case 'font-normal':")
        assert idx != -1
        block = js[idx:idx + 400]
        assert "fontStep = 0;" in block
        assert "writeStorage(FONT_STEP_KEY, 0);" in block
        assert "localStorage.setItem('fontSize'" not in block
        assert "if (!isIndexPage())" not in block, "存級數後不需要頁型守衛"

    def test_real_js_stores_font_size_as_step_offset_with_migration(self):
        """字級偏好存「相對預設的級數」而非絕對 px，讓偏好在各裝置都成立；
        舊的絕對 px 首次載入換算後移除舊 key。"""
        js = self._prepaint_js()
        assert "const FONT_STEP_KEY = 'fontStep';" in js
        assert "const LEGACY_FONT_SIZE_KEY = 'fontSize';" in js
        # 載入：級數 → 字級，並夾在上下界內
        assert "var step = loadFontStep(base);" in js
        assert "var fontSize = clampFontSize(getDefaultFontSize() + step * FONT_SIZE_STEP);" in js
        # 遷移：以基礎值為基準換算，並清掉舊 key（避免每次載入重跑）
        assert "const step = Math.round((legacy - base) / FONT_SIZE_STEP);" in js
        assert "removeStorage(LEGACY_FONT_SIZE_KEY);" in js
        # 0 是合法級數，不能被當成「沒設定過」
        assert "if (!isNaN(stored)) return stored;" in js
        # 調整後反推級數存檔
        assert "state.fontStep = Math.round((state.fontSize - getDefaultFontSize()) / FONT_SIZE_STEP);" in js
        # 「A（正常）」的選中判準是級數為 0，不是寫死的 px
        assert "if (fontStep === 0) {" in StaticAssetsManager().get_full_js_content()
        assert re.search(r"fontSize\s*===\s*16", js) is None

    def test_real_css_does_not_override_body_line_height(self):
        """媒體查詢不得寫死 body 的 line-height：那會蓋掉 --line-height，
        讓「緊密／正常／寬鬆」三顆鈕在平板／手機上失效。"""
        css = StaticAssetsManager().get_full_css_content()
        # 去掉註解，避免把說明文字裡的 "body { line-height: 1.7 }" 當成真規則
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        assert re.search(r"body\s*\{[^}]*line-height\s*:\s*var\(--line-height\)", css), (
            "body 的行高應由 --line-height 控制"
        )
        # 逐一走訪每個 @media 的「完整」區塊本體（比對大括號配對），
        # 不能只掃開頭幾百字——覆寫規則可能落在區塊深處。
        for m in re.finditer(r"@media[^{]*\{", css):
            start = m.end() - 1
            depth, i = 0, start
            while i < len(css):
                if css[i] == "{":
                    depth += 1
                elif css[i] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            block = css[start:i]
            assert not re.search(r"body\s*\{[^}]*line-height\s*:", block), (
                "媒體查詢內寫死 body line-height 會覆蓋 --line-height：%s" % m.group(0).strip()
            )

    def test_real_css_headings_scale_with_reading_font_size(self):
        """h1–h4 用 em 比例跟著 body 縮放；媒體查詢不得再釘死 px，
        否則字級一放大，平板／手機的標題層級就被壓平。"""
        css = StaticAssetsManager().get_full_css_content()
        for ratio in ("h1 { color: var(--color-primary); font-size: 1.6em;",
                      "h2 { color: var(--color-primary); font-size: 1.3em;",
                      "h3 { color: var(--color-h3); font-size: 1.15em;",
                      "h4 { color: var(--color-h4); font-size: 1em;"):
            assert ratio in css, "缺少 em 化的標題規則：%s" % ratio
        # (?<![\w-]) 排除 .floating-toc-item.level-h3 這類「後綴剛好是 h3」的选择器
        assert not re.search(r"(?<![\w-])h[1-4]\s*\{[^}]*font-size\s*:\s*\d+px", css), (
            "h1–h4 仍有寫死 px，會脫鉤於閱讀設定的字級"
        )
        # 問答署名與時間戳跟著縮放
        assert re.search(r"\.questioner\s*\{[^}]*font-size:\s*1em", css)
        assert re.search(r"\.answerer\s*\{[^}]*font-size:\s*1em", css)
        assert re.search(r"\.question-time\s*\{[^}]*font-size:\s*0\.8em", css)

    def test_real_css_has_anchor_target_highlight(self):
        css = StaticAssetsManager().get_full_css_content()
        assert ".anchor-target-highlight" in css
        assert "@keyframes anchor-target-pulse" in css
        assert "inset 0 0 0 9999px" in css

    def test_real_js_module_order_search_init_before_core(self):
        js = StaticAssetsManager().get_full_js_content()
        # Use function definitions to verify 01a-search-init.js < 01b-search-core.js
        pos_activate = js.find("async function activateSearch")
        pos_update_load_more = js.find("function updateLoadMoreButtons")
        assert pos_activate < pos_update_load_more, "01a-search-init.js should come before 01b-search-core.js"

    def test_real_js_module_order_bookmarks_before_bookmark_ui(self):
        js = StaticAssetsManager().get_full_js_content()
        # Use function definitions to verify 03a-bookmarks.js < 03b-bookmark-ui.js
        pos_migrate = js.find("function migrateOldBookmarks")
        pos_render_index = js.find("function renderIndexTOC")
        assert pos_migrate < pos_render_index, "03a-bookmarks.js should come before 03b-bookmark-ui.js"

    def test_real_js_module_order_bookmark_ui_before_reading_settings(self):
        js = StaticAssetsManager().get_full_js_content()
        # Use function definitions to verify 03b-bookmark-ui.js < 03c-reading-settings.js
        pos_render_index = js.find("function renderIndexTOC")
        pos_font = js.find("function getDefaultFontSize")
        assert pos_render_index < pos_font, "03b-bookmark-ui.js should come before 03c-reading-settings.js"

    def test_real_js_has_para_track_after_qa_audio(self):
        """09b-para-track.js（講經段落跟播）串接在 08-qa-audio.js 之後，
        且 qa-audio 暴露 W2E.qaAudio 介面供其掛接。"""
        js = StaticAssetsManager().get_full_js_content()
        assert "09b-para-track.js" in js
        assert "W2E.qaAudio = {" in js
        pos_api = js.find("W2E.qaAudio = {")
        pos_track = js.find("paraTrackEnabled")
        assert pos_api < pos_track, "08-qa-audio.js exposure must precede 09b-para-track.js"

    def test_real_css_has_para_track_styles(self):
        css = StaticAssetsManager().get_full_css_content()
        assert ".para-track-toggle" in css
        assert ".para-block.para-active" in css
        assert "body.dark-mode .para-block.para-active" in css

    def test_para_track_collects_paragraphs_in_document_order(self):
        """09b 段落歸屬必須以「文件順序」劃講次，不得只掃 h2 的直接兄弟節點。

        09c 經文置頂自2026-10 起由 books2ebook 建置期輸出
        `.sutra-pin-group > .sutra-pin-host > .sutra-text.para-block` 包層，
        經文之後的講解段落因此是 h2 的**孫節點**。舊的 `h2.nextElementSibling`
        掃描只認得第一段經文之前的直屬段落：四十二章 L1 只認 24/63 段、L2 起
        一段都認不到 →「段落跟播」toggle 要麼只跟到一小截、要麼整個不出現。
        """
        js = StaticAssetsManager().get_full_js_content()
        assert "document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT)" in js, \
            "09b must walk the body in document order to find every .para-block"
        # 去掉行註解後才檢查：說明註解裡本來就會提到被淘汰的舊寫法
        code = re.sub(r"^\s*//.*$", "", js, flags=re.M)
        assert "h2.nextElementSibling" not in code, \
            "09b must not rely on h2's direct siblings (nested sutra-pin-group paragraphs)"
        # 講次邊界仍是 h2：任何 h2 結束前一講，含 .qa-play 的 h2 開新講次
        assert "playBtnByH2.get(el)" in js

    def test_para_cursor_only_on_clickable_paragraphs(self):
        """手形游標只能出現在「真的可點播」的段落上。

        `[data-start]` 只代表有時間；不屬於任何講次區段的段落點了不會 seek 也不會
        播放，掛手指頭等於假承諾。因此 09b 在建立講次索引時逐段掛
        `.para-clickable`，CSS 據此上 pointer。
        """
        js = StaticAssetsManager().get_full_js_content()
        assert "classList.add('para-clickable')" in js, \
            "09b must mark clickable paragraphs with .para-clickable"
        css = StaticAssetsManager().get_full_css_content()
        assert "body.para-track-on .para-block.para-clickable {" in css, \
            "cursor:pointer must key off .para-clickable, not [data-start]"
        css_code = re.sub(r"/\*.*?\*/", "", css, flags=re.S)  # 去掉註解再比對選擇器
        assert "body.para-track-on .para-block[data-start]" not in css_code, \
            "a paragraph with a time but no lecture must NOT get cursor:pointer"

    def test_real_js_has_sutra_pin_after_para_track(self):
        """09c-sutra-pin.js（講經經文置頂）串接在 09b-para-track.js 之後。"""
        js = StaticAssetsManager().get_full_js_content()
        assert "09c-sutra-pin.js" in js
        assert "sutraPinEnabled" in js
        assert "sutra-pin-group" in js
        assert "W2E.sutraPin" in js
        # 過長經文放棄置頂的門檻，以及高度變化後重新量測的機制
        # 0.55（2026-09 由 0.45 提高）：預設字級 16→20px 後行高多了 25%，
        # 45% 門檻會把可停留的經文長度從約 16 行砍到 13 行
        assert "TALL_RATIO = 0.55" in js
        assert "ResizeObserver" in js
        assert "MutationObserver" in js
        assert "document.fonts.ready" in js
        pos_track = js.find("paraTrackEnabled")
        pos_pin = js.find("sutraPinEnabled")
        assert pos_track != -1
        assert pos_pin != -1
        assert pos_track < pos_pin, "09b-para-track.js must precede 09c-sutra-pin.js"

    def test_real_css_has_sutra_pin_styles(self):
        css = StaticAssetsManager().get_full_css_content()
        assert ".sutra-pin-host" in css
        assert "position: sticky" in css
        assert ".sutra-pin-group" in css
        assert ".sutra-pin-toggle" in css
        assert "body.sutra-pin-off .sutra-pin-host" in css
        assert "body.sutra-pin-suppress .sutra-pin-host" in css
        assert "body.dark-mode .sutra-pin-toggle" in css


class TestRealVendorAssets:
    """本地自架 vendor 檔（不進模組串接，由 main.py 直接複製到輸出）。"""

    def test_minisearch_vendor_file_exists(self):
        vendor = (
            Path(__file__).resolve().parent.parent
            / "assets" / "js" / "minisearch.min.js"
        )
        assert vendor.exists(), "assets/js/minisearch.min.js 應隨 repo 自架"
        head = vendor.read_text(encoding="utf-8")[:400]
        assert "MiniSearch" in head or "minisearch" in head.lower()

    def test_js_modules_have_aria_expanded_sync(self):
        """TOC 展開鈕 aria-expanded 同步（P2-17）。"""
        js = StaticAssetsManager().get_full_js_content()
        assert "setTocIconState" in js
        assert "aria-expanded" in js

    def test_js_modules_have_ensure_minisearch_fallback(self):
        """本地 MiniSearch 失蹤時的 CDN 動態兜底（P1-7）。"""
        js = StaticAssetsManager().get_full_js_content()
        assert "ensureMiniSearchLoaded" in js

    def test_css_has_print_and_reduced_motion(self):
        css = StaticAssetsManager().get_full_css_content()
        assert "@media print" in css
        assert "prefers-reduced-motion" in css

    def test_css_has_content_visibility(self):
        css = StaticAssetsManager().get_full_css_content()
        assert "content-visibility: auto" in css
        assert "contain-intrinsic-size" in css

    def test_css_has_cjk_font_stack(self):
        css = StaticAssetsManager().get_full_css_content()
        assert "PingFang" in css and "Microsoft JhengHei" in css


# ---------------------------------------------------------------------------
# 2026-09 UX 改善：新模組必須出現在串接產物中（真實 assets 樹）
# ---------------------------------------------------------------------------



def test_real_js_bundle_contains_ux_modules():
    mgr = StaticAssetsManager()  # 預設即真實 assets 目錄
    js = mgr.get_full_js_content()
    for marker in [
        "kb-focus",             # 14-search-plus 鍵盤導覽
        "w2e-toc-backdrop",     # 15-mobile-toc
        "anchor-share",         # 16-jump-share（標題錨點分享）
        "theme-dark-neutral",   # 02-reader-ux／04-events（墨夜主題鈕）
        "sw.js",                # 17-theme-pwa（PWA 註冊）
    ]:
        assert marker in js, f"串接後的 script.js 缺少 {marker}"


# ---------------------------------------------------------------------------
# 長文載入效能（2026-10）：overlay 惰性建立、章節頁預取、經文置頂包層
# ---------------------------------------------------------------------------

_JS_MODULES = Path(__file__).resolve().parents[1] / "assets" / "js" / "modules"


def test_qa_player_jump_tooltip_has_both_language_variants():
    """時間列「回到播放中的答疑段落」按鈕的 hover 說明須繁／簡各一份。"""
    text = (_JS_MODULES.parent / "i18n-text.js").read_text(encoding="utf-8")
    start = text.index("jumpToSegment:")
    block = text[start:text.index("}", start)]
    assert "simplified:" in block and "traditional:" in block
    assert "回到当前播放的答疑段落" in block
    assert "回到目前播放的答疑段落" in block


def test_qa_actions_overlay_is_lazy():
    """02-reader-ux 的 .qa-actions 改為 IntersectionObserver 惰性建立。

    啟動一次建全頁 overlay（楞伽經 4265 段 ≈ 1.7 萬節點；問答錄2 04 章
    ≈ 4.8 萬）是長文頁 DOMContentLoaded 的主要成本之一；按鈕本來就只在
    hover/focus 顯示，接近視窗才建立行為等價。position: relative 的定位
    基準改由 01a-layout.css 供給，不得再逐塊寫行內 style。
    """
    src = (_JS_MODULES / "02-reader-ux.js").read_text(encoding="utf-8")
    assert "function addQAActionsToElement" in src
    assert "function addQAActions()" in src
    assert "IntersectionObserver" in src
    assert "rootMargin: '600px 0px'" in src
    # 冪等護欄：同一元素不得重複建 overlay
    assert "dataset.qaActions" in src
    # 行內 position 寫入已移交 CSS
    assert "style.position" not in src
    css = StaticAssetsManager().get_full_css_content()
    assert ".question, .answer, .para-block { position: relative; }" in css


def test_chapter_prefetch_module_in_bundle():
    """18-chapter-prefetch.js：章節頁預取暖機 SW PAGES_CACHE（掛在 17 之後）。"""
    mgr = StaticAssetsManager()
    js = mgr.get_full_js_content()
    for marker in [
        "18-chapter-prefetch.js",
        "priority: 'low'",       # 不搶點擊的頻寬
        "connectionAllowsBulk",  # saveData／2g/3g 守門
        "pointerenter",          # 指標意圖即時預取
    ]:
        assert marker in js, f"串接後的 script.js 缺少 {marker}"
    assert js.find("17-theme-pwa.js") < js.find("18-chapter-prefetch.js"), \
        "18-chapter-prefetch.js 必須串接在 17-theme-pwa.js 之後"
    src = (_JS_MODULES / "18-chapter-prefetch.js").read_text(encoding="utf-8")
    # 跨語言頁（*_trad.html）刻意不預取，避免資料量翻倍
    assert "_trad\\.html?" in src
    # 只在兩套電子書目錄作用
    assert "wenda2_ebook|ebook" in src


def test_sutra_pin_reuses_build_time_groups_and_measures_lazily():
    """09c：建置期包層直接沿用（不動 DOM）、量測接近視窗才量且讀寫分批。"""
    src = (_JS_MODULES / "09c-sutra-pin.js").read_text(encoding="utf-8")
    # 建置期包層偵測：host 的父層已是 .sutra-pin-group → 跳過 DOM 手術
    assert "parent.classList.contains('sutra-pin-group')" in src
    # 量測惰性化：IO 前緣量一次、之後只重算已量過的群
    assert "measuredGroups" in src
    assert "rootMargin: '100px 0px'" in src
    # 無 IO 後備仍全量（行為同舊版）
    assert "measureGroups(groups)" in src
    # 讀寫分批：先讀完本批高度再一次寫 class/inline style
    assert "var heights = [];" in src
    # 舊的「啟動即全量掃」不得復活
    assert "groups.forEach(function (g) {\n        var sutra" not in src


def test_real_js_bundle_drops_reading_resume_module():
    """「上次讀到 XX%／回到位置」提示條（11-reading-resume.js）已於 2026-10 徹底移除。

    模組檔刪除（編號 11 保留空缺、不重排）；簡繁切換的原位恢復改由
    10-search-return.js 消化 w2e:langjump（見其測試）。
    """
    mgr = StaticAssetsManager()
    for bundle in (mgr.get_full_js_content(), mgr.get_full_css_content()):
        assert "w2e:readpos" not in bundle
        assert "w2e-resume-bar" not in bundle
        assert "上次讀到" not in bundle and "上次读到" not in bundle
        assert "回到位置" not in bundle
    assert not (Path(__file__).resolve().parents[1]
                / "assets" / "js" / "modules" / "11-reading-resume.js").exists()


def test_real_bundles_drop_audio_resume_module():
    """跨頁續播膠囊與「回到段落」已於 2026-12 徹底移除（編號 13 保留空缺）。"""
    mgr = StaticAssetsManager()
    for bundle in (mgr.get_full_js_content(), mgr.get_full_css_content()):
        for marker in ("w2e:playerState", "w2e-audio-resume", "回到段落",
                       "13-player-persist.js"):
            assert marker not in bundle, f"殘留跨頁續播功能：{marker}"
    assert not (_JS_MODULES / "13-player-persist.js").exists()


def test_langjump_consumed_by_search_return_module():
    """w2e:langjump（簡繁切換原位恢復）改由 10-search-return.js 消化：
    有 id 就精準定位、只有 frac 就比例恢復，讀完即清 key。"""
    src = (Path(__file__).resolve().parents[1]
           / "assets" / "js" / "modules" / "10-search-return.js").read_text(encoding="utf-8")
    assert "w2e:langjump" in src
    assert "scrollToFraction" in src
    assert "removeItem" in src


def test_real_css_bundle_contains_ux_module():
    mgr = StaticAssetsManager()  # 預設即真實 assets 目錄
    css = mgr.get_full_css_content()
    for marker in [
        ".dark-neutral",        # 墨夜面板
        ".anchor-share",
        "mark.w2e-hl",
    ]:
        assert marker in css, f"串接後的 style.css 缺少 {marker}"


def test_homepage_bookmark_manager_block_is_removed():
    """首頁（總目錄）底部的「我的書籤」管理區塊已移除（12-bookmarks-manager.js 刪除）。

    浮動目錄面板的書籤分頁（02-reader-ux 的分頁標籤）不在此限，仍應存在。
    """
    mgr = StaticAssetsManager()
    for bundle in (mgr.get_full_js_content(), mgr.get_full_css_content()):
        assert "w2e-bm-" not in bundle, "殘留首頁書籤管理區塊（.w2e-bm-*）樣式/腳本"
    # 模組檔本身已刪除（編號 12 保留空缺、不重排）
    assert not (Path(__file__).resolve().parents[1]
                / "assets" / "js" / "modules" / "12-bookmarks-manager.js").exists()
    # 側邊浮動目錄的書籤分頁仍在
    assert "bookmarks-list" in mgr.get_full_js_content()


def test_real_bundles_drop_persistent_backtop_button():
    """常駐回到頂端鈕已移除：回到頂端只留功能選單（data-action="top"）內的 ↑。"""
    mgr = StaticAssetsManager()
    assert "w2e-backtop" not in mgr.get_full_js_content()
    assert "w2e-backtop" not in mgr.get_full_css_content()
    assert 'data-action="top"' in mgr.get_full_js_content()


def test_search_plus_focus_reset_uses_mutation_observer():
    """14-search-plus 的鍵盤焦點重置必須用 MutationObserver。

    Chrome 已移除 DOMSubtreeModified 支援（監聽不觸發且每頁 console 報錯），
    只允許作為 MutationObserver 不可用時的降級路徑出現。
    """
    src = (Path(__file__).resolve().parents[1]
           / "assets" / "js" / "modules" / "14-search-plus.js").read_text(encoding="utf-8")
    assert "new MutationObserver(clearFocus)" in src
    assert "observe(resultsList" in src
    # 棄用事件只能出現在 if/else 降級分支的 addEventListener 呼叫
    assert "addEventListener('DOMSubtreeModified'" in src
    # 其餘出現次數限於說明註解（≤2：降級分支附近 + 說明）；禁止新增其他用途
    assert src.count("DOMSubtreeModified") <= 2
    # MutationObserver 是主路徑（if 在前、else 降級在後）
    assert src.index("typeof MutationObserver === 'function'") < src.index("addEventListener('DOMSubtreeModified'")


def test_share_toast_uses_gettext_for_traditional():
    """04-events 分享 toast 不得硬編「鏈接已複製」——繁體頁應顯示「連結」。"""
    src = (Path(__file__).resolve().parents[1]
           / "assets" / "js" / "modules" / "04-events.js").read_text(encoding="utf-8")
    assert "getText('页面链接已复制', '頁面連結已複製')" in src
    assert "'段落連結已複製'" in src and "'問題連結已複製'" in src and "'回答連結已複製'" in src
    # 硬編舊字串不得殘留（含 toast 與註解）
    assert "鏈接已複製" not in src


# ---------------------------------------------------------------------------
# 側邊欄跳轉收斂：浮動目錄／書籤項與 # 錨點同一套 settle（2026-10 修正）
# ---------------------------------------------------------------------------

def test_sidebar_jump_paths_settle():
    """側邊欄（浮動目錄／書籤）跳到「從未渲染」的遠處內容時，content-visibility
    的估算高度會在捲動途中換成真實高度，一次性 scrollIntoView 必然落偏
    （使用者須點兩三次才定位）。這些路徑必須與 05 的 # 錨點同用收斂迴圈。
    """
    # 04-events：浮動目錄項 + 書籤項
    ev = (_JS_MODULES / "04-events.js").read_text(encoding="utf-8")
    assert "settleInPageAnchor(element)" in ev, "浮動目錄項點擊後必須收斂"
    assert "settleAnchorTo(element)" in ev, "書籤項點擊後必須收斂"
    # 書籤項的對齊方式須與 03d handleInitialAnchor 同規則（讓位 → start，否則 center）
    assert "anchorNeedsHeadroom(element) ? 'start' : 'center'" in ev
    # 05：收斂迴圈扣除 scroll-margin-top（經文置頂讓位高度），並掛上 W2E 供隔離 IIFE 呼叫
    sv = (_JS_MODULES / "05-search-btn-visibility.js").read_text(encoding="utf-8")
    assert "scrollMarginTop" in sv, "want 必須扣除目標的 scroll-margin-top"
    assert "W2E.settleInPageAnchor = settleInPageAnchor;" in sv
    # 03b：首頁目錄清單的頁內 # 跳轉
    bm = (_JS_MODULES / "03b-bookmark-render.js").read_text(encoding="utf-8")
    assert "settleInPageAnchor(el)" in bm
    # 16 / 09：隔離 IIFE 經 W2E 呼叫
    jp = (_JS_MODULES / "16-jump-share.js").read_text(encoding="utf-8")
    assert "window.W2E.settleInPageAnchor" in jp
    lb = (_JS_MODULES / "09-image-lightbox.js").read_text(encoding="utf-8")
    assert "window.W2E.settleInPageAnchor" in lb


# ---------------------------------------------------------------------------
# 墨夜（dark-neutral）鏡像補遺：分頁 active 提示與同病規則（2026-10 修正）
# ---------------------------------------------------------------------------

_DARK_NEUTRAL_MUST_MIRROR = [
    # 狀態提示（被 06 同特異度基礎鏡像蓋掉 → 消失）
    "body.dark-mode.dark-neutral .floating-toc-tab.active",
    "body.dark-mode.dark-neutral .toc-level-btn.active",
    "body.dark-mode.dark-neutral .toc-level-btn:hover",
    "body.dark-mode.dark-neutral .floating-level-btn.active",
    "body.dark-mode.dark-neutral .floating-level-btn:hover",
    "body.dark-mode.dark-neutral .ctrl-btn:hover",
    "body.dark-mode.dark-neutral .qa-btn:hover",
    "body.dark-mode.dark-neutral .ctrl-btn.font-adjust.clicked",
    "body.dark-mode.dark-neutral .lang-switch a:hover",
    "body.dark-mode.dark-neutral .nav-footer a:hover",
    "body.dark-mode.dark-neutral .toc-expand-icon:hover",
    # 硬編碼粉色/暗紫殘留
    "body.dark-mode.dark-neutral .search-container",
    "body.dark-mode.dark-neutral #search-input",
    "body.dark-mode.dark-neutral .search-result-item",
    "body.dark-mode.dark-neutral .toc-item.toc-level-3 > a",
    "body.dark-mode.dark-neutral .toc ul ul ul > li > a",
    "body.dark-mode.dark-neutral .qa-play--disabled",
    "body.dark-mode.dark-neutral .qa-opening",
    "body.dark-mode.dark-neutral .qa-player-progress",
    "body.dark-mode.dark-neutral .reading-toolbar::-webkit-scrollbar-track",
    "body.dark-mode.dark-neutral .floating-toc-content::-webkit-scrollbar-track",
]


def test_dark_neutral_mirror_state_and_pink_overrides():
    """墨夜面板：06 的基礎鏡像規則與 00–05 來源規則同特異度且更晚出現，
    會把 active/hover 狀態整個蓋掉（floating-toc-tab.active 即此病——
    「目錄／書籤」分頁在墨夜下無任何提示）；硬編碼粉色值則直接漏進
    中性暖金面板。補遺區必須逐一覆寫（見 frontend-css spec 的
    Dark-Neutral Mirror Completeness 需求）。
    """
    css = StaticAssetsManager().get_full_css_content()
    for sel in _DARK_NEUTRAL_MUST_MIRROR:
        assert sel in css, f"墨夜鏡像缺少 {sel}"
    # 分頁 active 提示必須有暖金文字＋底線（不是只靠 bold）
    assert ("body.dark-mode.dark-neutral .floating-toc-tab.active {\n"
            "    color: var(--color-neutral-accent-2);") in css


def test_question_and_answer_backgrounds_are_distinct_in_every_theme():
    """問題與回答的底色在日間、夜間、墨夜都必須明確不同。

    舊樣式的夜間／墨夜回答漸層都從問題區塊的同一個表面色起步，視覺上
    看起來就像問題與回答共用同一塊背景；本測試守住各主題的獨立底色。
    """
    css = StaticAssetsManager().get_full_css_content()

    # 日間：問題為純白，回答從淡暖色起步。
    assert re.search(r"\.question\s*\{[^}]*background:\s*#fff;", css, re.S)
    assert re.search(
        r"\.answer\s*\{[^}]*background:\s*linear-gradient\(135deg, #fff8f0 0%,",
        css,
        re.S,
    )

    # 夜間：問題為較亮的 plum 表面；回答從頁面深色起步。
    assert "body.dark-mode .question { background: #4a2c3a;" in css
    assert "body.dark-mode .answer { background: var(--gradient-answer-dark);" in css
    assert (
        "--gradient-answer-dark:    linear-gradient(135deg, "
        "var(--color-bg-page-dark) 0%, #2d1627 100%);"
    ) in css
    assert "--color-bg-page-dark:  #3b1c32;" in css

    # 墨夜：問題為 neutral surface；回答從 neutral page 背景起步。
    assert "body.dark-neutral .question { background: var(--color-neutral-surface);" in css
    assert "body.dark-neutral .answer { background: var(--gradient-answer-neutral);" in css
    assert (
        "body.dark-mode.dark-neutral .answer { background: "
        "var(--gradient-answer-neutral);"
    ) in css
    assert (
        "--gradient-answer-neutral: linear-gradient(135deg, "
        "var(--color-neutral-bg) 0%, #101218 100%);"
    ) in css
    assert "--color-neutral-bg:        #16181d;" in css
    assert "--color-neutral-surface:   #20242c;" in css


def test_sidebar_autoscroll_never_scrolls_window():
    """03d 側欄面板同步不得用 scrollIntoView（2026-10 閃跳修正）。

    scrollIntoView 會連帶捲動所有可捲動祖先——包括視窗。側欄面板是
    position: fixed，項目根本不會隨視窗捲動而移動，瀏覽器卻仍會為了
    「把項目對齊視窗中央」捲動視窗，把文件拉離閱讀位置。這個第二個
    捲動寫入者與 05 收斂迴圈互搶捲軸＝目錄跳轉時畫面在原位置與目標
    之間來回閃跳 3-4 秒才定格。只准捲動 .floating-toc-content。
    """
    src = (_JS_MODULES / "03d-reading-settings.js").read_text(encoding="utf-8")
    # 註解允許提及（說明為何禁用）；實際呼叫（帶參數物件）不得存在
    assert "activeItem.scrollIntoView({" not in src, "面板同步只可捲動面板內容"
    assert "querySelector('.floating-toc-content')" in src
    assert "content.scrollTo(" in src

    # 收斂迴圈（05 與 03d）：先等發動的平滑捲動結束才開始修正——瞬時
    # scrollTo 會中途砍掉平滑動畫，兩個寫入者同時在場畫面就是抖動。
    for name in ("05-search-btn-visibility.js", "03d-reading-settings.js"):
        mod = (_JS_MODULES / name).read_text(encoding="utf-8")
        assert "waitAnimation" in mod, f"{name} 收斂前必須等平滑捲動結束"
        assert "外部捲動介入" in mod, f"{name} 須能回報互搶證據（w2e:scrollDebug）"

    # 偵錯開關：預設關閉，localStorage 'w2e:scrollDebug'='1' 開啟
    base = (_JS_MODULES / "00-base.js").read_text(encoding="utf-8")
    assert "function scrollDebugOn" in base


def test_settle_loops_are_single_flight():
    """收斂迴圈「單飛」（2026-10 連點閃跳修正）。

    收斂迴圈最短要跑 1.8s（MIN_TICKS=12）；使用者在這期間再點另一個
    目錄項，兩個 want 不同的迴圈會同時對視窗 scrollTo 互搶——畫面在
    兩個目標間來回閃跳（使用者 console 實測：stable 不斷歸零、兩個
    want 交錯）。每個回合必須持有 w2eSettleRunId 編號，較新的跳轉使
    舊迴圈立即讓位（含等動畫階段）。
    """
    base = (_JS_MODULES / "00-base.js").read_text(encoding="utf-8")
    assert "let w2eSettleRunId = 0;" in base, "單飛編號須宣告在共用 scope"

    for name in ("05-search-btn-visibility.js", "03d-reading-settings.js"):
        mod = (_JS_MODULES / name).read_text(encoding="utf-8")
        assert "++w2eSettleRunId" in mod, f"{name} 啟動收斂須取得回合編號"
        # 迴圈本體與等動畫階段都要讓位（各出現 2 次）
        assert mod.count("myRun !== w2eSettleRunId") == 2, \
            f"{name} tick 與 waitAnimation 都要檢查是否已被取代"

    # 偵錯輸出不得殘留「省略值屬性」字面量（2026-10 曾因 { 第: tries, 次嘗試 }
    # 的 次嘗試 被當成未定義變數 → debug 開啟時 ReferenceError 當場炸掉迴圈，
    # 反而「修好」了互搶、關掉又復發的假象）
    for name in ("05-search-btn-visibility.js", "03d-reading-settings.js"):
        mod = (_JS_MODULES / name).read_text(encoding="utf-8")
        assert "次嘗試" not in mod


def test_dev_console_logs_are_gated():
    """開發日誌一律 gate 在 'w2e:debug' 之後（2026-10 console 減噪）。

    一般使用者的 console 必須乾淨：模組裡所有診斷 console.log（搜尋
    索引建立、目錄層級選擇、浮動按鈕、字級套用、IndexedDB 快取…）都
    要掛在 debugOn() / W2E_DEBUG 之後（預設零輸出）；錯誤路徑的
    console.warn/error 不在此限（真錯誤仍要能看到）。
    """
    gated_modules = ["01a-search-init.js", "01b-search-index.js",
                     "01e-search-ui.js", "03a-bookmark-data.js",
                     "06-toc-collapse.js", "07-floating-controls.js"]
    for m in gated_modules:
        src = (_JS_MODULES / m).read_text(encoding="utf-8")
        assert not re.search(r'^\s*console\.log\(', src, flags=re.M), \
            f"{m} 不得有未 gate 的 console.log"
        assert "debugOn()" in src, f"{m} 的日誌須經 debugOn() gate"

    assets_js = _JS_MODULES.parent
    for standalone in ("reading-prepaint.js", "search-cache.js"):
        src = (assets_js / standalone).read_text(encoding="utf-8")
        assert not re.search(r'^\s*console\.log\(', src, flags=re.M), \
            f"{standalone} 不得有未 gate 的 console.log"
        assert "W2E_DEBUG" in src, f"{standalone} 須自持 W2E_DEBUG 開關"

    base = (_JS_MODULES / "00-base.js").read_text(encoding="utf-8")
    assert "function debugOn" in base, "debugOn() 須宣告在共用 scope"
    assert "'w2e:debug'" in base
