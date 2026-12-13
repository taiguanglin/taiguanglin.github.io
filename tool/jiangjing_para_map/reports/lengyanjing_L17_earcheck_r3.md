# 《楞嚴經》L17 r3 人工試聽與殘餘清單

## 狀態與量化結果

- L17[8]–[118] 共 **111/111 個可調段**完成全講 64 個重疊切片、逐段裁決、root 自我覆核與後半[63]–[118] 56 段補強；[0]–[7] confirmed zero 未動。
- 初裁 4 個 start 修正，post-review 再修 2 個，合計 **6 個 start 修正**；105 個保留。
- 兩個重複句誤修在套用前撤回；[66]/[90] 的殘餘負 lead 另以 post-review amendment 追加，沒有藏在初裁後面。
- 晚切 <−0.3s **4 段 → 0 段**；實體停頓支持 75→73，減少的是接觸型必要調整，未為支持率吞字。
- 最終 SoT SHA-256：`dd594c25b1654c6196465dd3f2a303e451faf17cd5c87b68fa4e2ed9a6d48ee7`，與 sandbox byte-identical；第 2／3 次套用皆 **0 段變更**。
- 鏈、單調、負長度、短胖 span、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L17 reviewed=false 未代勾**。

## 試聽重點

- [24] 278.650／[28] 334.660／[37] 505.090／[72] 1186.330：由切片段頭補正，不套用 [72] 的 −5.82s offset。
- **[66] 1025.600**：舊 note 漏配「阿難繼續問」@1025.87，strict 貼近段頭。
- **[90] 1411.600**：舊 note 漏配「所以接著說」@1411.90；不是 1414.103 的後段位置。
- [17]/[19] 與 [94]/[96] 的「晚切」是前段重複句，現值未改；這是下一輪不可重犯的錯配案例。
- 21 個只有文字／舊邊界段降為 `interp`、conf≤0.75；其餘 local/contact 段共 39 個 `interp`，需耳核。

## 工具殘餘裁定

- `span_audit`：97 span_ok、8 skip_ok、**1 span_bad、13 unknown**；span_bad 是主 dump 前段／重引錯配，未 auto-fix。
- metric 唯一晚切候選是重文假陽性；`pin_check` pinned 6、lead-in 26、**bleed 0**。
- `milli_audit` 鏈破口 0；短導言 [20] no-evidence 與長經句 [48] 已由切片／實停核對，不設 zero。
- batch fuzzy-early [24][51][89] 是前段文字錯配，未採用 auto-fix。

## 證據文件

- `lengyanjing_L17_adjudication_r3.json`、`lengyanjing_L17_review_r3.json`、`lengyanjing_L17_second_half_audit_r3.json`
- `lengyanjing_L17_post_review_amendments_r3.json`（[66]/[90] 追加修正）
- `lengyanjing_L17_structural_r3.json`、`lengyanjing_L17_sandbox_r3.json`
- `span_audit_lengyanjing_L17_r3.json`、`lengyanjing_L17_milli_r3.json`、`lengyanjing_L17_batch_r3.json`、`lengyanjing_L17_metric_r3.json`、`lengyanjing_L17_pin_only_r3.log`
