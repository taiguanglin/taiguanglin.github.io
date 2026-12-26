# word2ebook — 問答錄 2 電子書產生器

把《問答錄 2》Word 彙總（＋月度答疑 PDF）轉成靜態雙語電子書 `wenda2_ebook/`
（簡／繁、全量搜尋、音檔播放鈕、TOC／書籤／閱讀設定）。

> **維護規則、code map、OpenSpec、測試規範以 [`AGENTS.md`](AGENTS.md) 為準**——
> 本 README 只保留「怎麼跑」。`wenda2_ebook/` 是建置產物，勿手改；改這裡的原始碼後重建。

## 專案結構

```
word2ebook/
├── core/                   # 解析與注入：document_parser / pdf_parser / qa_parser /
│   …                       #   chapter_finalizer / content_processor /
│   …                       #   audio_map_injector / audio_map_guard / qa_play_markup / date_supplement
├── generators/             # html_generator / toc_generator / search_generator
├── templates/              # i18n_templates.py（唯一模板路徑）/ static_assets.py（CSS/JS 串接）
├── models/                 # document_models.py（Chapter / TOCItem / QAPair / …）
├── config/ + config.yaml   # settings.py 常數（CDN、檔名、搜尋權重…）＋ YAML 設定
├── utils/                  # i18n_utils（簡繁＋一對多修正層）/ env_guard（鎖版把關）/
│   …                       #   image_markup（WebP SoT）/ text_utils / text_segmentation /
│   …                       #   config_utils / favicon_utils / file_utils
├── assets/                 # JS/CSS module SoT（輸出端串接成單一 script.js / style.css）
├── openspec/specs/         # 各 domain 行為規格（改程式須同步）
├── tests/                  # pytest 測試（建置形狀、i18n、TOC 初始狀態、SEO JSON-LD…）
├── main.py                 # CLI：main.py <input.docx> <output_dir> [flags]
├── gen_all.py              # 問答錄 2 重建 stage 1（預設接續 stage 2/3，固定 12 章）
└── gen_all_and_push.py     # git pull → 三段重建 → commit → push
```

## 安裝

依賴**鎖版**（PyMuPDF 抽取行為隨版本變動，會改變產物文字）。一律用共用 venv，
不要用系統 python、不要另裝：

```bash
tool/word_audio_map2/.venv/bin/python tool/word2ebook/gen_all.py   # 從 repo 根目錄
```

（環境不對時 `utils/env_guard.py` 會自動切換／擋下；詳見 `AGENTS.md` 與
`tool/word_audio_map2/requirements.txt` 檔頭。）

## 基本使用

```bash
# 完整版（简体+繁体+搜索）
python main.py input.docx output_folder

# 常用開關
python main.py input.docx output_folder --fast              # 快速模式（只生成简体版）
python main.py input.docx output_folder --skip-index        # 跳过搜索索引
python main.py input.docx output_folder --skip-traditional  # 跳过繁体版
python main.py input.docx output_folder --skip-simplified   # 跳过简体版

# Word + 附加 PDF 答疑（依月份分章；可重複 --pdf）
python main.py input.docx output_folder --pdf a.pdf --pdf b.pdf

# 開發用部分模式（略過首頁與搜尋索引，快速預覽版型）
python main.py input.docx output_folder --pdf answers.pdf --only-pdf  # 只重生 PDF 章節
python main.py input.docx output_folder --only-word                   # 只重生 Word 章節
```

> `--pdf` 會把「每月答疑合併 PDF」解析成月份章節（章節標題如 `13二〇二五年六月`），
> 章節內以「日期 + 來源」（例如 `2025年6月9日 贴吧` / `2025年11月10日 官网`）作為第二層目錄，
> 並抽出嵌入圖片；版型、計數與全文搜尋皆與 Word 章節一致。可重複指定多份 PDF。
> 部分模式僅供開發快速預覽，最終發佈請執行一次完整建置。

## 問答錄 2 一鍵完整重建

更新 Word/PDF 來源後，在 repo 根目錄執行：

```bash
tool/word_audio_map2/.venv/bin/python tool/word2ebook/gen_all.py
```

預設**三段全跑**：stage 1 就地重建 21 章時間序底稿 → `tool/qa_split_ebook/extract.py`
→ `gen_classified.py` 轉成**固定 12 章**發布版（13–21 換跳轉頁），結束前驗證 12 章形狀。
只有要重新分類（LLM 作業）才加 `--draft-only` 停在 21 章底稿——**底稿不可發布**。

預設路徑（皆相對於 repo 根目錄）：

| 來源 | 路徑 |
|------|------|
| Word | `問答錄2/wenda2_250810_截止25年5月17日答疑_含图版.docx` |
| PDF | `問答錄2/2025年6月-9月答疑合并（未分类）.pdf` |
| PDF | `問答錄2/2025年11月-2026年3月答疑合并（未分类）.pdf` |
| 輸出 | `wenda2_ebook/` |

### 重建並推送到 GitHub

```bash
cd tool/word2ebook
python3 gen_all_and_push.py            # git pull → 三段重建 → commit → push
python3 gen_all_and_push.py -m "自訂訊息"
```

## 執行測試

```bash
cd tool/word2ebook
../../tool/word_audio_map2/.venv/bin/python -m pytest tests/
```

測試覆蓋建置形狀、i18n／一對多修正層、TOC 初始狀態（pre-paint）、SEO JSON-LD、
靜態資源串接等（見 `AGENTS.md`「After every code change」；改行為須同步
`openspec/specs/<domain>/spec.md`）。

## 擴充開發

- **新解析器／生成器**：放 `core/`／`generators/`，在 `main.py` 依 pipeline 順序接入；
  Word／PDF／QA 章節一律經 `core/chapter_finalizer.py` 收斂，確保標記與搜尋行為一致。
- **模板**：只有 `templates/i18n_templates.py` 一條路（`html_templates.py` 已刪除，勿重建）。
- **JS/CSS**：改 `assets/{js,css}/modules/` 的編號模組，輸出端自動串接；規則見 `AGENTS.md`。
