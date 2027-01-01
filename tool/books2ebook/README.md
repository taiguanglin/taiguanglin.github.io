# books2ebook — `books/` 十本 PDF → `ebook/` 靜態電子書

與 `wenda2_ebook` 同款式：CSS/JS 不再各存一份，改以站點絕對路徑
`/wenda2_ebook/assets/...` 引用 `wenda2_ebook` 的建置產物（兩者同源
`tool/word2ebook/assets` 的 SoT），ebook 只保留自己專屬的 `books.css`、
`w2e-config.js` 與書內插圖。、
同一套簡/繁、全量搜尋、懸浮目錄、閱讀設定與深色模式。繁體版與
`word2ebook` 共用 `I18nProcessor`：以 OpenCC `s2twp` 產生台灣正體及台灣
慣用詞（例如「才、群、為、裡、軟體、滑鼠、資訊」），再套用一簡多繁的
語境修正，避免 `s2t` 產生「纔、羣、爲、裏」等少用異體字。

## 來源

| 編號 | `books/` PDF | 標題 | 解析器 |
|---|---|---|---|
| 01 | `01《坐禅》.pdf` (244pp) | 01《坐禅》 | `zuochan` |
| 02 | `02《坐禅之问答录》.pdf` (381pp) | 02《坐禅之问答录》 | `wendalu` |
| 03 | `03《坐禅2·次世代版终极佛法》.pdf` (352pp) | 03《坐禅2·次世代版终极佛法》 | `zuochan2` |
| 04 | `感恩与讲经（2024年4月14日）.pdf` | 感恩与讲经 | `ganen` |
| 05 | `04《次世代版终极佛法·TaiGuangLin禅师讲金刚经 心经》.pdf` (192pp) | 04《金刚经·心经讲记》 | `jingang` |
| 06 | `05 TaiGuangLin禅师讲《圆觉经》最终版.pdf` (211pp) | 05《圆觉经》讲记 | `yuanjue` |
| 07 | `06 Tai师父讲《四十二章经》.pdf` | 06 讲《四十二章经》 | `sishierzhang` |
| 08 | `07 Tai师父讲《楞伽经》.pdf` | 07 讲《楞伽经》 | `lengqie` |
| 09 | `08 Tai师父讲《六祖坛经》.pdf` | 08 讲《六祖坛经》 | `liuzutanjing` |
| 10 | `09 Tai师父讲《楞严经》(未完).pdf` | 09 讲《楞严经》(未完) | `lengyanjing` |

文字全數取自 PDF；TOC 僅擷取書內真實章節（不抄書前小目錄的殘頁標題）。

### 講經系列（04、07–10）

這五本以「講次（期）」為章節：每講是 `h2`（含該講音檔的播放鈕），如「楞伽经（1）」…
「楞伽经（42）」。共同解析器是 `parsers.py` 的 `_parse_jiangjing`（`sishierzhang` 額外指
派 `with_chapters=True` 以切出「第X章」等 `h3`）：

- 講次標題字型比正文大（≥15.5），匹配 `<經名>（N）`，支援字距拉開（「楞 伽 经（42）」）
  或拆成兩行（壇經「坛」＋「经（1）」）；編號可為中文數字（楞嚴 12–21）。
- 原經文用楷體（`KaiTi` / `HYKaiTiKW` / `PingFangSC-Semibold` / `STKaiti`）排，對應 `quote`
  區塊（`.sutra-text`），與《圆觉经》一致；楷體大字的「品」名（如「断食肉品第八」）為 `h3`
  導覽。楷/黑混排的一行（楞嚴 docx 轉 PDF 後經文結尾+解說開頭黏在同一視覺行）由
  `_split_mixed_line` 依字型 class 切開；康熙部首異體（⼆→二、⾳→音…）在 `_clean` 做 NFKC 正規化。
- 頁碼（字型 < 11.5 的純數字）與「时间：…／完整音频请关注…」metadata 行跳過；正文段落依
  首行縮排切分。

音檔綁定在 `audio_map.py` 的 `AUDIO_MAP`（`series → {N: 含日期的檔名}`）與 `AUDIO_BASE`。
音檔檔名含錄音日期（如「2025年7月7日Tai师父讲经·六祖坛经(1).opus」），全部平放在
`audio/jiangjing/` 下（不分系列子資料夾）。播放鈕 `data-audio` 指向 `../audio/jiangjing/<檔名>.opus`，
`data-end` 由 ffprobe 實測時長代入。

**講次編號 ≠ 檔名編號（容易搞混的偏移）**：`AUDIO_MAP` 的鍵是「該系列的**第 N 講**」
（播放器標題、跟播 checkbox 都用這個 N），而網頁檔名 `07.html`、`08.html`…是**書序**
（`config.BOOKS` 的 `number`）。兩者沒有換算關係——`04 讲《金刚经 心经》`（檔名
`05.html`）若無音檔映射就整本沒有播放鈕；四十二章經檔名 `07.html`，講次 N 從 1
重新數起。查播放鈕為何缺/多時，先對 `parsers` 切出的「（N）」編號，再對
`AUDIO_MAP[series][N]`，**不要**拿書序去對音檔。

講經 PDF 組裝與音源轉檔的一次性工具（`build_jiangjing_pdfs.py`、`jiangjing2audio.py`、
`normalize_jiangjing_audio.py`）已於 2026-10-26 移除——產物（`books/*.pdf`、
`audio/jiangjing/*.opus`）已落地驗證；日後新增講經音檔改用 `tool/series2audio.py`
（DNS64 去雜音＋響度對齊＋opus 轉檔一次完成），舊工具可自 git 歷史回溯。

### 講經段落跟播（audio_map3 段落時間注入）

`para_audio_map.py` 在建置時讀取 **repo 根目錄**的 `audio_map3/<series>.json`
（由 `tool/jiangjing_para_map/` 對齊產生；格式為
`{"lectures": {"1": {"paragraphs": [{"pid", "start", "end", ...}]}}}`，pid 即段落
元素 id，`start`/`end` 為音檔秒數）。`html_generator.render_chapter` 對 `para` /
`strong` / `quote` 三種 `.para-block` 區塊，凡 pid 命中對齊表就附加
`data-start="%.3f" data-end="%.3f"` 屬性；已校對講次中的 `zero: true` 或
`start == end` 段落不注入時間，改標 `data-para-zero="true"`，供前端點擊後跳到下一段。
**JSON 缺檔或 pid 未命中時靜默略過**（不加屬性、不報錯、不打斷 build）。

前端行為由 `tool/word2ebook/assets/js/modules/09b-para-track.js` 提供（經
`StaticAssetsManager` 串接進 `ebook/assets/js/script.js`；樣式在 `04c-qa-audio.css`）。頁面上出現
帶 `data-start` 的段落時：

- 每個講次 h2 的播放鈕旁出現「段落跟播」文字 checkbox（localStorage `paraTrackEnabled`，
  預設 ON）。ON 時播放中即時高亮當前段落（`.para-active` 暖光暈＋加粗，上一段不變），
  並平滑捲動使當前段停在視窗上方且保留上一段底部可見。
- 跟播 ON 時點擊任一定時段落 → 直接從該段起點播放，之後一路順播到底，不在段末自停。
  點擊 `data-para-zero` 的零長度段落時，依文件順序略過連續零長度段，自動從**同講下一個
  可播放段落**起點開始；講尾沒有下一段時不播放，也絕不跨講。零長度點擊的捲動只對齊
  實際播放段，不保留前一有聲段，避免畫面又捲回被點擊的零長度段；一般段落點擊定位不變。
  點擊後 800ms 平滑捲動窗口內也會擋掉舊 `currentTime` 的 `timeupdate`，避免它把目標拉回前段。
  拖選／反白選取文字、點擊段落內按鈕連結時不觸發；**只有真的可點播的段落**（09b 掛上
  `.para-clickable`）顯示手形游標。

**pid 是段落文字雜湊（`p-` + `md5(文字 + 段序)`）**——改動段落文字的正規化（空白掃描、
標點、繁簡）就會換 pid，已校對的 `start/end` 會靜默失去跟播（注入器查不到元素、不報錯）。
`2251ec4` 曾讓四十二章 10 個 confirmed 段失效。修正用 `sync_para_pids.py`，之後重建 `ebook/`：

```bash
tool/word_audio_map2/.venv/bin/python tool/books2ebook/sync_para_pids.py           # 先檢查
tool/word_audio_map2/.venv/bin/python tool/books2ebook/sync_para_pids.py --apply  # 再套用
```

`sync_para_pids.py` 先按**文件順序**對齊 JSON 與電子書的段落（文字比對只在區段內
做字元層比對，故同一段文字出現多次也不會歧義），再分三種情形處理：

1. **一對一**（文字相同）→ 只換 `pid`／`text`，`start`／`end`／`conf`／`method`／
   `confirmed`／`zero` 一律不動。
2. **多對一（合併）**→ 舊的數段併成新的一段：文字取電子書的文字，時間取各舊段的
   **聯集**（零寬段不參與聯集——它的 `start` 只是錨點），`conf` 取最小值；
   `confirmed` 只有在**所有**舊段都 confirmed 時才保留。
3. **其他形狀**（拆分／新增／刪除）→ 不自動處理，印出交人判；舊段被拆開而多出的
   新段落以零寬佔位（`start=end=0`、`zero=true`），等人工複核。

⚠️ **段落結構有變動的講次會被標回 `reviewed=false`**（結構變了＝人工校對過的時間
對位不再可靠；`reviewed` 是跟播的唯一開關，不能留著舊的「已校對」假象），
須重新人工複核後再勾回。

### PDF 抽取層的視覺行接回（2026-12）

docx→PDF 轉檔偶爾把**同一個視覺行**拆成兩個文字物件、中間留一截空白
（《楞嚴經》docx 的 Word 修訂標記＝斜體的新增字，例：經文「**郁**之象，则纡昏尘」
的「郁」被排在前面一格）。解析器以「x0 是否縮排」判斷新段落，續行因 x0 較大而被
誤判成新段落開頭 → 產生**只剩一個字的段落**（`audio_map3/lengyanjing.json` 第 14 期
第 78 段的「郁」即此例，全書共 9 處）。

處置在**抽取層**（`extract._merge_baseline_fragments`）：同一個 block 內、同一基線
（誤差 ≤1.5pt）、水平間隙 ≤1.8 倍字級的片段接回同一行；文字與順序完全不變。
跨欄／頁眉／表格的片段分屬不同 block、間隙也遠大於門檻，不會被誤併。
守門：`tests/test_pdf_baseline_merge.py`（單元測試＋「楞嚴經不得有單字段落」）。

### 原檔 PDF 的「點陣掉字」修補（2026-12）

⚠️ **上一版結論「原檔 PDF 的文字內容本身是正確的、只改抽取層即可」已被證偽。**
《楞嚴經》的 docx→PDF 轉檔把 Word「修訂標記（新增文字）」排成**點陣影像**
（35×33 px）放進修訂框 → PDF「看得到」字，**文字層卻沒有它**（抽取時整個字
消失）。全書 11 處：

| 頁 | 缺字 | 上下文 |
|----|------|--------|
| p194／p195／p204×4／p205×2／p206×2 | **孛** | 正典「郁**孛**之象」「郁**孛**还尘」（10 處） |
| p106 | **憫** | 「猶恃**憫**憐」（師父版排作「愍憐」，影像為「憫」） |

故電子書少字（「郁之象」「犹恃怜」）→ 該段 pid 跟著換、搜尋找不到「郁孛」、
每日精選候選池的文字也少一個字。

修法：`fix_lengyan_dropped_glyphs.py`（一次性修原檔，保留在 repo）——

```bash
tool/word_audio_map2/.venv/bin/python tool/books2ebook/fix_lengyan_dropped_glyphs.py --check   # 只報告
tool/word_audio_map2/.venv/bin/python tool/books2ebook/fix_lengyan_dropped_glyphs.py          # 實際修
```

- 把每個點陣影像換成**真正的文字**：同一字型、同一字級、同一位置（實測補字
  bbox 與原影像 bbox 差 < 1.5pt）。經文（KaiTi）用 macOS 華文楷體 STKaiti、
  講解（MicrosoftYaHei）用 **STHeiti Medium**（STHeiti 的 `#1`＝Heiti SC
  Medium）；⚠️ **不可用 Hiragino Sans GB**——它是 CFF 字型，fontTools 裁子集後
  PyMuPDF 內嵌會「有字碼無字形」（文字層抽得到字、畫面上卻是空白）。
  PDF 資源名沿用 `STKaiti`／`MicrosoftYaHei`，但內嵌字型的**實名**是
  `STKaitiSC-Regular`／`HeitiSC-Medium` → 這兩個名稱已加入
  `parsers._SUTRA_FONTS_STD`／`_BODY_FONTS_STD`（否則經文判定會失準）。
- 文字 op 必須**插在原字（郁／恃）所在的文字區塊之後**：影像 op 集中在
  content stream 尾端，若照原位插入，MuPDF 會把補字算成最後一個 block →
  抽出來的文字順序錯、也接不回同一行。
- 系統字型是 TTC（數 MB），內嵌前先用 fontTools（`tool/fonts/.pylibs`）裁成
  只剩用到的字形，否則 PDF 會從 7.6MB 暴增到 30MB 以上。
- 工具**冪等**：修完再跑會顯示「無須修正」。
- 守門：`tests/test_lengyanjing_dropped_glyphs.py`（文字層有「孛×11、犹恃㤭怜」，2026-12-31 勘誤後＋
  全書不再有圖片化的掉字）。

⚠️ 改完原檔 PDF 一定要跟著跑：`sync_para_pids.py --series lengyanjing --apply`
→ `gen_all.py` → `tool/daily_quotes/` 三支管線（`refresh_sample.py` →
`select_1095.py --repair-urls` → `audit_quotes.py`）。

### 全書「圖形字」掃描（`check_dropped_glyphs.py`）

上述掉字是**點陣影像**；同類缺陷也可能是**向量路徑**（字被轉成圖形）。
`check_dropped_glyphs.py` 會掃 `books/` 底下**所有** PDF，找出「字看得見、
文字層卻沒有」的疑似字：

```bash
tool/word_audio_map2/.venv/bin/python tool/books2ebook/check_dropped_glyphs.py
```

- 判準：頁面上有一張小圖（≤60pt）或一塊形狀複雜的填色路徑（≥20 控制點、
  4–30pt），落在文字行的高度帶內，且**左右最近的中文字**都是中文、間距
  ≤30pt → 疑似圖形字（exit 1，印出頁碼與上下文）。
- 刻意**不算**：整頁照片、頁邊固定位置的裝飾（《坐禪之問答錄》左右側長條、
  《次世代版終極佛法》右邊章戳）、Word 修訂標記的高亮矩形、圖表的虛線。
- ⚠️ 判定「左右」時要看**同一水平帶上的所有文字行**、且取**最近**的一個字：
  掉字的影像常落在「前一個字」（自成一行）與「後文」兩行之間，只看第一行
  會漏報（2026-12 實測漏報过一次，修過）。
- 現況（2026-12-18）：**10 本全掃 → 0 命中**；修前的楞嚴經（陽性對照）→
  精確抓到 11 處。
- 守門：`tests/test_dropped_glyphs_scan.py`（合成 PDF 的陽性對照 ＋ 全書 0 命中）。

⚠️ **測試不可用「檔案不存在就 return」**：守門測試曾因 `ROOT` 少算一層
（tests→books2ebook→tool，應再到 repo 根）而**整個靜默跳過**——看起來有
守門，其實沒有。找不到原檔＝失敗，必須讓它跳出來。

### 測試（段落跟播的建置契約）

`tests/` 直接讀**版控中的建置產物**（`audio_map3/*.json` ＋ `ebook/*.html`）做端到端斷言，
守門「已校對講次一定要讓讀者用得到段落跟播」：

```bash
cd tool/books2ebook && ../../tool/word_audio_map2/.venv/bin/python -m pytest tests/
```

| 檔案 | 守門的事 |
|------|---------|
| `test_follow_along_build.py` | ① reviewed 講次的每一段都有 `data-start`；② HTML 上的時間逐一等於 SoT（不得手改產物）；③ 零寬／`zero` 段不注入時間、但須標 `data-para-zero`；④ **每個** pid 都存在於書中（含未校對講次，及早發現漂移）；⑤ 以 09b 的文件順序模擬掃描，reviewed 的每一講都有可跟播段落、且沒有「注入了卻歸不到任何講次」的段落；⑥ 繁簡版時間與零長度標記覆蓋率一致；⑦ 三個已校對系列維持非空 reviewed；⑧ 部署用的 `wenda2_ebook/assets` 保有 TreeWalker／`.para-clickable`／零長度跳段契約；⑨ 注入器讀到的內容與 HTML 一致 |
| `test_para_audio_map.py` | `para_audio_map.load_series()` 的閘門：只注入 reviewed ∧ `end>start` ∧ 非 `zero`；零長度標記同樣只來自 reviewed 講次；壞檔降級為空 |
| `test_sutra_markup.py` | 經文區塊的標記與置頂包層：①《金剛經 心經》《圓覺經》的經文（原文＋粗體／帶編號的重引條目）必須輸出為 `.sutra-text`，不得留成粗體段落；② **成書轉檔兩書不置頂**：HTML 無 `.sutra-pin-*` 包層、`<body>` 帶 `no-sutra-pin`（09c 的 runtime 後備包法也跳過）；③ 講經系列：每段經文都在 `.sutra-pin-host` 內、**連續經文共用同一個 host**（否則置頂的活動範圍只剩經文高度＝沒有置頂效果）、host 只含經文；④ 經文 id 唯一且在搜尋索引中；⑤ 老師的白話講解（「即离，不作方便…佛已然答复，菩萨修行」）不得被誤標成經文；⑥ 講經系列的經文區塊不受影響；⑦ **章首全文經文（`.sutra-full`）不置頂**：不在任何 host/group 內，而其後的第一句重引經文仍在 host 內 |
| `test_sutra_pin_wrappers.py` | 建置期置頂包層規則（合成區塊、不需產物）：章首全文經文不包 host/group 並帶 `.sutra-full`、其後第一句自成一 host；連續經文共用一個 host；非章首全文的經文照常置頂；`sutra_pin=False` 的書不開包層 |

缺 `ebook/` 建置產物時會自動 skip（不是失敗）。**改了 `audio_map3/*.json`、`ebook/*.html`
產生器，或 `wenda2_ebook/assets` 的跟播邏輯，都要跑一次。**

### 講經經文置頂（原經文原尺寸停留）

前端行為由 `tool/word2ebook/assets/js/modules/09c-sutra-pin.js` 提供（同一 bundle；
樣式主體在 `04c-qa-audio.css`，停留中的經文就是原版 `.sutra-text` 本身）。頁面出現
`.sutra-text` 時：向下捲動（不管有沒有跟播）會讓「即將捲出視窗頂」
的那段原經文以原生 `position: sticky` 停在視窗最上方（原尺寸、原樣式、無白邊；
Confluence 表格固定表頭概念），講解段落從其下方滑過。停留範圍由
`.sutra-pin-group` 限制在「該經文 → 下一邊界（下一段經文、h1–h6 章節名/品名、
圖片）」之間，因此天生不會蓋住經文、章節名或圖片——會遮住之前就先讓位歸位；
進入新章節自然失效。

**哪些書提供置頂。** 置頂是為「段落中有獨立經文區塊＋隨段跟播」的講經書
（06 四十二章／07 楞伽／08 六祖壇經／09 楞嚴；卷首與坐禅2 的既有經文區塊亦同）
設計的閱讀輔助。《金剛經 心經》與《圓覺經》是由**已經成書的 PDF** 轉換而來，
排版上經文與講解交錯、重引條目散在「解析」裡，不適合置頂——這兩本書
**不提供經文置頂**（`config.BookConfig(sutra_pin=False)`）：建置期不輸出
`.sutra-pin-*` 包層、頁面 `<body>` 帶 `no-sutra-pin`（09c 見到即整頁跳過，
連 runtime 後備包法也不做）、沒有「經文置頂」toggle。經文區塊（`.sutra-text`）
仍照常輸出——經文樣式、搜尋錨點與每日精選的經文防線（`scripture_filter.py`
防線 A）都靠它，id/pid 不變（`test_sutra_markup.py` 有守門）。

**章首「全文經文」不置頂。** 《四十二章經》每章開頭先用楷體排一次該章**完整
經文**（文字以章標題開頭，例：「第十五章请问力明」＋全章經文），之後的講解
才逐句重引。章首全文經文是引文、不是正在講解的經文段——若依「連續經文共用
一個 host」規則與緊接的第一句重引經文併進同一 host（第 2/3/5/15/16/31 章），
置頂時「全文＋第一句」會一起停在視窗頂；即使自成一 host，章首講解捲動時整段
全文也會停留。故 `html_generator._is_chapter_full_text()`（文字以最近一個標題
開頭）判定的章首全文經文**不包 host/group**、另加 `.sutra-full` 標記，
`09c-sutra-pin.js` 的經文清單以 `:not(.sutra-full)` 排除（runtime 後備包法同樣
不包它）——只有講解中逐句重引的經文段置頂。id/pid 不變。守門：
`tests/test_sutra_pin_wrappers.py`（合成渲染）＋ `tests/test_sutra_markup.py`
（建置產物）。

**哪些段落算「經文」（決定誰以經文區塊呈現）。** 經文必須先被標成經文區塊
（`quote` → `.sutra-text`）——講經系列的置頂、以及所有書的經文樣式／搜尋
錨點／每日精選經文防線，都以它為對象：
| 書 | 經文的排法 | 辨識方式（`parsers.py`） |
|----|-----------|--------------------------|
| 06/07/08/09 講經系列（＋卷首） | 楷體**原經文**獨立成段 | 字型（KaiTi 等）→ `quote` |
| 04 講《金剛經 心經》、05 講《圓覺經》 | ① 楷體／宋體大字**原經文**；②「解析」裡**重引的經文條目**（**粗體**、**前面帶數字編號**，例：「3．闻是章句乃至一念生净信者…」「1. 一切障碍即究竟觉。」） | ①字型；②整段粗體且命中全書經文語料（《圓覺經》另有「編號（一般字型）＋經文（粗體）」的混排行，靠「粗體在**行尾**＋命中經文語料」辨識）→ 一律輸出 `quote` |

② 類「重引條目」過去是粗體段落（`<strong>`），不是經文區塊。
現在統一輸出經文區塊，與講四十二章經／楞伽經／六祖壇經／楞嚴經一致。
誤判防線：經文語料的 n-gram 重疊比門檻 0.7（`parsers._SUTRA_MIN_RATIO`）——
門檻 0.6 會把「引用一段經文 ＋ 老師自己的話」也算成經文（例：圓覺經
「即离，不作方便。离幻即觉，亦无渐次。”佛已然答复，菩萨修行」，後半是老師的話）。

**《圓覺經》的原檔修訂（2026-10）：經文條目的編號改成粗體。**
《圓覺經》講記的「解析」把經文條目排成「編號（**一般字型**）＋經文（**粗體**）」，
全書 188 處。這種混排行讓抽取器分不出「經文條目」是**獨立的段落**——它與後面
的講解同縮排，於是兩者黏成同一段（「1. 一切障碍即究竟觉。在此處，……」），
該條經文便沒有被輸出成經文區塊（當時「經文置頂」對它完全失效——2026-12
起這兩本成書轉檔的書已不提供置頂，此修訂的持續效益是條目**各自成段**：
經文樣式、搜尋錨點與每日精選的經文防線都正確覆蓋每一條）。
已用一次性工具（`fix_yuanjue_sutra_numbers.py`——工具已移除、git 歷史可回溯）
**修訂原檔 PDF**（把條目編號改成與經文同粗體；文字內容完全不變，抽出後逐字相同），
188 條經文條目於是各自成段、各自成經文區塊（`tests/test_sutra_markup.py` 有守門）。名相注釋
（「1. 无始：这是针对时间……」——粗體詞頭在行中）不在修訂範圍 ✓。

⚠️ 該修訂會讓《圓覺經》的**區塊數改變**（1781 → 1796）→ 全書後續段落的
pid 換掉 → 已校對的 `daily_quotes.json` 連結須重跑管線（見 `tool/daily_quotes/`）✓。
《圓覺經》沒有音檔對應（無段落跟播），故 `audio_map3/*.json` 不受影響 ✓。

⚠️ **改經文判定不得改動區塊數／區塊文字**（pid 是 `md5(段落文字 + 段序)`，
區塊數一變，全書後續段落的 pid 全變 → `audio_map3/*.json` 的已校對跟播段落
靜默失效、`search_index` 與 `daily_quotes.json` 的連結全斷）。因此上述改動
只改**區塊種類**（`strong` → `quote`），不改區塊切分；`tests/test_sutra_markup.py`
會守住這條線。

**2026-10 長文載入效能：包層改於建置期輸出。** `html_generator.render_chapter`
對每個 `quote` 區塊直接輸出 `<div class="sutra-pin-group"><div class="sutra-pin-host">…</div>…</div>`
（其後的 para/strong/label/qa/hr 落在同一群內；遇到下一個邊界——下一段經文、
h2–h6 標題、實際輸出的 figure——先閉群，邊界留在群外；無 src 而未輸出的 img
不是邊界，與 09c 只認 DOM 中實際元素一致）。09c 偵測到既有包層即沿用、跳過
runtime DOM 手術——楞伽經 1482 群不再於啟動時插入/搬移近全頁節點；runtime
包法保留作為未包層頁面的後備。過長經文判定（> 55% 視窗高不停留）與錨點讓位高度
（`--w2e-pin-reserve`）的量測亦改為**接近視窗才量**：IntersectionObserver
（rootMargin 100px）進入前緣量一次，此時經文已被 `content-visibility` 真實
render，量到實際高度而非 240px 佔位值；resize／字級變化只重算已量過的群，
啟動不再全頁掃描（讀寫分批，避免 layout thrashing）。

**連續的經文段落共用同一個 host。** 原書常把**一段經文縮排切成數段**
（《圓覺經》每章原文 2–12 段、《金剛經》1–8 段、《六祖壇經》甚至 16 段）。
若每段各開一個 host，sticky 的活動範圍就只剩經文自身的高度 → **等於沒有置頂
效果**。故建置期把連續的經文段落收進**同一個** `.sutra-pin-host`（各段經文
仍各自帶自己的 id/pid，搜尋索引與段落錨點不受影響），整段經文一起停在視窗
最上方。09c 的量測（過長判定與 `--w2e-pin-reserve`）也改為量 **host 整體高度**
（只量第一段會嚴重低估，讓位高度不足 → 目標段落會被停留經文蓋住），
並對 host 清單去重（同一個 host 不可被重複量測）。

過長經文不停留；且經文高度隨閱讀設定（字級／行距／版面寬）、視窗縮放或字型載入改變時會重新
量測（`ResizeObserver`／inline style 監看／`document.fonts.ready`），放大字級後接近滿版
的經文不會仍卡在置頂。段落跟播高亮（`.para-active`）在 `04c-qa-audio.css` 是半透明
暖色；經文若同時置頂，下方講解會透過半透明底色看見，故 `books.css` 針對
`.sutra-text.para-block.para-active` 改用等效的**不透明**暖色（深色模式亦然），
維持原視覺但不透光。講次 h2 旁有「經文置頂」
toggle（localStorage `sutraPinEnabled`，預設 ON）；錨點跳轉時短暫停停留避免蓋住
目標；段落跟播的自動捲動經 `W2E.sutraPin.reserveFor` 以「當前段頂 − 停留經文高 − 24px」為捲動上限，高亮段落永遠落在停留經文下方不被蓋住。

改前端行為 → 改 `tool/word2ebook/assets/` 模組後，**先重建 `wenda2_ebook/`**
（`tool/word2ebook/gen_all.py`）再重跑本工具的 `gen_all.py`：因為
`style.css`／`script.js`／`i18n-text.js`／`minisearch.min.js`／
`search-cache.js`／`jieba_rs_wasm.*` 這 7 個檔案與 `wenda2_ebook` 共用
（`config.SHARED_ASSET_FILES`），ebook 頁面直接引用
`/wenda2_ebook/assets/...`。`copy_assets()` 會比對 SoT 內容與共用產物，
若 `wenda2_ebook` 落後會印出警告（不中斷建置）。

## 一鍵重建

**用 `tool/word_audio_map2/.venv`（依賴已鎖版）**。2026-10 起
`gen_all.py`／`gen_all_and_push.py` 內建守門：以其他直譯器啟動會**自動切換**
到該 venv（`utils/env_guard.py`），且 `main.build()` 會驗 PyMuPDF 版本與
`requirements.txt` 的 pin 一致、不符即拒絕建置。換版重建會讓抽字空白、
段落 pid 與 `search_index` 一起漂移——2026-10-16 的 17a21bc 曾以
`/usr/bin/python3`（PyMuPDF 1.26.5）重建，36 段文字漂移、10 段已校對跟播
靜默遺失；完整調查見 repo 根目錄 `search_index_rebuild_research.md`：

```bash
tool/word_audio_map2/.venv/bin/python tool/books2ebook/gen_all.py

# 等價寫法：
tool/word_audio_map2/.venv/bin/python tool/books2ebook/main.py --books-dir books --out ebook
```

`gen_all_and_push.py` 會 `git add :/` 提交整個 repo，因此推送前會檢查
`wenda2_ebook/` 是否為**固定 12 章**的發布版：若 13–21 仍是完整月度章
（只跑了 stage 1 的 21 章底稿），會直接拒絕 commit/push 並提示先跑
`tool/word2ebook/gen_all.py`。常見的一鍵指令
`git pull && ./tool/word2ebook/gen_all.py && ./tool/books2ebook/gen_all_and_push.py`
因此不會把未分類的 21 章版推上線。

### ⚠️ 為什麼指定這一個 python

**本工具的產出文字會隨 PyMuPDF 版本改變**。PDF 文字抽取在斷行處怎麼補空格
會隨版本不同而變，而 `parsers._join()` 正是靠「上一段結尾 + 下一段開頭」決定
要不要插空格——所以同一支 parser 換個 pymupdf 就可能產出不同的文字。

實測（2026-09）：在 PyMuPDF 1.28.2 下重建，8 個章節 HTML 有 72 段文字與版控
不同（`18 岁` → `18岁` 之類的數字空格差異），`search_index*.json` 的 MD5 跟著
變。也就是說**版控中的 `ebook/` 文字無法由任意環境重現**，且這種雜訊混進
功能提交會讓 diff 無法 review。

因此：

- 依賴版本鎖在 **`tool/word_audio_map2/requirements.txt`**（全部 `==`），
  理由與升版流程寫在該檔頭與 `tool/word_audio_map2/README.md`。
- 升版**必須與重建產物同一個提交**，且事先 review 文字 diff，
  確認是預期的內容差異而非抽取層雜訊。
- 純抽取雜訊（只有空格／全形半形之差）不要混進功能提交。

## 輸出

| 路徑 | 內容 |
|---|---|
| `ebook/index.html` / `index_trad.html` | 首頁目錄（搜尋入口→10 本書→各章小節） |
| `ebook/01.html` … `10.html`（各附 `_trad`）| 單書正文 |
| `ebook/assets/css/books.css` | 經文/標籤/插圖等附加樣式（本工具自有；含 `body.dark-mode.dark-neutral`「墨夜」區段——本檔的 dark-mode 規則在墨夜下仍生效，須逐一以 `+dark-neutral` 覆寫成 `--color-neutral-*` 暖金面板，改動上方 dark-mode 規則時兩區同步） |
| `ebook/assets/js/w2e-config.js` | ebook 專用搜尋範圍：`['question','answer','content','heading']`（01d-search-perform 讀取），取代舊的字串 patch |
| `ebook/assets/img/bN/` | 書內插圖（以 xref 去重）|
| `/wenda2_ebook/assets/css/style.css` | **共用**（不複製）：由 `StaticAssetsManager` 串接的 SoT 樣式，HTML 以站點絕對路徑引用 |
| `/wenda2_ebook/assets/js/script.js` | **共用**（不複製）：SoT 串接的 JS bundle |
| `/wenda2_ebook/assets/js/{i18n-text,minisearch.min,search-cache,jieba_rs_wasm,jieba_rs_wasm_bg}.{js,wasm}` | **共用**（不複製）：本地自架夥伴檔案 |
| `ebook/search_index*.json` + `.hash` | 全量搜尋索引（與 wenda2_ebook 同格式） |
| 每頁內聯防閃腳本 ×2 | 深色主題首繪前套用：`_DARK_MODE_PREPAINT`（`<head>`，掛 `<html>` 並把決定存 `window.__W2E_THEME_*`）＋ `_DARK_MODE_BODY_PREPAINT`（`<body>` 第一個子元素，把 `dark-mode`／`dark-neutral` 掛上 `<body>`——內容配色主體，晚於首繪才補就會閃日間配色）。與 word2ebook 模板同源，`tests/test_dark_prepaint.py` 守兩份同步 |

頁首導覽依頁面層級區分：總目錄頁顯示「首頁」（固定連到
`../index.html`）、「問答錄2」（舊版 12 章 `wenda2_ebook/`）與
「新版問答錄2」（`qa2/`）；單書內頁只顯示「坐禪與講經總目錄」，
不連到另一本電子書，也不直接跳離電子書回網站。語言切換每頁只顯示
「切到另一語系」的單一按鈕：繁頁顯示「简体」、簡頁顯示「繁體」。

段落分段：依書本縮排（首行縮進 2 字元，對應 PDF 中 x₀ 偏移約 27–28 pt）還原；《坐禅之问答录》的問答以 `username：` 與 `Taiguanglin：` 搭配 x₀ 分辨，並保留編者補註（如「醫家正推法……——話頭禪」）。提問人標記有雙冒號誤植時（原書頁 289「圆圆柔柔摘月光：：四天王天…」），`_SPEAKER_RE` 吃掉第一個冒號後，內文開頭殘留的冒號一律去除，不進入 `qtext`。

### 《坐禅之问答录》師父貼文的切分

原書是論壇串的整理，師父常一次連發數則，每則各有發文時間。這些貼文在
`parse_wendalu` 中各自成為一個 `qa` 區塊（連續貼文的 `questioner`／`qtext`
為空，`html_generator` 會略過空的提問框），時間存進 `atime` 並以
`.answer-time` 顯示——否則 `_split_qa_time` 取出的時間會被丟掉。判斷貼文邊界
有兩個依據：

1. **署名行**。原書排版不一致，`_ANSWER_LEAD_RE` 一併吃下 `Taiguanglin：`、
   多空格的 `Taiguanglin ：`、誤植分號的 `Taiguanglin；`，以及回覆特定網友的
   `Taiguanglin@ 某某：`（後者只吃掉署名，`@某某：` 留在內文）。
2. **上一段以時間收尾**。少數長帖（如 2014-03-08 那篇談論疏的長文）接在前一
   則之後卻沒有再署名，此時以「前一段結尾即發文時間 + 本行為縮排新段」判定
   為新的一則。

### 《金刚经》解析中重引的原經文

第 04 本的「解析」會把原經文再引一次（如「3．须菩提，所言善法者，如来说即非善法，是名善法。」）。這些句子改以 `<strong>` 粗體輸出，與第 05 本《圆觉经》一致。判斷分兩關，都在 `parsers.py` 的 `parse_jingang`：

1. **字型分工**（`extract.py` 的 `Line.fonts` 保留整行各 span 的字型）。原書用 `FZHTJW` 黑體同時排「重引經文」與「名相注釋的詞頭」，兩者差別在於後者的詞頭之後會換回 `FZBYSK` 宋體：

   - `[FZHTJW]3．须菩提，所言善法者……` → 整段黑體 → 經文
   - `[FZHTJW]1．阿修罗： | [FZBYSK]我们可以理解为天界的畜生……` → 段內有宋體 → 注釋

   段落邊界沿用既有的縮排規則，所以像「2．卵生、胎生……／非有想非无想：〔宋體〕先看『四生』……」這種詞頭跨行的情況也會被歸成同一段而正確排除。

2. **與原經文語料比對**。第一關過後仍混有少量純黑體的白話講解（如「对于五眼有不同的解释。」、《心经》咒語的白話翻譯）。因此再把候選段落（去掉開頭編號）與全書 `FZSHJW` 經文語料做字元 4-gram 比對，重疊比例需 ≥ 0.6。用比例而非完全比對，是因為書中重引時偶有省字（原文「以音声求我」重引作「音声求我」）或異體字（著／着）。

此法不依賴編號，所以無編號的「如来不以具足相故，得阿耨多罗三藐三菩提。」與縮寫的「1．须菩提，汝若作是念……须菩提，莫作是念」同樣會轉粗體。目前共辨識出 134 段。另外，第 04 本少數頁面的「译文：」是用黑體而非 `FZLTHBJW` 排版，現在也一併歸為 `label`。

## 檔案一覽

| 檔案 | 責任 |
|------|------|
| `main.py` | CLI／`build()` 編排：解析 PDF、轉繁、產生 HTML／索引／資產 |
| `config.py` | 全域設定：路徑、`BOOKS` 書籍註冊表、共用資產清單、SEO 文案 |
| `extract.py` | PDF 抽取（PyMuPDF）：文字片段、圖片、視覺行接回、掉字修補 |
| `parsers.py` | 各書專屬解析器（`zuochan`／`wendalu`／講經系列…）與段落切分 |
| `html_generator.py` | 章節／首頁 HTML 產生、sutra 標記、播放鈕／跟播屬性、JSON-LD 注入 |
| `search_index.py` | 輸出 `search_index*.json` 與 `.hash`（格式同 `wenda2_ebook`） |
| `audio_map.py` | 系列→講次→音檔檔名對照（`AUDIO_MAP`／`AUDIO_BASE`） |
| `para_audio_map.py` | 讀 `audio_map3/*.json`，輸出段落 `data-start/data-end` |
| `sync_para_pids.py` | pid 漂移修復（檢查／`--apply`），改文字正規化後必跑 |
| `check_dropped_glyphs.py` | 掃描 PDF 文字層的「點陣掉字」 |
| `fix_lengyan_dropped_glyphs.py` | 楞嚴經掉字修復流程（見上方章節） |
| `_shared_w2e.py` | 唯一載入 word2ebook 共用模組（env_guard／i18n／image_markup／static_assets）的入口 |
| `gen_all.py` | 一鍵重建 `books/ → ebook/`（含 sitemap 更新） |
| `gen_all_and_push.py` | 重建→commit→push（可選 `--indexnow`） |
| `dev_verify.py` | 唯讀一致性驗證（連結／索引／文字健全性／簡繁／目錄圖標） |
| `dev_peek.py` | 開發除錯：印出指定書的標題階層／區塊 JSON |

## 開發工具

```
cd tool/books2ebook
../../tool/word_audio_map2/.venv/bin/python dev_peek.py [N]   # 看第 N 本書的標題階層
../../tool/word_audio_map2/.venv/bin/python dev_peek.py 2 -v # 連區塊 JSON 一併印出
python3 dev_verify.py [--out DIR] [--http]              # 唯讀驗證已產生的 ebook/
```

## 與站點的連動

Github Pages 的首頁（`index.html`）在「學習資料」區塊收錄指向 `ebook/` 的卡片（與其它外掛工具的入口連動，對應於下方的樣式）。

### SEO（搜尋引擎最佳化，2026-10-28）

`ebook/` 的 22 個頁面全部是伺服器端渲染的完整全文（每頁 gzip 約 0.1–0.5 MB），
**檔案大不是被索引的障礙**——Google 沒有公布 HTML 檔案大小上限（50 MB／50,000
URL 是 **sitemap** 的限制，不是 HTML 的）。真正會影響索引的是：

| 項目 | 現況 |
|------|------|
| `meta description` | 每頁帶段落數（例：「講《楞伽經》（4265 段）——…」），由 `config.SEO_CHAPTER_DESCRIPTION` 的 `{count}` 佔位符在建置期填入，不寫死 |
| JSON-LD（結構化資料） | 每頁恰好一個 `<script type="application/ld+json">`：`Book`（系列）＋`Chapter`＋`WebPage`＋`BreadcrumbList` |
| canonical / hreflang | 每頁 self-canonical ＋ `zh-Hant`／`zh-Hans`／`x-default` 三件套（既有） |
| sitemap | 由 `tool/site_chrome/sitemap.py` 統一產生，`lastmod` 取 git 最後異動日，不輸出 Google 忽略的 priority／changefreq |
| 站內搜尋索引 | `ebook/search_index*.json`（＋`.hash`，共約 9.4 MB）由 `robots.txt` `Disallow` 擋下——crawler 抓它只會浪費抓取資源 |

⚠️ **繁體頁的 JSON-LD 必須在整頁轉換之後注入**：`convert_html_to_trad()` 刻意不
處理 `<script>`／`<style>` 內文，所以 `main.py` 用 `_convert_payload_to_trad()`
自行轉繁後才 `inject_jsonld()`。若改成在轉換前注入，繁體頁的結構化資料會是簡體。

⚠️ 改章節描述模板時**不要把數字寫死**（舊版 `seo.index_description` 寫死
「9,241 則問答」，實際已 9,242 則，搜尋摘要因此與頁面矛盾）。

守門：`tool/books2ebook/tests/test_seo_jsonld.py`（JSON-LD 與描述）＋
`tool/site_chrome/check_site.py`（產物層：每頁一個 JSON-LD、描述長度、
self-canonical、hreflang 三件套、必須在 sitemap 內）。
