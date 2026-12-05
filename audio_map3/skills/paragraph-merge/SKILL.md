---
name: paragraph-merge
description: 合併《楞嚴經》超過 120 段講次的相鄰經文／講解，沿用六祖壇經的半句與整句合併規則，保留文字、時間與可接手進度。
---

# 段落合併（《楞嚴經》）

## 目的

《楞嚴經》每講若超過 **120 個段落**，只在語義自然時合併相鄰經文與講解，目標是 **≤130 段**；
≤120 段的講次完全不改。合併不是重新分段原文，也不是為了壓數而勉強接起不自然的句子。
使用者禁止 subagent 時，全程只由 root 執行。

## 歷史依據（不可只憑記憶重寫）

先查 git 歷史，沿用 `c92afb7`、`7eb9612`、`049b25e` 的六祖方法：

- `c92afb7`：`S1 E1 S2 E2 → (S1S2)(E1E2)`，以「，、：」收尾的半句經文接回一行；
  中間講解依原順序接回，長段不硬接。
- `7eb9612`：仍超過 130 時逐級放寬 `(40,0) → (60,0) → (80,0) → (120,0) → (120,200)`，
  取第一個達 ≤130 的級別；偈頌、引出偈頌、講次開頭整段經文分段、故事開頭與必須點名對象的清單不合併。
- `049b25e`：舊排版講次也適用，但「相鄰講解直接接起」最後一級不硬套原書分段。

《楞嚴經》本輪以實際 PDF 區塊驗證，採用第一個達標級別；不把講次編號誤當段數門檻。

## 實作與保護

1. 解析器 `tool/books2ebook/parsers.py` 以 `series` 區分系列；`parse_lengyanjing` 只在
   **該講實際段數 >120** 時呼叫合併，其他講次保留原區塊。
2. 合併只動相鄰區塊、標點與段落呈現；文字總量不得增減。經文與講解各自集中後，
   允許呈現順序由 `S1 E1 S2 E2` 變成 `(S1S2)(E1E2)`，不可宣稱原始閱讀順序完全逐字不變。
3. 偈頌、故事開頭、開頭整段經文分段、必須保留對象的清單與不自然長段不合併。
4. **PDF 是來源、ebook／SoT 是產物**：目前以解析器合併即可，未證明需要改 PDF 就不改原 PDF；
   若確需改 PDF，先保留原件並重建，再跑 pid、文字與時間驗證。
5. 時間沿用舊段落的音檔證據，先以 `pid + text` 對帳；不得用 `git checkout` 還原整個系列 JSON。
   每個合併段保留來源段索引，並記錄新舊段數、時間映射、未合併原因與總音檔長度。
6. 新增／修改測試：`tool/books2ebook/tests/test_lengyanjing_merge.py`；
   並跑 `test_liuzu_inline_layout.py`、`test_sutra_markup.py`、`test_sutra_pin_wrappers.py`。

## 可接手進度（必須落地）

- 合併前先保存現有 `audio_map3/lengyanjing.json` 的 SHA 與工作表，不清除尚未完成的對齊工作。
- 以 `tool/jiangjing_para_map/reports/lengyanjing_paragraph_merge_progress.json` 記：
  `series / source_sha256 / parser_sha256 / lecture / before_count / after_count /
  level / source_indices / merged_paragraphs / status / next_action / errors / updated_at`。
- 每講合併與時間映射完成後立即原子寫入並讀回；不能只留在聊天或 `/tmp`。
- 合併後對齊仍使用 `audio-boundary-review` 的每段 checkpoint：新的段序與 pid 都要重新驗證，
  不可沿用舊段索引假裝已完成。`confirmed` 與 `reviewed` 不得由 agent 代勾。
- 若中途重啟：先讀本 skill 與 merge progress，再讀 boundary progress 和目前 SoT；
  只從第一個沒有耐久裁決的合併段續跑，不重做已驗證段。

## 驗收

- 每講段數 ≤130（本輪 >120 的講次），其餘講次段落文字與段數不變。
- PDF 區塊與合併前 SoT 的對應文字已核對；來源段索引、pid、時間、總音檔長度完整。
- 非目標講次 canonical JSON 不變；無負長度、start 倒掛、未預期鏈破口；pid/text 與 ebook 一致。
- 重建 ebook 並跑 books2ebook／word2ebook 測試與 `check_site.py`。
- 合併後的音檔對齊須另行完成初裁、root 自我覆核、隔離 sandbox、正式套用，不能只做合併就宣稱完成。
