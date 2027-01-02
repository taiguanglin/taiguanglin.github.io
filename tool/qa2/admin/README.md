# qa2/admin：校對網站

讀寫 `qa2_data/` 的純前端頁面。需求見 `docs/wenda2-redesign/DESIGN.md` §8、§10，驗收見 `IMPLEMENTATION.md` §6.2。
已上線到 `https://taiguanglin.info/qa2_admin/`；正常發布走 `tool/qa2/publish.py --push`，會一併重建讀者網站、管理員網站與 sitemap。手動更新時用 `build.py --out qa2_admin` 複製到根目錄公開目錄。

| 路徑 | 用途 |
|---|---|
| `index.html`、`admin.css` | 頁面與樣式（CSP 與 noindex 在 `index.html`） |
| `build.py` | 產生 `shared/`；`--check` 檢查是否最新；`--out` 複製上線檔案 |
| `shared/` | **產生的檔案，勿手改**。`tags.schema.json` 例外，是手寫的 |
| `js/main.js` | 進入點：啟動、儲存、衝突對話框、設定、快捷鍵 |
| `js/config.js`、`js/api_root.js` | repo、分支、路徑；API 位址（試用伺服器會換掉這個檔） |
| `js/github.js` | Git Data API、錯誤分類、遮蔽權杖 |
| `js/save.js`、`js/merge.js` | 多檔合成一次提交；段落層級三方合併 |
| `js/store.js` | 畫面與資料之間唯一的入口：載入、索引、修改、復原 |
| `js/db.js`、`js/drafts.js` | IndexedDB；草稿 |
| `js/token.js` | 權杖存放 |
| `js/model.js`、`js/validate.js` | 段落規則、佇列、進度；存檔前檢查 |
| `js/manage.js` | 目錄與標籤的新增、改名、搬移、合併、刪除 |
| `js/toc_pick.js` | 選擇目錄節點的對話框（可搜尋、可當場新增），校對畫面與目錄頁共用 |
| `js/publish.js` | 計算尚未發布的段落 |
| `js/diff.js`、`js/trad.js` | 文字差異；繁體預覽與例外 |
| `js/player.js` | 播放（多區間、跨檔） |
| `js/review.js`、`js/toc_view.js`、`js/tag_view.js`、`js/publish_view.js`、`js/ui.js` | 畫面 |
| `dev/serve.mjs` | 本機試用伺服器 |
| `dev/mock_github.mjs` | 記憶體裡的假 GitHub |
| `dev/fixture.mjs` | 測試用的虛構資料 |
| `dev/chrome.mjs` | 以 DevTools 協定操作 Chrome |
| `dev/logic.test.mjs`、`dev/browser.test.mjs` | 測試 |

## 指令

```bash
PY=tool/word_audio_map2/.venv/bin/python
node tool/qa2/admin/dev/serve.mjs              # 試用，權杖輸入 test-token；--port 可換埠
$PY tool/qa2/admin/build.py                    # schema、canonical.mjs 或簡繁規則改過後要跑
$PY tool/qa2/admin/build.py --check
$PY tool/qa2/admin/build.py --out qa2_admin    # 手動上線
python3 tool/qa2/publish.py --push            # 建議：統一發布讀者＋管理員＋sitemap
node --test tool/qa2/admin/dev/logic.test.mjs
node --test tool/qa2/admin/dev/browser.test.mjs  # 需要 Chrome；位置不同時設 CHROME
$PY -m pytest tool/qa2/tests/test_admin.py     # 以上兩組測試都包含在內
```

試用伺服器以工作樹的 `qa2_data/` 為初始內容，儲存只改記憶體。
用一般的靜態伺服器開啟時，連的是**真的 GitHub**。

## 規則

- **不寫 `innerHTML`，不用 `console`，不加第三方程式。** `test_admin.py` 會檢查。
- 提交前一定重讀 `main`，ref 更新不使用 force。同一段兩邊都改過時由使用者選擇，
  捨棄的一方留在這台裝置，可從「發布」頁下載。
- 不合規則的段落不會存出去，其餘照存；修改留在草稿。
- 草稿先同步寫入 `localStorage`，寫進 IndexedDB 後才移除。兩者都失敗時持續顯示警告，
  但不擋編輯與儲存。
- 同一瀏覽器只允許一個分頁編輯。
- 權杖預設只在 `sessionStorage`。勾選「記住」才放 `localStorage`，同網域的其他頁面也讀得到。
- 修改起訖不會動到其他段落。重疊只提示，由使用者按按鈕修改對方。
- 通過時若沒聽過結尾，`audio.tail` 維持未確認，段落仍留在「結尾待確認」。
- 已校對的段落再修改，仍是已校對，只更新 `reviewed_at`。
- 目錄的最上層與其他節點規則相同，都可新增、改名、排序、移動、合併、刪除（使用者 2027-01-01 決定，
  取代先前「五大篇不可改」）。至少保留一個最上層節點。程式不可寫死篇數或篇名，一律用 `store.toc.roots`。
- 節點代號建立後不變，改名與搬移都不改段落。
- 刪除有內容的節點時，要先選好去處，段落與子節點搬走後才刪（等同合併）；空節點確認後直接刪。
- 兩台裝置同時改目錄，合併後若仍有段落或子節點指向不存在的節點，就擋下不存。
  頁首會說明原因並提供修法（`manage.js` 的 `troubles`）。
- 繁體是預覽，以發布結果為準。抽樣 72,796 字，與發布版差 17 字，多半是「了解／瞭解」。

## 改目錄

所有修改都先留在這台裝置，按「儲存」才生效；做完可按提示裡的「復原」或頁首「復原」。
拖曳只是捷徑，鍵盤與觸控都有對應的按鈕；新增拖曳功能時也要保留按鈕。

| 要做的事 | 操作 |
|---|---|
| 改一段的位置（校對畫面） | 按「變更目錄位置」或 `C`，輸入文字篩選，選節點 |
| 改一段的位置（目錄頁） | 段落列右邊的「改位置」；同一個對話框也能調整節點內的順序 |
| 一次移動多段 | 勾選後按「移到其他節點…」，或拖曳其中一列到左邊的節點 |
| 調整段落順序 | 拖曳到另一列的上緣或下緣，或用「往前一格」等按鈕。只影響匯出的書；讀者網站一律照日期 |
| 連續歸到同幾個節點 | 選節點的對話框上方列出「最近用過」，按一下就完成 |
| 放進還不存在的節點 | 在選單輸入名稱，選「新增「…」」，再選它要放在哪裡 |
| 找節點 | 樹上方的篩選欄，繁簡皆可；↑↓ 移動，←→ 收合與展開。展開狀態會記住 |
| 新增節點 | 「新增最上層」「新增子節點」；「更多」裡有「在前面新增」「在後面新增」 |
| 搬移節點 | 「移到其他節點底下…」；選「最上層」即升為最上層。也可拖曳：放在列中間是放進去，上緣、下緣是排在前後 |
| 刪除節點 | 「刪除…」；有內容時在同一個對話框選去處，再按「移過去並刪除」 |

## 改標籤

標籤頁可依名稱、同義詞、定義篩選（繁簡皆可）。按段數會回到校對畫面，列出有這個標籤的段落；
在「尋找」輸入 `#名稱` 也一樣。合併與刪除後可按提示裡的「復原」。

## `qa2_data/tags.json`

檔案不存在時視為沒有標籤；第一次儲存標籤時建立。格式見 `shared/tags.schema.json`：

```json
{
  "tags": [
    { "id": "tag-shuangpan", "name": "双盘", "group": "修行方法", "definition": "何時使用這個標籤", "synonyms": ["跏趺坐"] }
  ]
}
```

- `id` 符合 `^tag-[0-9a-z-]+$`，建立後不變；段落只存 `id`，改名不必改段落。
- `name`、`synonyms` 用簡體。合併標籤時，被併入的名稱會留作同義詞。
- 陣列順序就是顯示順序。

## 未發布數量

讀取 `qa2/build_manifest.json` 的 `source_commit`，拿那次提交與目前的 `main` 逐段比較。
沒有這個檔案時顯示「尚未發布過」；`source_commit` 是 `null`（建置時資料有未提交的修改）時顯示無法計算。
