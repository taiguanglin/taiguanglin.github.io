---
name: audio-map2-golden-calib
description: >-
  audio_map2/<month>.json 未經人工 review 的段落做毫秒級起點校準。規則由人工 golden
  （2024-03-29-main、2024-03-30-main，共 101 個邊界）實測歸納：start ＝ 答案文字第一個唸出的詞
  的字級 onset 減一個小 lead（中位數 0.13s），絕不晚於 onset；人名後唸回題幹時從人名起。
  工具 audio_map2/tools/golden_calib.py（learn／propose／apply）＋ FunASR 雙解碼器短窗。
  Use when 校準／校對／對齊 audio_map2 某一場（session）的播放時間。
---

# audio_map2 golden 校準（以 2024-03-29／03-30 人工成果為準）

對象：`audio_map2/<month>.json` 裡**還沒人工 review** 的段（沒有 `meta.lastPlayed`）。
目標：每段從 `start` 播放，第一個聽到的就是答案文字的第一個詞，前面最多留一個極短的靜音。

資料模型、審核 UI、完成閘門見 [`AGENTS.md`](AGENTS.md)。

## 1. golden 來源

| session | 段 | 人工 review | 校準前基準（git） |
|---|---|---|---|
| `2024-03-29-main` | 54（全部 `lastPlayed`） | 2026-11-30 | `c7e78e4` |
| `2024-03-30-main` | 46（44 段 `lastPlayed`＋2 段 `zero` 無音訊） | 2026-11-28～29 | `8ca4166` |

人工相對機器值的改動（96 個可比對的段）：

| 改動 | 段數 | 意義 |
|---|---|---|
| 不動 | 13 | 機器值已貼齊 |
| ±0.5s 內（多為 −0.1／−0.2／−0.3） | 39 | 用 UI 的 ±0.1/0.3/0.5 鈕把起點往前推到首字前 |
| 0.5–3s | 14 | 機器值落在人名之後或過渡語上 |
| **>3s（最大 −55s）** | **27** | 機器值落在答案中段／唸回題幹之後；人工拉回人名 |
| null → 補時間 | 3 | 「音檔中找不到對應內容」其實有唸 |
| 往後移 | 5 | 只有 +0.05～+1.3s，且全部仍不晚於首字 onset |

→ **機器值（即使 notes 寫著「anchor:字級」）不能信**；四分之一以上錯了好幾秒。

## 2. 規則（101 個 golden 邊界實測）

### 2.1 起點公式

```
onset = 答案文字第一個「唸出的」詞的字級 onset（opus／mp3 雙解碼器）
lead  = min(0.15, 0.5 × (onset − 前一個字的 onset))
start = onset − lead            ← 毫秒，三位小數
```

- golden `onset − start`：中位數 **0.13s**、p10 0.02s、p90 0.24s；**0 個晚於 onset**。
- 前一個字貼得很近（上一段尾巴緊接著）時 lead 趨近 0，不要硬留 0.15s 而吃進上一段的尾字。
- `golden_calib.py learn` 對 golden 重算：中位誤差 0.08s，81/94 在 0.3s 內；剩下的全是
  工具標成 `WEAK` 的那類，所以 **WEAK 一律人工判讀**（§3 步驟 3）。

### 2.2 「第一個唸出的詞」是什麼

| 答案文字開頭 | 音檔 | start 落點 | 例 |
|---|---|---|---|
| 人名，（`青白瓷，…`） | 人名（常被唸歪） | 人名 onset | `莫西→莫西呀`、`阿白→八百`、`心灯→新灯`、`Kiv→KIB`、`慧梨→桂离` |
| 人名，＋答案 | **人名 → 唸回題幹 → 答案** | 仍是**人名** onset（可在正文前 5–12s） | 03-30 `翅→吃上班族吃完饭后…`、`心灯啊想到一个问题…` |
| 人名唸兩次／口誤重來 | `虚文…虚云的问题` | **第一次** | 03-28 #6、#10 |
| `第二个问题，…`／`还有…` | 同字 | 該過渡語 onset（文字含它就屬本段） | 03-29、03-30 多例 |
| 正文（文字不含過渡語） | `还有这个＋正文` | 正文 onset；`还有这个／下一个`**屬上一段** | 03-30 多例 |
| 正文，但老師先唸了題目關鍵詞 | `还有这个平等佛性 … 佛教说的平等佛性` | 關鍵詞 onset（唸回題幹屬本段） | 03-28 #9 |
| 人名（老師沒唸名字） | `还有这个＋正文`（以過渡語代替點名） | 過渡語 onset（它就是本段的開場） | 03-27 #26 |
| 正文 | `你＋正文`（同一口氣） | 含那個 `你`，不要切在字中間 | 03-27 #22 |
| 正文（同一提問者的第二題，文字不含名字） | 上段答完 → **重呼名字**（＋唸回題幹）→ 正文 | 重呼的人名 onset（重呼不在上段文字內，屬本段）；正文前 7–8s | 03-23 #16 `王先生啊…抽烟喝酒没戒`、#36 `散步的蜗牛啊 念地藏经有违缘` |
| 第一段 | 開場無框語 | 首字 onset −0.15s；`opening = [0, #1.start]` | 03-29 #1、03-30 #1 |

容許：golden 有少數例把緊貼正文的 `还有` 一起算進本段。這種 ≤1s 的差異不必強求，
但**絕不可以晚於答案首詞**。

### 2.3 結構與收尾

- `end[i] = start[i+1]`；`opening.end = #1.start`；末段 `end = closing.start`。
- **末段一路延到講話結束**；`closing.start` ＝最後一個字之後，`closing.end` ＝ `ffprobe` 實測檔長。
- `segments[]` 是播放順序；音檔先答後題時依音訊序重排（golden 03-29 有 `reordered:` 例）。
  `propose` 對某段 `NOHIT`、或舊窗裡聽到的是**別段**的答案，先用整場轉錄搜答案關鍵詞確認音訊序；
  順序錯了就用 `swap_order.py --shift <sid>:A:B` 搬位（它會重編 `index`／`stable_key`，這是
  §2.4 唯一允許的例外；A 在前時落在 B−1 的位置），再把搬過的段 `start` 暫設為粗定位值重跑
  `propose`（`propose` 只在舊值 −60s／+20s 內找）。實例：03-27 舊 #10 共济会 實際在 706s，
  搬到 #13；它的舊窗裡其實是下一段「坚持到往生极乐」(325s) 的答案。
- null 段：整場轉錄＋SRT 都查得到 → `apply --set i=秒` 補時間（只有 `--set` 會補 null 段）；
  真的沒唸才 `zero: true`（`start/end=null`、label `''`）。實例：03-27 #50 那米「音檔中找不到」，
  其實在 3517.85，原本被併在 #49 尾巴。

### 2.4 不可以動的

- 文字欄位一字不動：`q_text / answer_text / questioner / question_time / index / question_id /
  stable_key / chapter_* / *_preview / opening.text / closing.text`（`index`／`stable_key` 只有
  §2.3 依音訊序重排時由 `swap_order.py` 改）。
- **不寫 `meta.lastPlayed`／`meta.lastEdited`**：那是「人工在 UI 實際聽過」的完成閘門
  （電子書播放鈕只注入有 `lastPlayed` 的段）。校準只把時間做對，完成仍要人去 UI 聽。
- 只動目標 session；其他 session 與 `stats` 原封不動。

## 3. 流程

ASR 一律用 `tool/sense_voice/.venv`。

```bash
cd /Users/paul/tai/taiguanglin.github.io/tool/sense_voice
M=2024-03; S=2024-03-28-main; D=2024-03-28
cp ../../audio_map2/$M.json /tmp/$M.backup.json

# 0)（可選）規則自我驗證：golden 的短窗快取 → 重算 → 比人工值
.venv/bin/python ../../audio_map2/tools/batch_anchor.py --month $M --date 2024-03-29,2024-03-30 --out /tmp/am2_gold
.venv/bin/python ../../audio_map2/tools/golden_calib.py learn --month $M \
    --sessions 2024-03-29-main,2024-03-30-main --cache /tmp/am2_gold

# 1) 整場字級轉錄（粗定位用；有 ±數秒漂移，只拿來找「大概在哪」）
.venv/bin/python ../../audio_map2/tools/full_transcribe.py --month $M --date $D

# 2) 候選：粗定位（往前 60s／往後 20s，單調）→ 雙解碼器 12s 短窗 → 套 §2.1
.venv/bin/python ../../audio_map2/tools/golden_calib.py propose --month $M --session $S \
    --out /tmp/am2_${D}_proposals.json

# 3) 人工判讀每個 WEAK（及任何 |Δ|>3s）：印窗內字級時間軸，依 §2.2 決定 onset
.venv/bin/python ../../audio_map2/tools/onset_at.py --month $M --session $S --at <秒> --span 3 5

# 4) 寫回（end 由 start 鏈反推、label、status=manual、confidence、notes 記證據）
.venv/bin/python ../../audio_map2/tools/golden_calib.py apply --month $M --session $S \
    --proposals /tmp/am2_${D}_proposals.json --set 10=747.32 --set 27=1884.26 \
    --stamp $(date +%F) --inplace
#    需要時 --closing-start／--closing-end；不改的段 --skip 3,7

# 5) 驗收（§4）：以新值重跑短窗
.venv/bin/python ../../audio_map2/tools/batch_anchor.py --month $M --date $D --out /tmp/am2_${D}_verify
```

`propose` 會標 `WEAK` 的情況：雙解碼器不一致（`XDEC`）、只有一個解碼器、比對分數 <0.8、
人名找不到（`+burst`／`+none`）、只靠 3–4 字探針、或與舊值差 >3s。

`apply` 的 confidence：雙解碼器一致且分數 ≥0.8 → 0.92，其餘 0.85；notes 追加
`| <stamp> golden-calib: 舊→新（方法；證據；lead≤0.15s）`。

## 4. 驗收

- [ ] 從每個新 `start` 起，短窗第一個字＝答案首詞（容許 ASR 變形），`onset − start` 落在 0–0.3s
      （2024-03-28：0.06–0.21s；2024-03-27：0.01–0.33s，中位都是 0.15s）。
- [ ] 鏈完整、嚴格遞增；`opening.end == #1.start`；末段 `end == closing.start`；`closing.end == 檔長`。
- [ ] 與備份比對（以 `question_id` 對應段落）：非時間欄位 0 改動（重排段的 `index`／`stable_key` 除外）、
      其他 session 0 改動、無新增 `meta`。
- [ ] `git diff --stat` 只有目標 session 的行（JSON 以 `ensure_ascii=False, indent=2`＋尾隨換行寫回）。
- [ ] 回報改了哪些段、哪些是人工判讀（含 onset 證據），並提醒：到 UI 實聽後才會出現播放鈕。

## 5. 判讀時踩過的坑

1. **雙解碼器「同一串時間戳、字標差一格」**：一個解碼器多認一個語氣字，後面的字全部往前錯一格
   （2024-03-28 #20 #27 #34）。看時間戳序列而不是字：兩邊時間戳幾乎相同時，以停頓位置判斷
   哪個字才是首詞，必要時用 3–4s 的窄窗再解一次確認（#27 `云` 在五個窗都落在 1884.41–1884.56）。
2. **單字名**（`云`、`对`、`敬`、`无`、`吉`）容易撞到正文裡的同音字；只信「停頓之後、緊接正文」那一個。
3. **字母名**被唸成一串字母或音譯（`W权→w圈`、`Ella→爱了`、`Winnie→晕…晕捏`），
   拼音比對分數低——用「正文前緊鄰的一口短氣」判讀。
4. **機器 notes 的 `anchor:字級 opus/mp3 …` 不是定案**：2024-03-28 #25 舊值晚了 24s（落在答案中段），
   #10 舊 notes 記著正確的第一次人名 onset，start 卻停在第二次。
5. **背景執行 ASR 要用 Shell 工具的背景模式**，不要用 `( … &)`——子行程會隨 shell 結束被收掉，
   log 停在模型載入、看起來像卡住。
6. 整場轉錄只用來粗定位；中段可漂數秒（03-27 末段約 +3.3s），**絕對時間只信 12s 內的短窗**。
7. **英文字母串會把字級時間戳拉長**：03-27 #16 `chyb121` 在 10s 窗裡 `C` 861.70 與 `HYB` 865.6 之間
   空了 4s、後面的「清明节」也晚了 1.5s；從 863.5 起的窄窗反而正確。遇到字母名、或不同窗的
   onset 差 >0.1s 時，直接看**能量包絡**（ffmpeg 轉 16k PCM、每 20–50ms 算 RMS）找靜音後的第一口氣：
   03-27 #16 861.65、#34 1946.26、#36 2210.78 都是這樣定案／確認的。
8. 驗收時看到新起點後「第一個字」是上一段的尾字（`急还有…`、`能还有…`），多半又是第 1 條的
   字標錯位：`着急`／`可能` 不可能被 1.5s 停頓拆開。以停頓或能量包絡判定，不要因此把起點往後挪。
