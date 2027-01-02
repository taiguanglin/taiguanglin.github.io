# qa2/export：匯出 Word、EPUB、PDF

由 `qa2_data/` 產生書稿與下載檔，只輸出到 `tool/qa2/build/export/`（不進版控）。匯出是單向的，修改請回到資料上做。
最近一次重匯：2027-01-02（全部格式；Word 收錄全部 9,278 段，EPUB／PDF 只收已校對 821 段；`roundtrip.py` 一致）。
規格見 `docs/wenda2-redesign/DESIGN.md` §12。

| 路徑 | 用途 |
|---|---|
| `export.py` | 指令入口：選格式、篇、簡繁、日期與分冊設定 |
| `content.py` | 把資料整理成一冊一冊的書；三種格式都只用它的結果 |
| `word.py` | Word 書稿、未校對清單、序言，版面依消業篇範本 |
| `epub.py` | EPUB 3，自行打包；內文片段與 `pdf.py` 共用 |
| `epub_check.py` | EPUB 結構檢查，每次匯出 EPUB 都會自動執行 |
| `pdf.py` | 列印版 HTML，再由本機 Chrome 轉成 PDF |
| `roundtrip.py` | 往返驗收：消業篇簡體 Word 與範本 docx 逐段比對 |
| `volumes.json` | 分冊設定，`{}` 表示每篇一冊 |

## 指令

```bash
PY=tool/word_audio_map2/.venv/bin/python
$PY tool/qa2/export/export.py                              # 全部格式、全部篇、簡繁
$PY tool/qa2/export/export.py word --part 消业 --lang s     # 也可以寫「消業」或節點 id
$PY tool/qa2/export/export.py epub pdf --date 2027-01-01   # 指定寫入檔案的產生日期
$PY tool/qa2/export/epub_check.py tool/qa2/build/export/epub/*.epub
$PY tool/qa2/export/roundtrip.py                           # 需要 tool/qa2/input/ 的範本
$PY -m pytest tool/qa2/tests/test_export.py
```

其他選項：`--data`、`--out`、`--volumes`、`--chrome`。

## 產物

| 路徑 | 收錄範圍 |
|---|---|
| `word/<篇>_<简体或繁體>.docx` | 全部收入書稿、且有新目錄位置的段落 |
| `word/<篇>_未校对清单_….docx` | 上面檔案中未校對的段落 |
| `word/<篇>_序言_….docx` | 有序言的篇才有 |
| `epub/`、`pdf/` | 只有已校對且收入書稿的段落 |
| `html/` | PDF 的來源 |

沒有段落可收的篇會略過並說明原因。重新匯出時，會先刪掉同一篇、同一語言的舊檔。

## 分冊

```json
{"t-xxx": [{"title": "上", "nodes": ["t-aaa", "t-bbb"]}, {"title": "下", "nodes": ["t-ccc"]}]}
```

- 鍵是篇的節點 id；`title` 以簡體書寫；`nodes` 列章或節，未列出的下層節點跟著上層。
- 有段落沒被涵蓋、節點重複或不屬於該篇時，會停止並列出節點。
- 不影響目錄，章節編號也不會因分冊重編。序言放在第一冊。

## 規則

- **能不能公開、匿名與簡繁轉換一律用 `site/model.py` 的結果**，要顯示哪一種文字用 `site/pages.py` 的 `pick()`。
  這裡只把同一個 `Redactor` 套用到 model 沒處理的文字：範本署名、序言、圖片說明。
- 匿名暱稱若仍出現在要輸出的文字裡，匯出會停止，只印段落編號。限制與網站相同，見 `site/README.md`；
  單字或太常見的暱稱只換稱呼位置，不在這項檢查內。
- 未校對段落有底色，前面加紅字「【未校對 N】」，`N` 與清單的序號相同。
- `book.byline` 優先於段落的暱稱與日期。
- 同樣的資料與日期，Word 與 EPUB 每次產生的位元組相同。**PDF 不同，不要納入零差異檢查。**
- Word 目錄的頁碼由 Word 計算，第一次開啟時若是空白，在目錄上按右鍵選「更新功能變數」。
- 插圖在 Word 與 EPUB 轉成 PNG（需要 `dwebp` 或 macOS 的 `sips`），因為舊版軟體不支援 WebP。
- 無法寫入 XML 的控制字元會移除，並列出段落編號。
- `epub_check.py` 只檢查打包、OPF、目錄、XHTML 格式與連結，**不能取代 epubcheck**。對外提供下載前，要用 epubcheck 驗證一次。
- `roundtrip.py` 只扣除新增的段落，其餘差異都會列出；找不到原因就算失敗。`--show` 會印出提問內容，只在本機使用。
