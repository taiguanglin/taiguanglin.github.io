# 階段 1 匯入對帳報告

> 由 `import_all.py` 產生，請勿手改。本報告公開，只列 ID，不含提問內容。

## 數量

| 項目 | 數字 |
|---|---|
| 場次 | 253 |
| 原始段落 | 9271（`audio_map2` 5814＋`audio_map` 3457） |
| 匯入後段落 | 9271 = 9271 − 2（兩段合併）＋ 2（一段拆兩段） |
| 無音訊 | 76，其中 55 段殘留起點，已忽略 |
| 舊問答卡 | 9275，可轉址 9275 |
| 插圖 | 64 |
| Excel | 5817 列，對上 5808 |
| 範本 | 820 條，匯入 820 |
| 舊目錄節點 | 542（0 個只見於 Excel） |

## 舊問答卡與段落的差額

9275 張 = 9264 段各一張 ＋ 8 張與他卡共用段落 ＋ 3 張指向開場或收場 ＋ 0 張沒有去處

9271 段 = 9264 段有舊卡 ＋ 7 段沒有舊卡

對應方式：既有章節連結 5776、同一 ID 3452、內容比對 44、開場或收場 3

## Excel 與分類檔

Excel 對應方式：答案前 40 字相同 5751、相似度比對 57、內容包含在已對上的段落 7、開場或收場 2

Excel 舊目錄與舊電子書位置：相同 5702，不同 105（不同時以舊電子書為準）

分類檔 3458 筆、3451 個 ID；直接對上 3437 段，拆分子題對上 13 段

## 音頻起訖與來源不同，已依 time_fixes.json 更正（2）

- `question-26e4d15e37cf`（2024-02-26-main #17）：1106.95–1142.01 → 1106.95–1142.01、1208.4–1233.19
- `question-21d6bb0c8205`（2024-02-26-main #18）：1142.01–1233.19 → 1142.01–1208.4

## 一段拆成兩段（無音訊）（1）

- `question-4de0f01ae02d` → 另立 `question-7ced7852047e`（2024-03-01-main #56）

## 一段拆成兩段（切點已由兩套辨識模型核對）（1）

- `question-d66f8ef6710f` → 另立 `question-a8ff2ac83f25`（2024-04-26-main #14）

## 開場或收場文字不完整，取自 Excel（1）

- `2025-01-18-wechat#closing` ← 第 4604 列

## 舊問答卡對到開場或收場（3）

- `question-20251113-wechat-closing` → `2025-11-13-wechat#closing`
- `question-orphan-3e42bdf461b2` → `2024-12-09-tieba#opening`
- `question-orphan-61dc46b01b0b` → `2025-01-18-wechat#closing`

## 多張舊卡指向同一段（8）

- `question-6b4d4b0d19da`（2025-05-14-tieba #20）：2 張
- `question-afdc5decfa2c`（2024-09-14-main #25）：2 張
- `question-fdd9990c5009`（2024-02-12-main #11）：2 張
- `question-f0abe66f1213`（2024-02-15-main #19）：2 張
- `question-f9d222ae15c3`（2025-05-16-tieba #39）：2 張
- `question-adece2c8513c`（2026-01-05-guanwang #7）：2 張
- `question-8e039fad65cb`（2024-11-11-main #30）：2 張
- `question-ad10a3f803a0`（2024-04-25-main #19）：2 張

## 沒有出現在舊電子書的段落（7）

- `question-0065a7ee447e`（2024-02-18-main #1）
- `question-e9648f6d7fdf`（2024-02-19-main #1）
- `question-af36b4dc0190`（2024-03-01-main #55）
- `question-16038abecd91`（2024-03-01-main #73）
- `question-f1c8cf950450`（2025-03-14-tieba #20）
- `question-17c49efa4158`（2025-05-12-wechat #65）
- `question-c49f387450ab`（2025-05-17-wechat #11）

## 回答混在提問欄，已拆開（3）

- `question-0065a7ee447e`（2024-02-18-main #1）
- `question-e9648f6d7fdf`（2024-02-19-main #1）
- `question-22e2ca8ecd7b`（2026-03-05-guanwang #28）

## 只有標記文字（建議不收）（1）

- `question-af36b4dc0190`（2024-03-01-main #55）

## 師父自白放在提問欄，已移到回答欄（5）

- `question-90b8b186d511`（2024-11-11-main #1）
- `question-ec8a27c95746`（2024-12-09-tieba #41）
- `question-f1c8cf950450`（2025-03-14-tieba #20）
- `question-c06de0f08dca`（2025-03-14-wechat #26）
- `question-17c49efa4158`（2025-05-12-wechat #65）

## 沒有提問文字（1）

- `question-5003dcd481fe`（2025-05-15-tieba #4）

## 提問空白，取自舊電子書（1）

- `question-54c260693682`（2025-05-15-tieba #15）

## 回答空白，取自舊電子書（1）

- `question-abac2d078a68`（2025-05-16-wechat #13）

## 提問日期取自舊電子書（8）

- `question-28dc2787d5d3`（2024-02-18-main #37）
- `question-4d4c32619b81`（2024-02-25-main #66）
- `question-56b67e287323`（2024-02-25-main #67）
- `question-b0c7450b23a8`（2024-03-12-main #57）
- `question-55ae1754da43`（2024-04-22-main #13）
- `question-1e2fb1921fd0`（2024-04-22-main #14）
- `question-60f67e69a2ba`（2024-05-20-main #15）
- `question-684d27fd8c0c`（2024-05-22-main #9）

## 提問日期晚於答疑日期（2）

- `question-31349c08c41d`（2024-02-22-main #65）
- `question-7cfc4ed60b1c`（2024-03-20-main #5）

## Excel 多列對到同一段（7）

- 第 35 列 → `question-fdd9990c5009`（2024-02-12-main #11）
- 第 178 列 → `question-f0abe66f1213`（2024-02-15-main #19）
- 第 2152 列 → `question-ad10a3f803a0`（2024-04-25-main #19）
- 第 3491 列 → `question-afdc5decfa2c`（2024-09-14-main #25）
- 第 3545 列 → `question-8e039fad65cb`（2024-11-11-main #30）
- 第 5541 列 → `question-6b4d4b0d19da`（2025-05-14-tieba #20）
- 第 5712 列 → `question-f9d222ae15c3`（2025-05-16-tieba #39）

## Excel 列是開場或收場白（2）

- 第 3917 列 → `2024-12-09-tieba#opening`
- 第 4604 列 → `2025-01-18-wechat#closing`

## Excel 模糊吻合（建議抽查）（2）

- 第 3958 列 → `question-ec8a27c95746`（2024-12-09-tieba #41），0.67
- 第 5239 列 → `question-c06de0f08dca`（2025-03-14-wechat #26），0.69

## Excel 答疑日期與場次不同（1）

- 第 4465 列 2025-01-15 → `question-c91dabdab362`（2025-01-16-tieba #1）

## 沒有舊目錄位置（6）

- `question-0065a7ee447e`（2024-02-18-main #1）
- `question-e9648f6d7fdf`（2024-02-19-main #1）
- `question-af36b4dc0190`（2024-03-01-main #55）
- `question-16038abecd91`（2024-03-01-main #73）
- `question-f1c8cf950450`（2025-03-14-tieba #20）
- `question-17c49efa4158`（2025-05-12-wechat #65）

## 段落不在分類檔（7）

- `question-0ba9789c6588`（2026-03-02-wechat #16）：已由舊卡取得目錄
- `question-132aa3482fb1`（2026-03-02-wechat #1）：已由舊卡取得目錄
- `question-25c614812776`（2025-07-09-tieba #6）：已由舊卡取得目錄
- `question-39ce0856742c`（2025-07-12-tieba #5）：已由舊卡取得目錄
- `question-7fbc4028ee68`（2025-06-10-tieba #33）：已由舊卡取得目錄
- `question-937982b58c6d`（2025-07-12-tieba #6）：已由舊卡取得目錄
- `question-b19008405a33`（2025-08-06-tieba #25）：已由舊卡取得目錄

## 分類檔的 ID 不在段落中（14）

- `question-07f2bbb62dca`：舊電子書也沒有這個 ID（重新分段前的舊識別碼）
- `question-165dc874b39d`：舊電子書也沒有這個 ID（重新分段前的舊識別碼）
- `question-20cda8f4a851`：舊電子書也沒有這個 ID（重新分段前的舊識別碼）
- `question-281caab80c72`：拆分前的母題，子題已各自對應
- `question-37b35cba5903`：拆分前的母題，子題已各自對應
- `question-3ee58d26ada4`：舊電子書也沒有這個 ID（重新分段前的舊識別碼）
- `question-49730e722dac`：舊電子書也沒有這個 ID（重新分段前的舊識別碼）
- `question-64a6a17e02f6`：舊電子書也沒有這個 ID（重新分段前的舊識別碼）
- `question-a0781e879db6`：拆分前的母題，子題已各自對應
- `question-a0951a205496`：舊卡 → `question-adece2c8513c`
- `question-c1868f876b7d`：拆分前的母題，子題已各自對應
- `question-d9c8550b6dae`：拆分前的母題，子題已各自對應
- `question-f48fe8a1ef62`：舊電子書也沒有這個 ID（重新分段前的舊識別碼）
- `question-fff2c6e76f2a`：拆分前的母題，子題已各自對應

## 範本署名與段落資料不同（已保留範本寫法）（25）

- 第 1 條 → `question-7b8378f4ee0c`（2024-03-19-main #14）
- 第 6 條 → `question-39f2e0566e85`（2024-12-12-wechat #27）
- 第 7 條 → `question-bd00451aad92`（2024-12-12-wechat #28）
- 第 63 條 → `question-38915adf6bef`（2024-11-15-main #52）
- 第 96 條 → `question-dc752ea637aa`（2024-02-22-main #61）
- 第 101 條 → `question-c8007c61a2e7`（2024-03-26-main #56）
- 第 114 條 → `question-d7ee8b2e14a3`（2024-11-13-main #46）
- 第 188 條 → `question-2ebe45f0613a`（2024-12-14-tieba #28）
- 第 195 條 → `question-fa15fcf5e6a1`（2025-03-12-tieba #12）
- 第 214 條 → `question-7c0533b42207`（2025-03-15-tieba #33）
- 第 232 條 → `question-62706f7284f9`（2025-03-12-tieba #13）
- 第 350 條 → `question-f9c530b978ee`（2024-05-21-main #1）
- 第 402 條 → `question-9601154712a3`（2024-07-16-main #25）
- 第 403 條 → `question-43d08514e80e`（2024-07-16-main #26）
- 第 454 條 → `question-684d27fd8c0c`（2024-05-22-main #9）
- 第 463 條 → `question-7d9bb93e61fa`（2024-11-15-main #53）
- 第 496 條 → `question-e451bff0b3f6`（2024-09-14-main #45）
- 第 523 條 → `question-e9467c9c4a01`（2024-03-19-main #13）
- 第 540 條 → `question-19bcc7b0c792`（2024-06-18-main #32）
- 第 552 條 → `question-7b1626b87242`（2024-11-13-main #17）
- 第 609 條 → `question-f0aca10ab723`（2024-03-19-main #15）
- 第 644 條 → `question-83233597ab00`（2024-09-14-main #14）
- 第 713 條 → `question-97d5f791c201`（2025-01-15-wechat #14）
- 第 767 條 → `question-b602f81721d8`（2025-03-13-tieba #26）
- 第 793 條 → `question-d51dcfd484ba`（2024-06-22-main #12）

## 範本日期與段落資料不同（已保留範本寫法）（7）

- 第 133 條 → `question-e7cbd3152ad2`（2024-02-23-main #37）
- 第 248 條 → `question-d174c4694953`（2024-02-19-main #42）
- 第 329 條 → `question-4e3ef4ea7503`（2025-05-12-tieba #16）
- 第 330 條 → `question-f6d310ff5368`（2025-05-12-tieba #17）
- 第 492 條 → `question-8247fe18e464`（2024-03-28-main #13）
- 第 690 條 → `question-e0feec75eb9e`（2025-02-13-tieba #20）
- 第 756 條 → `question-a1849aff2c4a`（2024-03-30-main #3）

## 範本疑點（5）

- 第 133 條 → `question-e7cbd3152ad2`（2024-02-23-main #37）：提問遺失
- 第 136 條 → `question-c277b313fceb`（2024-03-03-main #42）：3 個回答標記
- 第 137 條 → `question-8c1d4f8ac22b`（2024-03-03-main #43）：2 個回答標記
- 第 248 條 → `question-d174c4694953`（2024-02-19-main #42）：提問遺失
- 第 514 條 → `question-d038b26a27f9`（2024-02-29-main #53）：回答署名漏字，已視為回答

## 範本對應把握較低（建議抽查）（1）

- 第 630 條 → `question-92f6b1d17d49`（2024-06-19-main #1），相似度 0.80

## 範本已併入其他條目（3）

- Excel 第 94 列 → `question-f3e785d16b96`（2024-02-14-main #3），併入第 772 條 `question-6c9924492f66`（2024-02-15-main #48）
- Excel 第 2625 列 → `question-52d4c45511d6`（2024-06-19-main #2），併入第 630 條 `question-92f6b1d17d49`（2024-06-19-main #1）
- Excel 第 2626 列 → `question-30d72b9495bb`（2024-06-19-main #3），併入第 630 條 `question-92f6b1d17d49`（2024-06-19-main #1）

## 消業列未入書（請決定是否收錄）（7）

- Excel 第 2763 列 → `question-20629faddde5`（2024-06-22-main #24）
- Excel 第 3321 列 → `question-739d34c46dc9`（2024-09-10-main #15）
- Excel 第 3322 列 → `question-d0e69555f497`（2024-09-10-main #16）
- Excel 第 4651 列 → `question-a58b7164e738`（2025-02-10-wechat #18）
- Excel 第 4817 列 → `question-d16bd6a910e5`（2025-02-13-tieba #19）
- Excel 第 5019 列 → `question-6bb4452e12ac`（2025-03-10-wechat #19）
- Excel 第 5507 列 → `question-8b615bb3fb5c`（2025-05-13-wechat #19）
