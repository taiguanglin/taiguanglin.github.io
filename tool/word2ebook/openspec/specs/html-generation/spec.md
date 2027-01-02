# HTML Generation Specification

## Purpose

The HTML generation domain converts `Chapter` objects into navigable HTML pages,
producing one simplified and one traditional Chinese variant of each chapter page
and two index pages (`index.html`, `index_trad.html`).

## Requirements

### Requirement: Chapter Page Generation
The system SHALL generate one HTML file per chapter (e.g. `01.html`, `02.html`)
for the simplified Chinese version and one `*_trad.html` file for traditional Chinese.

#### Scenario: Simplified chapter page
- GIVEN a list of `Chapter` objects and `generate_simplified=True`
- WHEN `HTMLGenerator.generate_chapter_pages` is called
- THEN files `01.html`, `02.html`, … SHALL exist in the output folder

#### Scenario: Traditional chapter page
- GIVEN `generate_traditional=True`
- WHEN `HTMLGenerator.generate_chapter_pages` is called
- THEN files `01_trad.html`, `02_trad.html`, … SHALL exist

### Requirement: Navigation Links
Each chapter page SHALL include:
- A link to the previous chapter (or none if it is the first chapter)
- A link to the next chapter (or none if it is the last chapter)
- A link back to the index page
- A language-switch link to the other variant (simplified ↔ traditional)

The page header (`<div class="header-nav">`) SHALL lay the navigation links in a
left-hand `<div class="nav-home">` and keep only the language-switch
(`<div class="lang-switch">`) on the right, on both chapter pages and index pages.
On chapter pages, the nav-home group SHALL contain only:
- `📖 問答錄2總目錄` → the current ebook's own index (`index.html` /
  `index_trad.html`, same directory), via the `{home_link}` template slot and
  labelled by i18n `navigation.ebook_toc`.

Chapter pages SHALL NOT link to the sibling ebook or the site landing page.
On index pages (the top-level TOC), the nav-home group SHALL instead contain:
- `🏠 首頁` → the single site landing page at `../index.html`, for both
  simplified and traditional variants.
- `<cross>` → the sibling ebook (`../ebook/index.html` /
  `../ebook/index_trad.html`), via `{cross_href}` — labelled `📚 坐禅与讲经` /
  `📚 坐禪與講經`.

The language-switch group SHALL contain exactly one link — the button to the
*other* variant: on a traditional page only `简体` (→ the simplified file), and
on a simplified page only `繁體` (→ the traditional file).

The `.index-header` index-page style SHALL keep the same `space-between`
alignment so navigation links sit left and the language switch right.

### Requirement: Index Page Generation
The system SHALL generate `index.html` (simplified) and `index_trad.html` (traditional)
containing the full table of contents with chapter links.

#### Scenario: Index TOC contains all chapters
- GIVEN N chapters
- WHEN `HTMLGenerator.generate_index_pages` is called
- THEN `index.html` SHALL contain links to all N chapter files

### Requirement: Published 問答錄 2 Index Lists Exactly 12 Chapters
For the published 問答錄 2 edition, the index pages and their JSON-LD SHALL list
exactly chapters `01`–`12`. They MUST NOT link to, or include `Chapter` nodes
for, chapters `13`–`21`; those pages are redirect stubs only. Stage 3
(`tool/qa_split_ebook/gen_classified.py`) SHALL enforce this shape before it
reports success.

#### Scenario: Classified edition index
- GIVEN the 12-chapter classified edition is generated
- WHEN `index.html` and `index_trad.html` are inspected
- THEN each SHALL link to its own language's chapters `01`–`12`
- AND neither SHALL contain `href="13.html"` or `href="13_trad.html"`
- AND the JSON-LD `Book.hasPart` SHALL contain twelve `Chapter` nodes

### Requirement: Source File Download Links
The homepage footer (`<p class="source-filename">`) SHALL list every source file
(the input Word document plus any `--pdf` extra sources) as a downloadable
hyperlink. Each link SHALL:
- Use an `href` pointing to the source file path **relative to the output folder**
  (computed with `os.path.relpath`, POSIX separators), so the link resolves to the
  original file deployed alongside the ebook.
- Carry a `download` attribute so clicking saves the file instead of navigating.
- Show the original file name as its visible text.

The source-link HTML SHALL NOT be passed through simplified/traditional
conversion, so that real file names and folder paths (e.g. the traditionally named
`問答錄2` folder) are preserved identically on both `index.html` and
`index_trad.html`. Link styling SHALL keep the surrounding text colour (inherit)
and add only an underline.

When a `--qa` source is supplied, the footer SHALL additionally include a third
link to the online proofreading tool at `Constants.QA_INDEX_LINK`
(`../qa/index.html`). Unlike the file links this is a plain link (no `download`
attribute); its visible label comes from i18n key `qa.source_label` and therefore
DOES vary by language variant, while its ASCII `href` stays constant.

#### Scenario: Homepage lists sources as download links
- GIVEN an input `book.docx` and an extra `answers.pdf`, output folder a sibling of the sources
- WHEN `HTMLGenerator.generate_index_pages` is called
- THEN the generated `index.html` SHALL contain `<a … href="../book.docx" download="book.docx">book.docx</a>` and a matching anchor for `answers.pdf`, joined by `、`

#### Scenario: Homepage adds the QA proofreading link
- GIVEN the generator was constructed with `include_qa_source=True`
- WHEN `HTMLGenerator.generate_index_pages` is called
- THEN the footer SHALL include a third `、`-joined link `<a class="source-link"
  href="../qa/index.html">…</a>` with no `download` attribute

### Requirement: Collapsible TOC Structure
The chapter and index TOCs SHALL be semantic nested `<ul>` lists reflecting the
actual heading hierarchy (so assistive tech perceives structure), with visual
indentation neutralized by CSS (`04a-toc-levels.css`) to keep the flat look.
Expand/collapse affordances SHALL be `<button type="button" class="toc-expand-icon">`
with `aria-label` and `aria-expanded` (synchronized by `setTocIconState`), never
bare `<span>`s. TOC items SHALL NOT carry `data-default-visible` (level buttons
drive visibility) and index TOC links SHALL NOT use `target="_blank"` (same-tab
navigation). The chapter TOC heading SHALL be an `<h2 id="chapter-toc-header">`.

#### Scenario: Nested TOC renders hierarchy
- GIVEN a chapter with h2, h3, h4 headings
- WHEN `build_collapsible_chapter_toc` runs
- THEN deeper headings SHALL be nested inside their parent `<li>` as `<ul>`
- AND expand icons SHALL be `<button>` elements with `aria-expanded="true"`
- AND no `data-default-visible` attribute SHALL appear

### Requirement: Server-Rendered TOC Initial State
TOC HTML SHALL be emitted in its correct *initial display state* so that pages
render correctly before (or without) `script.js`. This is progressive
enhancement: JS remains responsible only for applying the user's
`localStorage` preference on top.

Every TOC `<li>` SHALL carry:
- `toc-expandable` **iff** it has a child `<ul>` — REQUIRED, because
  `04a-toc-levels.css` styles leaves via `.toc-item:not(.toc-expandable)
  { display: flex }`. When the class is absent (its historical source was a
  JS-only `initializeTocExpandableItems()`), every `<li>` matches the
  `:not()` selector and the nested `<ul>` becomes a flex sibling, laying the
  TOC out horizontally in columns — the "weirdly arranged TOC" seen before JS
  loads. Leaf items SHALL NOT carry the class.
- `hidden` **iff** `data-level` exceeds that page's resolved display level
  (index 2, chapter 3), matching `06-toc-collapse.js`'s
  `setTocDisplayLevel()`.

Expand icons SHALL be pre-set to the state JS would compute: `▼` /
`aria-expanded="true"` when the item's level is *below* the display level,
`▶` + `.collapsed` / `aria-expanded="false"` when equal.

`resolve_display_level()` SHALL snap the default level to a level that
actually has items (and a matching level button), replicating JS
`selectValidLevel()` (nearest level wins; ties resolve to the smaller level).
The chapter page's `.toc-level-btn.active` SHALL be placed on that same
resolved level via `I18nTemplateManager.build_level_buttons()`, otherwise JS
moves the highlight on startup and the button visibly jumps.

`books2ebook` SHALL follow the same contract (its `_expand_icon_html()` and
TOC builders are the mirror implementation).

#### Scenario: TOC is correct with JavaScript disabled
- GIVEN a generated index or chapter page
- WHEN rendered with script execution disabled
- THEN the TOC SHALL lay out as a single indented column (not side-by-side)
- AND items deeper than the default level SHALL already be hidden
- AND expand icons SHALL already show the correct expanded/collapsed glyph

#### Scenario: No layout jump when JS starts
- GIVEN the same page rendered with and without JS
- WHEN comparing visible item count, per-level counts, indent offsets, icon
  states, and the active level button
- THEN they SHALL be identical, so no visible reflow occurs on startup

### Requirement: Page Landmarks
Every page SHALL wrap the site-navigation header in `<header>` (with the nav
links inside `<nav class="nav-home" aria-label>`), and the main content
(chapter title, TOC, content, prev/next footer on chapters; h1, search, TOC,
source links on the index) inside `<main>`. Floating toolbars/widgets stay
outside `<main>`.

### Requirement: Dark-Mode Pre-Paint Script
Both templates SHALL include a synchronous inline `<head>` script that reads
`localStorage['darkMode']` (falling back to
`matchMedia('(prefers-color-scheme: dark)')` on first visit), stores the
resolved decision in `window.__W2E_THEME_DARK` / `window.__W2E_THEME_NEUTRAL`,
and adds the `dark-mode` class to `<html>` before first paint, preventing the
flash of the wrong canvas background. `00-base.js` later re-applies the class
to `<body>` (per the `body.dark-mode` CSS contract; idempotent) and removes it
from `<html>`.
When `localStorage['w2e:darkPalette'] === 'neutral'`, the same pre-paint
script SHALL also add the `dark-neutral` class to `<html>`;
`17-theme-pwa.js` later re-applies it to `<body>` (per the
`body.dark-neutral` CSS contract).
(books2ebook's `_DARK_MODE_PREPAINT` mirrors this snippet and must stay in
sync.)

Both templates SHALL additionally include a second synchronous inline script
as the **first child of `<body>`** (`DARK_MODE_BODY_PREPAINT_SCRIPT`) that
applies the decision recorded by the head script to `<body>`
(`dark-mode` / `dark-neutral`). All content theming lives on
`body.dark-mode` (the `<html>` class only recolors the canvas), so without
this script the first paint of every page navigation renders the light
palette and only switches dark when the deferred `script.js` runs — a
flash of the day palette that is jarring at night.

#### Scenario: Chapter navigation does not flash the light theme
- GIVEN `localStorage['darkMode']` is `'true'`
- WHEN the browser paints a freshly opened chapter/index page
- THEN `<body>` SHALL already carry `dark-mode` (applied by the first-child
  inline script), so no visible theme change occurs after `script.js` runs
- AND the runtime theme buttons (`04-events.js`) keep toggling only the
  `<body>` classes as before

#### Scenario: Script failure degrades to the previous behavior
- GIVEN the head script could not record the decision (e.g. `localStorage`
  access throws)
- WHEN the body script runs
- THEN it SHALL add no class (the globals are unset), and `00-base.js`
  restores the theme at DOM ready exactly as before this requirement

### Requirement: PWA Head Tags
Both templates SHALL include `<meta name="theme-color" content="#e75480">` and
`<link rel="manifest" href="/manifest.webmanifest">` in `<head>` so ebook
pages are installable and usable offline via the root `/sw.js` service worker
(registered by `17-theme-pwa.js` only under `/wenda2_ebook/` and `/ebook/`).
books2ebook's `_HEAD_TMPL` carries the same two tags. The qa2 reader site also
links the root manifest and registers the same `/sw.js` under `/qa2/`; its
manifest `start_url` is the new `/qa2/index_trad.html` entry.

### Requirement: Play Button Accessibility
QA play buttons and lecture play buttons SHALL carry
`aria-label="播放 {start} - {end}"` (localized by whole-string conversion on
traditional builds) so screen readers announce the time range; the visible
speaker SVG stays `aria-hidden`.

### Requirement: QA Pair Article Wrapping
In generated chapter content, a `.question` element followed by one or more
`.answer` elements SHALL be wrapped in `<article class="qa-pair">`
(`wrap_qa_pairs` in `chapter_finalizer`); orphan questions, headings and `hr`
separators stay outside the article.

#### Scenario: Multi-answer pair
- GIVEN a question followed by two consecutive answers
- WHEN chapter content is finalized
- THEN both answers SHALL live inside the same `article.qa-pair`
For chapters with `is_qa = True`, the chapter page SHALL render a source banner
(`<div class="qa-source-banner">`) immediately below the chapter title, linking to
`Constants.QA_INDEX_LINK` so readers can see the transcript source and proofreading
progress. Non-QA chapters SHALL render no banner (the template `{qa_banner}` slot
defaults to an empty string). The banner HTML SHALL be assembled after body
OpenCC conversion (its text comes pre-localized from i18n key `qa.banner`), so it
is not double-converted.

#### Scenario: Banner only on QA chapters
- GIVEN a Word chapter and a QA chapter
- WHEN chapter pages are generated
- THEN the QA chapter page SHALL contain exactly one `qa-source-banner` and the
  Word chapter page SHALL contain none

### Requirement: QA Proofreading Badge Placeholders
The system SHALL substitute the `{{qa_proofread}}` and `{{qa_unproofread}}`
placeholders embedded by the QA parser with the localized text from i18n keys
`qa.proofread` / `qa.unproofread` **before** the body OpenCC simplified/traditional
conversion, so each badge ends up in the correct script without double-conversion.

#### Scenario: Placeholders replaced per variant
- GIVEN a QA chapter body containing `{{qa_proofread}}` and `{{qa_unproofread}}`
- WHEN the simplified and traditional pages are generated
- THEN no `{{qa_*}}` placeholder SHALL remain, and each badge text SHALL be in the
  page's script (simplified on `index.html` pages, traditional on `_trad` pages)

### Requirement: Asset References
Every generated HTML page SHALL reference:
- `assets/css/style.css` via a `<link>` tag
- `assets/js/script.js` via a `<script>` tag
- `assets/js/i18n-text.js` via a `<script>` tag; `assets/js/search-cache.js`
  (index pages only) via a `<script defer>` tag — it is consumed exclusively by
  `initSearch()` (user click or `#q=` restore), and `defer` keeps it off the
  render-blocking path while still executing (in document order) before
  `script.js`, so `window.searchCacheManager` is always ready; a synchronous
  include would block first paint for a 14 KB script that no pre-paint code
  needs (parity with the books2ebook pages, which carry no blocking
  search-cache include)
- `assets/js/reading-prepaint.js` via a **synchronous** `<script>` tag placed
  **after the last `<link rel="stylesheet">`** (never `defer`) — see
  "Reading Settings Pre-Paint" in `frontend-js/spec.md` for why both the missing
  `defer` and the ordering are load-bearing
- `/lang-switch.js` (site root) via a `<script defer>` tag — the sitewide 繁/簡
  switcher: on ebook pages it redirects `XX.html` ↔ `XX_trad.html` to match the
  stored/browser preference instead of converting in place
- Favicon via a `<link rel="icon">` tag if a favicon was found

### Requirement: SEO Head Meta
Every generated page (chapters and both index variants) SHALL carry SEO/share
meta assembled by `HTMLGenerator._build_seo_head` and injected through the
template slots `{seo_title}`, `{seo_head}`, `{html_lang}`:

- `<html lang>` SHALL be `zh-Hant` on traditional pages and `zh-Hans` on
  simplified pages (`{html_lang}` template slot).
- `<title>` (and `og:title`) SHALL be:
  - chapter pages: `{章名}・{書名}｜{站名}`, where 章名 is the chapter title
    cleaned by `_seo_clean_title` (leading chapter number `01`/`13`… and
    trailing `(N)` count residue removed)
  - index pages: `{書名}｜{站名}`
  - 書名 from `config.yaml:book_title`; 站名 from i18n key `seo.site_name`.
- `meta description`: i18n `seo.chapter_description` on chapters,
  `seo.index_description` on index pages. Both templates MAY contain the
  placeholders `{title}` (cleaned chapter title), `{qa_count}` (問答數) and
  `{chapter_count}` (章節數); the generator SHALL substitute them with values
  computed at build time (never hard-coded in `config.yaml`) via
  `_format_seo_text`, and SHALL leave unknown placeholders untouched instead
  of raising.
- `link rel=canonical` SHALL point at the page's absolute URL built from
  `Constants.SITE_BASE_URL` + `Constants.EBOOK_URL_PATH` + filename.
- The hreflang pair `zh-Hant`/`zh-Hans` SHALL cross-link the `_trad` and
  simplified variants of the same page, plus `x-default` following
  `Constants.SEO_HREFLANG_DEFAULT` (traditional page).
- og tags SHALL include `og:type` (`article` on chapters, `website` on index
  pages), `og:title`, `og:description`, `og:url`, `og:image`
  (`Constants.SITE_BASE_URL` + `Constants.OG_IMAGE_PATH`), `og:site_name`.
- Index pages SHALL load MiniSearch from the self-hosted
  `assets/js/minisearch.min.js` via `<script … defer>`; pages SHALL NOT emit
  any third-party `<script>`, `<link rel=preconnect>`, or inline CDN-fallback
  loader (runtime fallback lives in `01e-search-ui.js`).

### Requirement: Structured Data (JSON-LD)
Every generated page (chapters and both index variants) SHALL embed exactly one
`<script type="application/ld+json">` block describing the ebook as a schema.org
entity:

- Index pages SHALL emit a `@graph` with `Book` (including `hasPart` — one
  `Chapter` per chapter, in order, with `position`/`name`/`url`), `WebPage`
  and `BreadcrumbList` nodes.
- Chapter pages SHALL emit a `@graph` with `Book` (the series), `Chapter`
  (with `position` and `isPartOf`), `WebPage` and `BreadcrumbList` nodes.
- `BreadcrumbList` SHALL be `TaiGuangLin 禪師 → 電子書首頁 → 章節` on chapter
  pages and `TaiGuangLin 禪師 → 電子書首頁` on index pages.
- The JSON SHALL be valid JSON; `<` SHALL be escaped as `<` so a string
  containing `</script>` cannot terminate the block early.
- The author SHALL be a `schema.org/Person` named by i18n `seo.site_name`, and
  `inLanguage` SHALL be `zh-Hans` / `zh-Hant` matching the page variant.

#### Scenario: Chapter page carries structured data
- GIVEN a chapter at position 3 of 12
- WHEN chapter pages are generated
- THEN the page SHALL contain exactly one JSON-LD block whose `@graph` includes
  a `Chapter` node with `position` 3, a `Book` node, a `WebPage` node and a
  `BreadcrumbList` node with three `ListItem` entries

#### Scenario: Description counts follow the build
- GIVEN 12 chapters whose H1 question counts sum to 9,242
- WHEN index pages are generated
- THEN `meta description` SHALL read `…：9242 则问答按 12 个主题章收录…`
  (simplified) with no hard-coded count left in `config.yaml`


#### Scenario: Chapter SEO head
- GIVEN a chapter titled `13二〇二五年六月`
- WHEN chapter pages are generated
- THEN the traditional page `<title>` SHALL read
  `二〇二五年六月・坐禪之問答錄2｜TaiGuangLin 禪師`, its canonical SHALL be
  `https://taiguanglin.info/wenda2_ebook/13_trad.html`, and its hreflang set
  SHALL cross-link `13_trad.html` (zh-Hant, x-default) with `13.html` (zh-Hans)

#### Scenario: Defaults keep minimal renders working
- GIVEN `render_chapter` / `render_index` called without SEO kwargs
- THEN the templates SHALL still render using backward-compatible defaults
  (`html_lang` by variant, `seo_title` falling back to the chapter title /
  book title, empty `seo_head`)

### Requirement: Favicon Handling
The system SHALL search for a favicon file in the same directory as the input
`.docx` file (patterns: `favicon.ico`, `favicon.png`, `favicon.svg`) and copy it
to the output root. If not found the system SHOULD continue without a favicon and
print a warning.

## Technical Notes

- Implementation: `generators/html_generator.py::HTMLGenerator` (orchestrator);
  `include_qa_source` ctor flag toggles the homepage QA link; `_build_qa_banner`
  builds the per-chapter banner; `_process_i18n_placeholders` substitutes the
  `{{qa_*}}` badge placeholders before OpenCC.
- TOC logic: `generators/toc_generator.py::TOCGenerator` (TOC HTML + QA count metadata)
- Templates: `templates/i18n_templates.py::I18nTemplateManager` (sole template
  source; chapter template exposes a `{qa_banner}` slot defaulting to empty;
  chapter nav uses `{home_link}` only, while index nav uses
  `{site_home_href}` and `{cross_href}`; variant labels and targets are resolved
  in `_get_chapter_i18n_kwargs`/`_get_index_i18n_kwargs`;
  `html_templates.py` has been deleted)
- Chapter file naming: zero-padded index (`utils/file_utils.py::safe_filename`)
- Traditional conversion: `utils/i18n_utils.py::I18nProcessor.to_traditional`
- Simplified/traditional page pairs are generated by the same parameterised methods (`_generate_chapters`, `_generate_index`) — avoid duplicating logic for the two variants
