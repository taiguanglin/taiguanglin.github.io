# 《六祖壇經》L15 r5 人工試聽與殘餘裁定

> agent 產出候選校準；未代勾 `confirmed`／`reviewed`。本輪依使用者要求不使用 sub-agent，覆核為 `root_only_recheck_not_independent_reviewer`，不是獨立 reviewer。

## 最高優先試聽

- **[10]** 主 dump 開場缺字；clip_probe 0–8／0–12 兩窗互證，start=0.950，conf=0.75。
- **低信心 [21] [75] [76]**：conf=0.65；同音、群讀／重起與 R 所有權需人耳最終裁定。
- **r5 改值段 [71] [72] [87] [92] [95] [106] [107] [109] [111] [113]**：前兩位為 contact 精確 END 修正，其餘含新實停重裁；請逐段聽前段尾、段頭與停頓。
- **[26] [51] [86] [96]**：batch 的 impossible-rate／no-evidence 來自短經文或交錯宣讀，不以字率強改 start；仍請人耳確認短 R 所有權。

## metric >0.7 秒逐筆裁定

完整原始證據見 `liuzutanjing_L15_metric_residuals_r5.json`；metric 只覆蓋 42 段，未覆蓋不代表正確，104 段另由裁決／覆核表逐段覆蓋。

| 段 | d=start−metric t_first (s) | 裁定 |
|---:|---:|---|
| [11] | -3.40 | 保留 r5；metric後命中首次經文內字；真正SUTRA own_first=30.380，start在實停。 |
| [12] | +1.56 | 保留 r5；metric誤取前段SUTRA；真正COMM=34.950，contact正確。 |
| [13] | -2.96 | 保留 r5；metric後命中重引後字；own_first=53.910，start在實停。 |
| [20] | +3.01 | 保留 r5；metric誤取前段SUTRA；真正COMM=190.470。 |
| [27] | +2.63 | 保留 r5；metric誤取前段SUTRA；真正COMM=306.270。 |
| [38] | +2.88 | 保留 r5；metric誤取前段SUTRA；真正COMM=524.070。 |
| [40] | -0.90 | 保留 r5；刻意段前預留；語義引子那麼=555.300，印字對於=555.600，start在實停。 |
| [41] | -1.05 | 保留 r5；刻意段前預留；own_first=592.510，start在實停。 |
| [52] | +1.88 | 保留 r5；metric誤取前段SUTRA；真正COMM=755.340。 |
| [54] | +2.53 | 保留 r5；metric誤取前段SUTRA；真正COMM=793.040。 |
| [55] | -4.09 | 保留 r5；metric後命中白話後字；真正COMM=817.330，start在實停。 |
| [58] | -1.96 | 保留 r5；metric後命中白話後字；真正COMM=917.580，contact正確。 |
| [60] | +1.39 | 保留 r5；metric誤取前段短收尾；真正SUTRA=981.340，start在實停。 |
| [61] | -6.76 | 保留 r5；metric後命中993.730改述；真正COMM=987.120，start在實停。 |
| [65] | -0.74 | 保留 r5；刻意段前預留；own_first=1084.520，start在實停。 |
| [67] | -1.14 | 保留 r5；刻意段前預留；own_first=1136.000，start在實停。 |
| [72] | -1.53 | 保留 r5；metric只取印字我@1241.200，漏語義引子這個@1240.420；r5實停邊界。 |
| [79] | -1.01 | 保留 r5；刻意段前預留；own_first=1346.920，start在實停。 |
| [81] | -2.96 | 保留 r5；metric後命中白話後字；真正COMM=1365.650，start在實停。 |
| [88] | -1.87 | 保留 r5；metric後命中白話後字；真正COMM=1434.220，contact正確。 |
| [94] | -2.41 | 保留 r5；metric後命中第二次改述；真正COMM=1502.310，start在實停。 |
| [105] | -1.01 | 保留 r5；刻意contact段前預留；own_first=1726.110，strict/soft無實停。 |
| [108] | -2.35 | 保留 r5；metric只取印字如果@1844.130，漏語義引子只不過這個報呢@1842.180；contact正確。 |

## 其他 batch suspects

- [61] `early=-6.76s` 是 metric 後命中 993.730 的改述；真正 COMM 念念起惡的話自 987.120 起，保留 986.969。
- [10] no-evidence 是主 dump 開場缺字，已由兩窗切片文字與時間補證，非無音。

## 結構與信心限制

- sandbox：104 段可調段全覆蓋，94 段相對現行 SoT 改值；3 次套用 SHA 相同，structural PASS，無 zero flip、無 >2s 單段新改動。
- 25 個現役 contact 邊界已用本次全檔 strict/soft 重掃，無未解釋實停重疊。
- r5 共 18 段補裁：10 段 replace、8 段 note_fix；104 筆 review 均 `raw_context_rechecked=true`。
- ASR 同音與切片時基仍是精度上限；本表不是人工 confirmed 的替代品。

## span／pin 殘餘

- L15 span：`skip_ok 10 / span_ok 90 / span_bad 3 / unknown 11`；3+11 段全部逐筆裁定見 `liuzutanjing_L15_span_residuals_r5.json`，主要是短 R、交錯宣讀、首次經文 vs COMM 與開場 ASR 洞，未為提高比例改 zero。
- pin：`bleed=3` 全在受保護的 L10 人工 golden，L15 新增 bleed=0；不修改人工值。
