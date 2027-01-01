"""支援國際化的HTML模板管理"""

from typing import Dict, Any
from config.settings import Constants
from utils.config_utils import get_i18n_text
from generators.toc_generator import DEFAULT_TOC_LEVEL_CHAPTER

# 章節頁模板渲染的層級按鈕（data-level 2/3/4）。
# ⚠️ 需與 JS 06-toc-collapse.js 的可選層級範圍一致。
_LEVEL_BTN_LEVELS_CHAPTER = (2, 3, 4)


# 防閃爍（P2-21/P2-23）：在 <head> 內同步執行，首繪前依偏好（或首次造訪的
# 作業系統深色偏好）把 dark-mode 掛到 <html>，並把決定結果存到
# window.__W2E_THEME_*，供 DARK_MODE_BODY_PREPAINT_SCRIPT 於 <body> 開頭
# 取用。00-base.js 於 DOM 就緒後重新套用 <body>（冪等）並移除 <html> 上的
# 暫時類別。
DARK_MODE_PREPAINT_SCRIPT = """<script>
try {
  var __dm = localStorage.getItem('darkMode');
  if (__dm === null && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) __dm = 'true';
  window.__W2E_THEME_DARK = (__dm === 'true');
  window.__W2E_THEME_NEUTRAL = window.__W2E_THEME_DARK && localStorage.getItem('w2e:darkPalette') === 'neutral';
  if (window.__W2E_THEME_DARK) {
    document.documentElement.classList.add('dark-mode');
    if (window.__W2E_THEME_NEUTRAL) document.documentElement.classList.add('dark-neutral');
  }
} catch (e) {}
</script>"""

# 防閃爍（內容層）：所有內容配色都掛在 body.dark-mode（html.dark-mode 只改
# canvas 底色），而 body 的類別原本要到 deferred script.js（DOM 就緒）才由
# 00-base.js 補上——頁面切換時首繪會先以日間配色繪製、再整頁轉暗（夜讀時
# 特別刺眼）。故在 <body> 的第一個子元素位置同步執行此腳本，把 head 腳本
# 的決定套到 <body>：任何後續內容的首繪就已經是夜間配色。此後 00-base.js /
# 17-theme-pwa.js 的啟動邏輯照舊執行（同鍵值，冪等），行為不變。
# 放在 <head> 做不到這件事——當時 <body> 還不存在。
DARK_MODE_BODY_PREPAINT_SCRIPT = """<script>
try {
  if (window.__W2E_THEME_DARK) {
    document.body.classList.add('dark-mode');
    if (window.__W2E_THEME_NEUTRAL) document.body.classList.add('dark-neutral');
  }
} catch (e) {}
</script>"""


class I18nTemplateManager:
    """支援國際化的HTML模板管理器"""
    
    def __init__(self):
        self._templates = {}
        self._load_templates()
    
    def _load_templates(self):
        """加載所有模板"""
        self._templates['chapter'] = self._get_chapter_template()
        self._templates['index'] = self._get_index_template()
    
    def get_template(self, template_name: str) -> str:
        """獲取模板"""
        if template_name not in self._templates:
            raise ValueError(f"未知的模板名稱: {template_name}")
        return self._templates[template_name]
    
    def render_chapter(self, is_traditional: bool = False, **kwargs) -> str:
        """渲染章節模板"""
        # 獲取國際化文字
        i18n_kwargs = self._get_chapter_i18n_kwargs(is_traditional)
        i18n_kwargs.update(kwargs)
        
        # 設置favicon默認值
        if 'favicon_tag' not in i18n_kwargs:
            i18n_kwargs['favicon_tag'] = ''
        # QA 來源橫幅僅 QA 章節有，其餘章節預設為空字串以維持相容
        if 'qa_banner' not in i18n_kwargs:
            i18n_kwargs['qa_banner'] = ''
        # SEO head 預設值（未提供時保持舊行為，方便最小重建與測試）
        i18n_kwargs.setdefault('html_lang', 'zh-Hant' if is_traditional else 'zh-Hans')
        i18n_kwargs.setdefault('seo_title', i18n_kwargs.get('title', ''))
        i18n_kwargs.setdefault('seo_head', '')
        # 章節頁層級按鈕列。只渲染「該章確實有標題」的層級，且 active 標在
        # 實際解析出的顯示層級上 —— 兩者都必須與 JS 的
        # detectAndHideLevelButtons() / selectValidLevel() 一致，否則
        # script.js 啟動後會藏按鈕、搬高亮，使用者看到控制列位移與按鈕跳動。
        i18n_kwargs.setdefault(
            'chapter_toc_level_btns',
            self.build_level_buttons(
                _LEVEL_BTN_LEVELS_CHAPTER, DEFAULT_TOC_LEVEL_CHAPTER
            ),
        )

        return self.get_template('chapter').format(**i18n_kwargs)

    @staticmethod
    def build_level_buttons(levels, active_level: int, present_levels=None) -> str:
        """渲染「顯示層級」按鈕列，``active_level`` 該顆帶 ``.active``。

        ``present_levels`` 給定時，只渲染該章確實有標題的層級（對應 JS
        ``detectAndHideLevelButtons()`` 會隱藏按鈕的層級）。少一層按鈕，
        控制列就少一顆圓鈕的寬度；若留到 JS 才隱藏，控制列會在首繪後縮短
        而造成位移。

        與 ``_toc_header_controls()``（books2ebook）同構；繁簡化交由呼叫端的
        i18n_processor 處理，故此處固定輸出簡體標題。
        """
        if present_levels is not None:
            usable = [lv for lv in levels if lv in present_levels]
            # 全章都沒有任何標題時，仍保留按鈕列（與 JS 一致：至少有一顆）
            levels = usable or list(levels)
            if active_level not in levels:
                active_level = levels[0]
        btns = []
        for lv in levels:
            act = " active" if lv == active_level else ""
            title = "显示第%d层" % lv if lv == levels[0] else "显示前%d层" % lv
            btns.append(
                '<button class="toc-level-btn%s" data-level="%d" title="%s">%s</button>'
                % (act, lv, title, lv)
            )
        return "".join(btns)
    
    def render_index(self, is_traditional: bool = False, **kwargs) -> str:
        """渲染首頁模板"""
        # 獲取國際化文字
        i18n_kwargs = self._get_index_i18n_kwargs(is_traditional)
        i18n_kwargs.update(kwargs)
        
        # 設置favicon默認值
        if 'favicon_tag' not in i18n_kwargs:
            i18n_kwargs['favicon_tag'] = ''
        # SEO head 預設值
        i18n_kwargs.setdefault('html_lang', 'zh-Hant' if is_traditional else 'zh-Hans')
        i18n_kwargs.setdefault('seo_title', i18n_kwargs.get('book_title', ''))
        i18n_kwargs.setdefault('seo_head', '')
            
        return self.get_template('index').format(**i18n_kwargs)
    
    def _get_chapter_i18n_kwargs(self, is_traditional: bool) -> Dict[str, str]:
        """獲取章節頁面的國際化文字"""
        return {
            'ebook_toc_text': get_i18n_text(
                'navigation.ebook_toc',
                is_traditional,
                '📖 問答錄2總目錄' if is_traditional else '📖 问答录2总目录',
            ),
            'chapter_toc_title': get_i18n_text('navigation.chapter_toc', is_traditional, '本章目錄'),
            'previous_chapter': get_i18n_text('ui.previous_chapter', is_traditional, '上一章'),
            'next_chapter': get_i18n_text('ui.next_chapter', is_traditional, '下一章'),
            'show_level': get_i18n_text('level_control.show_level', is_traditional, '顯示層級'),
            'level': get_i18n_text('level_control.level', is_traditional, '層級'),
            'collapse_expand_level_control': get_i18n_text('level_control.collapse_expand', is_traditional, '收縮/展開層級控制'),
            'dark_mode_prepaint': DARK_MODE_PREPAINT_SCRIPT,
            'dark_mode_body_prepaint': DARK_MODE_BODY_PREPAINT_SCRIPT,
        }
    
    def _get_index_i18n_kwargs(self, is_traditional: bool) -> Dict[str, str]:
        """獲取首頁的國際化文字"""
        return {
            'table_of_contents': get_i18n_text('table_of_contents', is_traditional, '目錄'),
            'activate_search': get_i18n_text('search.activate_search', is_traditional, '🔍 啟用全文搜尋'),
            'search_placeholder': get_i18n_text('search.search_placeholder', is_traditional, '搜尋全文內容...'),
            'search_initializing': get_i18n_text('search.search_initializing', is_traditional, '正在初始化搜尋功能...'),
            'show_more': get_i18n_text('search.show_more', is_traditional, '顯示更多'),
            'show_all': get_i18n_text('search.show_all', is_traditional, '顯示全部'),
            'clear_search': get_i18n_text('search.clear_search', is_traditional, '清除搜尋'),
            'collapse_search': get_i18n_text('search.collapse_search', is_traditional, '收起搜尋'),
            'scope_label': get_i18n_text('search.scope_label', is_traditional, '搜尋範圍'),
            'scope_question': get_i18n_text('search.scope_question', is_traditional, '問題'),
            'scope_answer': get_i18n_text('search.scope_answer', is_traditional, '回答'),
            'scope_both': get_i18n_text('search.scope_both', is_traditional, '兩者'),
            'show_level': get_i18n_text('level_control.show_level', is_traditional, '顯示層級'),
            'level': get_i18n_text('level_control.level', is_traditional, '層級'),
            'collapse_expand_level_control': get_i18n_text('level_control.collapse_expand', is_traditional, '收縮/展開層級控制'),
            'bookmarks': get_i18n_text('navigation.bookmarks', is_traditional, '書籤'),
            'my_bookmarks': get_i18n_text('navigation.my_bookmarks', is_traditional, '我的書籤'),
            'chapter_directory': get_i18n_text('navigation.chapter_directory', is_traditional, '章節目錄'),
            'function_menu': get_i18n_text('ui.function_menu', is_traditional, '功能選單'),
            'settings': get_i18n_text('ui.settings', is_traditional, '設置'),
            'back_to_top': get_i18n_text('ui.back_to_top', is_traditional, '回到頂部'),
            'site_home_text': get_i18n_text('navigation.site_home', is_traditional, '🏠 首頁' if is_traditional else '🏠 首页'),
            'site_home_href': "../index.html",
            'cross_href': "../ebook/index_trad.html" if is_traditional else "../ebook/index.html",
            'cross_text': get_i18n_text('navigation.cross_ebook', is_traditional, '📚 坐禪與講經' if is_traditional else '📚 坐禅与讲经'),
            'cross_qa2_href': "../qa2/index_trad.html" if is_traditional else "../qa2/index.html",
            'cross_qa2_text': get_i18n_text('navigation.cross_qa2', is_traditional, '新版問答錄2' if is_traditional else '新版问答录2'),
            'dark_mode_prepaint': DARK_MODE_PREPAINT_SCRIPT,
            'dark_mode_body_prepaint': DARK_MODE_BODY_PREPAINT_SCRIPT,
            'minisearch_script': (
                f'<script src="{Constants.MINISEARCH_LOCAL_PATH}" defer></script>'
                if Constants.MINISEARCH_LOCAL_PATH else ''
            ),
        }
    
    def _get_chapter_template(self) -> str:
        """章節頁面模板"""
        return '''<!DOCTYPE html>
<html lang="{html_lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{seo_title}</title>
{seo_head}
<meta name="theme-color" content="#e75480">
<link rel="manifest" href="/manifest.webmanifest">
{dark_mode_prepaint}
{favicon_tag}
<link rel="stylesheet" href="assets/css/style.css">
<!-- 閱讀設置首繪前套用。同步載入（不可 defer）、且必須在樣式表之後；
     理由見 openspec/specs/frontend-js/spec.md「Reading Settings Pre-Paint」。 -->
<script src="assets/js/reading-prepaint.js"></script>
<script src="assets/js/i18n-text.js"></script>
<script src="assets/js/script.js" defer></script>
<script src="/lang-switch.js" defer></script>
</head>
<body>
{dark_mode_body_prepaint}
<div id="top"></div>
<header class="header-nav">
  <nav class="nav-home" aria-label="站內導覽">
    <a href="{home_link}">{ebook_toc_text}</a>
  </nav>
  <div class="lang-switch">
    {lang_switch_links}
  </div>
</header>

<div class="top-nav">
{top_nav_links}
</div>

<main>
{chapter_title}

{qa_banner}

<!-- 章節TOC標題和層級控制的水平布局 -->
<div class="toc-header-container">
  <h2 id="chapter-toc-header">{chapter_toc_title}</h2>
  <div class="toc-level-controls">
    <div class="toc-level-label">{show_level}</div>
    <div class="toc-level-buttons-vertical">{chapter_toc_level_btns}</div>
  </div>
</div>

<div class="toc" id="chapter-toc">
{chapter_toc}
</div>

<!-- 滚动时显示的浮动层级控制按钮 -->
<div class="floating-level-controls" id="floating-level-controls" style="display: none;">
  <button class="floating-level-toggle" id="floating-level-toggle" title="{collapse_expand_level_control}">⇄</button>
  <div class="floating-level-content">
    <div class="floating-level-label">{level}</div>
    <div class="floating-level-buttons">
      <button class="floating-level-btn" data-level="2" title="显示第2层">2</button>
      <button class="floating-level-btn active" data-level="3" title="显示前3层">3</button>
      <button class="floating-level-btn" data-level="4" title="显示前4层">4</button>
    </div>
  </div>
</div>

{content}

<div class="nav-footer">
{prev_link}
{next_link}
</div>
</main>
</body>
</html>'''
    
    def _get_index_template(self) -> str:
        """首頁模板"""
        return '''<!DOCTYPE html>
<html lang="{html_lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{seo_title}</title>
{seo_head}
<meta name="theme-color" content="#e75480">
<link rel="manifest" href="/manifest.webmanifest">
{dark_mode_prepaint}
{favicon_tag}
<link rel="stylesheet" href="assets/css/style.css">
<!-- 閱讀設置首繪前套用：見章節頁模板的說明（不可 defer，且須在樣式表之後）。 -->
<script src="assets/js/reading-prepaint.js"></script>
{minisearch_script}
<script src="assets/js/i18n-text.js"></script>
<!-- search-cache.js 僅在 initSearch()（使用者點擊或 #q= 還原）時才被讀取，
     defer 即可（defer 依文件順序先於 script.js 執行，searchCacheManager
     必已就緒）；同步載入會多擋 14KB 的首繪——ebook/ 的頁面即不把它放在
     render-blocking 路徑上（見 books2ebook html_generator），兩邊對齊。 -->
<script src="assets/js/search-cache.js" defer></script>
<script src="assets/js/script.js" defer></script>
<script src="/lang-switch.js" defer></script>
</head>
<body>
{dark_mode_body_prepaint}
<header class="header-nav index-header">
  <nav class="nav-home" aria-label="站內導覽">
    <a href="{site_home_href}">{site_home_text}</a> | <a href="{cross_href}">{cross_text}</a> | <a href="{cross_qa2_href}">{cross_qa2_text}</a>
  </nav>
  <div class="lang-switch">
    {lang_switch_links}
  </div>
</header>
<main>
<h1>{book_title}</h1>

<!-- 搜索激活按钮 -->
<div class="search-activation">
  <button class="search-activate-btn" id="search-activate-btn">
    {activate_search}
  </button>
</div>

<!-- 搜索功能（默认隐藏） -->
<div class="search-container" id="search-container" style="display: none;">
  <div class="search-box">
    <input type="text" id="search-input" placeholder="{search_placeholder}" autocomplete="off">
    <div class="search-scope" role="group" aria-label="{scope_label}">
      <button type="button" class="search-scope-btn" data-scope="question" aria-pressed="false">{scope_question}</button>
      <button type="button" class="search-scope-btn" data-scope="answer" aria-pressed="false">{scope_answer}</button>
      <button type="button" class="search-scope-btn is-active" data-scope="both" aria-pressed="true">{scope_both}</button>
    </div>
    <div class="search-status" id="search-status">{search_initializing}</div>
  </div>
  
  <!-- 搜索结果 -->
  <div class="search-results" id="search-results" style="display: none;">
    <div class="search-results-header">
      <span class="search-results-count" id="search-results-count"></span>
      <div class="search-results-actions">
        <button class="search-load-more" id="search-load-more" style="display: none;">{show_more}</button>
        <button class="search-load-all" id="search-load-all" style="display: none;">{show_all}</button>
        <button class="search-clear" id="search-clear">{clear_search}</button>
        <button class="search-collapse" id="search-collapse">{collapse_search}</button>
      </div>
    </div>
    <ul class="search-results-list" id="search-results-list"></ul>
    
    <!-- 底部控制按鈕 -->
    <div class="search-results-footer">
      <div class="search-results-actions">
        <button class="search-load-more" id="search-load-more-bottom" style="display: none;">{show_more}</button>
        <button class="search-load-all" id="search-load-all-bottom" style="display: none;">{show_all}</button>
        <button class="search-clear" id="search-clear-bottom">{clear_search}</button>
        <button class="search-collapse" id="search-collapse-bottom">{collapse_search}</button>
      </div>
    </div>
  </div>
</div>

<!-- TOC标题和层级控制的水平布局 -->
<div class="toc-header-container">
  <h2 id="toc-header">{table_of_contents}</h2>
  <div class="toc-level-controls">
    <div class="toc-level-label">{show_level}</div>
    <div class="toc-level-buttons-vertical">
      <button class="toc-level-btn" data-level="1" title="显示第1层">1</button>
      <button class="toc-level-btn active" data-level="2" title="显示前2层">2</button>
      <button class="toc-level-btn" data-level="3" title="显示前3层">3</button>
      <button class="toc-level-btn" data-level="4" title="显示前4层">4</button>
    </div>
  </div>
</div>

<div class="toc" id="main-toc">
{toc_items}
</div>

<!-- 懸浮操作按钮 -->
<div class="action-buttons">
  <div class="action-menu">
    <button class="action-btn menu-btn" data-action="toggle-menu" title="{function_menu}">☰</button>
    <div class="action-menu-items">
      <button class="action-btn" data-action="toc" title="{bookmarks}">🔖</button>
      <button class="action-btn" data-action="top" title="{back_to_top}">↑</button>
      <button class="action-btn" data-action="settings" title="{settings}">⚙️</button>
    </div>
  </div>
</div>

<!-- 懸浮目錄 -->
<div class="floating-toc" id="floating-toc">
  <div class="floating-toc-header">
    <div class="floating-toc-tabs">
      <button class="floating-toc-tab active" data-tab="toc">📖 {table_of_contents}</button>
      <button class="floating-toc-tab" data-tab="bookmarks">🔖 {bookmarks}</button>
    </div>
    <button class="ctrl-btn" data-action="close-toc">✕</button>
  </div>
  
  <div class="floating-toc-content">
    <h3 id="toc-title">📖 {chapter_directory}</h3>
    <ul id="toc-list">
      <!-- 動態生成的首頁TOC內容 -->
    </ul>
    <ul id="bookmarks-list" style="display: none;">
      <!-- 動態生成的書籤內容 -->
    </ul>
  </div>
</div>

<p class="source-filename" id="source-filename">Source: {source_filename}</p>
</main>

<!-- 滚动时显示的浮动层级控制按钮 -->
<div class="floating-level-controls" id="floating-level-controls" style="display: none;">
  <button class="floating-level-toggle" id="floating-level-toggle" title="{collapse_expand_level_control}">⇄</button>
  <div class="floating-level-content">
    <div class="floating-level-label">{level}</div>
    <div class="floating-level-buttons">
      <button class="floating-level-btn" data-level="1" title="显示第1层">1</button>
      <button class="floating-level-btn active" data-level="2" title="显示前2层">2</button>
      <button class="floating-level-btn" data-level="3" title="显示前3层">3</button>
      <button class="floating-level-btn" data-level="4" title="显示前4层">4</button>
    </div>
  </div>
</div>

</body>
</html>'''
