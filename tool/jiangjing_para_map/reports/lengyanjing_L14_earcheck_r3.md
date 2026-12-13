# 《楞嚴經》L14 r3 人工試聽與殘餘清單

## 狀態與量化結果

- L14[6]–[118] 共 **113/113 個可調段**完成全講 63 個重疊切片、逐段裁決、root 自我覆核與後半[62]–[118] 57 段補強；[0]–[5] confirmed zero 未動。
- **67 個 start 修正**；46 個保留。第一輪自動提案另有 5 組倒序／共用邊界與 3 個舊 note 漏配，已全部聯合重裁後才套用。
- 晚切 <−0.3s **61 段 → 0 段**；lead 中位數 **−0.910 → +0.200s**。實體停頓支持 **33/113 → 85/113**。
- 正式套用第 1 次 113 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`50ec7293c88f90107feb8ec7c77e33bef1f857f34f31242816c70d912929bb94`，與 sandbox byte-identical。
- 鏈、單調、負長度、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L14 reviewed=false 未代勾**。

## 聯合邊界案例

- [30]/[31]：短導言 498.887 與「何以故」500.000；不倒序。
- [45]/[46]：導言 751.738 與「譬如」754.600；不共用停頓。
- [70]/[71]：SUTRA 大講堂 1224.063 與 COMM 白話 1227.025。
- [94]/[95]：「暗還黑月」1566.157 與「同樣的道理」1567.608。
- [103]/[104]：「八種見精明性」1627.183 與「那麼你這個」1630.823。
- 舊 note 漏配：[32] 503.006、[62] 1041.790、[107] 1677.250，已由切片補出，不可因無 own_first 欄位就保留錯值。

## 短段與弱證據

- [18] 0.55s、[43] 1.38s、[96] 0.34s、[97] 0.34s、[101] 0.18s：均為經文／白話交錯或短句 READ，不是 zero；不可為結構全綠硬拉長。
- 多個段沿舊資料 conf=0.0，沒有灌高；34 個舊 note 缺欄位段中，26 個只有文字／舊邊界者降為 `interp`、conf≤0.75。
- 7 個 local-offset、13 個手動切片覆核與其他 contact 段共 38 個 `interp`，請依裁決表耳核；19 組重疊時間離群只作限制，合成 END 不作真值。

## 工具殘餘裁定

- `span_audit`：97 span_ok、6 skip_ok、2 tiny、**3 span_bad、11 unknown**。
  - [43][70][78] span_bad 均為主 dump 前段／重引錯配；切片 own_first 與現值所有權一致，未 auto-fix。
  - 其餘 unknown 是短經句、短導言、重引或改述；不把 no-hit 當 zero。
- metric 唯一較晚的 [74] 其 clip lead=0.000，為重文假陽性；`pin_check` pinned 0、lead-in 25、**bleed 0**。
- batch fuzzy-early [66][113] 是前段內容錯配，未採用 auto-fix；鏈破口 0。

## 證據文件

- `lengyanjing_L14_adjudication_r3.json`、`lengyanjing_L14_review_r3.json`、`lengyanjing_L14_second_half_audit_r3.json`
- `lengyanjing_L14_structural_r3.json`、`lengyanjing_L14_sandbox_r3.json`
- `span_audit_lengyanjing_L14_r3.json`、`lengyanjing_L14_milli_r3.json`、`lengyanjing_L14_batch_r3.json`、`lengyanjing_L14_metric_r3.json`、`lengyanjing_L14_pin_only_r3.log`
