# 《六祖壇經》L22 人工試聽清單（audio-boundary-review r3）

- 音檔：`2025年11月13日Tai师父讲经·六祖坛经(22).opus`
- 模式：`root_only_recheck_not_independent_reviewer`（使用者禁止 subagent；沒有獨立 reviewer）。
- 初裁：114/114 個可調段；root 高風險覆核：98/98，全部 accept。
- SoT：已套用；第 2、3 次皆 0 段變更，SHA 與 sandbox byte-identical。
- `reviewed=false` 保持不變；agent 未代勾 confirmed/reviewed。

## 最高優先

- **[17] conf=0.60**：ASR 洞與切片時基不確定性；保留低信心。start=121.449。前段尾=敵(彼)@117.650、我@117.650–117.940（二宗主雖亡彼我）；主dump洞117.945→122.790（4.845s），volumedetect mean −22.4dB／max −0.5dB，非全靜音；切片110–140、118–148、114–128、120–132只取文字，共同確認洞後進入「對…已經是南頓北漸…」，own_first=對@123.090，後主dump我/對/話/說/我把就是已經是南@126.970、敦(頓)@127.130、北@127.370、賤(漸)@127.490，已進入本段南北分化後的白話語義；COMM白話開頭=對@123.090，與[16]經文首次宣讀分列；洞內strict最後實停=119.786917–121.854208（2.067292s），soft=119.780229–122.063542，採strict依≥1.5s係數0.804取121.449020→121.449；淘汰=117.925625–118.425750與118.532938–119.574333是洞內較早停，123.867604–124.944042已在本段對…說之後；R所有權=[16]經文短讀止於彼我，本段從對／南頓北漸白話起並攜帶後到而徒侶競起愛憎；舊值差=121.724→121.449（−0.275）；限制=ASR洞＋未印出對引子＋切片跨窗時基漂移，conf=0.60，列最高優先耳核與高風險覆核。
- **[22] conf=0.70**：唯一 span_bad；短讀／半讀與 ASR 覆蓋不足，需人耳確認。 start=248.830。
- **[119] conf=0.70**：3.455 秒 ASR 洞；切片只補文字，需人耳確認師曰與後段分界。 start=1953.291。

## ASR 洞與切片證據

- [17]：117.945–122.790（4.845s）；多窗只補文字，採主 dump＋實體停頓，conf=0.60。
- [119]：1950.225–1953.680（3.455s）；1948–1960／1950–1962 雙窗恢復文字順序，conf=0.70。
- [96]：1532–1542／1534–1544 雙窗確認「這個常・諸二乘人」所有權，切片時間戳不用於定界。
- [121]：1962–1976／1966–1978 雙窗確認「行禮之後・徹禮謝而退」順序。

## 超過 2 秒的改動（逐一耳核）

| 段 | 舊 start | 新 start | Δ秒 | conf |
|---:|---:|---:|---:|---:|
| 18 | 165.626 | 168.320 | +2.694 | 0.80 |
| 27 | 339.562 | 341.858 | +2.296 | 0.80 |
| 28 | 342.055 | 346.519 | +4.464 | 0.85 |
| 29 | 342.679 | 366.332 | +23.653 | 0.75 |
| 30 | 364.205 | 372.568 | +8.363 | 0.75 |
| 33 | 398.639 | 401.831 | +3.192 | 0.75 |
| 38 | 448.848 | 451.800 | +2.952 | 0.80 |
| 41 | 496.605 | 499.971 | +3.366 | 0.80 |
| 42 | 502.361 | 506.220 | +3.859 | 0.80 |
| 45 | 564.542 | 560.690 | -3.852 | 0.75 |
| 50 | 620.677 | 624.011 | +3.334 | 0.80 |
| 59 | 711.752 | 714.030 | +2.278 | 0.90 |
| 60 | 733.601 | 736.762 | +3.161 | 0.90 |
| 63 | 807.925 | 811.661 | +3.736 | 0.85 |
| 66 | 867.757 | 870.635 | +2.878 | 0.80 |
| 68 | 915.357 | 911.107 | -4.250 | 0.75 |
| 69 | 934.662 | 942.390 | +7.728 | 0.70 |
| 75 | 1079.149 | 1057.530 | -21.619 | 0.90 |
| 79 | 1171.555 | 1178.330 | +6.775 | 0.90 |
| 83 | 1255.047 | 1261.451 | +6.404 | 0.90 |
| 84 | 1272.087 | 1275.195 | +3.108 | 0.90 |
| 85 | 1277.935 | 1281.260 | +3.325 | 0.85 |
| 87 | 1306.165 | 1311.490 | +5.325 | 0.90 |
| 92 | 1430.420 | 1446.148 | +15.728 | 0.85 |
| 93 | 1446.086 | 1470.604 | +24.518 | 0.80 |
| 95 | 1490.757 | 1519.143 | +28.386 | 0.85 |
| 98 | 1578.700 | 1581.060 | +2.360 | 0.85 |
| 100 | 1653.653 | 1657.680 | +4.027 | 0.80 |
| 101 | 1670.650 | 1673.470 | +2.820 | 0.75 |
| 102 | 1731.050 | 1683.940 | -47.110 | 0.85 |
| 103 | 1732.006 | 1705.501 | -26.505 | 0.80 |
| 107 | 1812.094 | 1815.010 | +2.916 | 0.85 |
| 108 | 1815.366 | 1817.680 | +2.314 | 0.85 |
| 109 | 1824.038 | 1821.330 | -2.708 | 0.85 |

## span 殘餘逐段裁定

L22 span：92/124 → 105/124（ok／skip）。以下 19 筆全部保留時間並列耳核；unknown 不是自動正確。

| 段 | verdict | 處置 |
|---:|---|---|
| 16 | unknown | unknown_ASR_limited_not_timing_defect |
| 18 | unknown | unknown_ASR_limited_not_timing_defect |
| 22 | span_bad | span_bad_explained_half_read_and_ASR_coverage_not_misalignment |
| 27 | unknown | unknown_ASR_limited_not_timing_defect |
| 28 | unknown | unknown_ASR_limited_not_timing_defect |
| 29 | unknown | unknown_ASR_limited_not_timing_defect |
| 31 | unknown | unknown_ASR_limited_not_timing_defect |
| 33 | unknown | unknown_ASR_limited_not_timing_defect |
| 34 | unknown | unknown_ASR_limited_not_timing_defect |
| 37 | unknown | unknown_ASR_limited_not_timing_defect |
| 39 | unknown | unknown_ASR_limited_not_timing_defect |
| 41 | unknown | unknown_ASR_limited_not_timing_defect |
| 45 | unknown | unknown_ASR_limited_not_timing_defect |
| 47 | unknown | unknown_ASR_limited_not_timing_defect |
| 49 | unknown | unknown_ASR_limited_not_timing_defect |
| 70 | unknown | unknown_ASR_limited_not_timing_defect |
| 107 | unknown | unknown_ASR_limited_not_timing_defect |
| 120 | unknown | unknown_ASR_limited_not_timing_defect |
| 121 | unknown | unknown_ASR_limited_not_timing_defect |

## metric／batch 殘餘

| 段 | 類型 | 裁定 |
|---:|---|---|
| 59 | metric d=1.28 | metric_false_hit_previous_sutra |
| 67 | metric d=-1.06 | intentional_pause_and_metric_second_char |
| 68 | metric d=-5.87 | metric_false_hit_second_restatement |
| 71 | metric d=1.34 | metric_false_hit_previous_paragraph |
| 72 | metric d=-1.7 | intentional_unprinted_lead_in |
| 89 | metric d=-1.44 | intentional_unprinted_lead_in |
| 93 | metric d=-0.94 | intentional_unprinted_pronoun_lead_in |
| 100 | metric d=-1.23 | intentional_unprinted_demonstrative_lead_in |
| 122 | metric d=-1.21 | intentional_long_physical_pause |
| 99 | fuzzy-early? -17.88s | false_fuzzy_match_inside_same_paragraph |

## zero／保護／結構

- zero↔READ 翻轉：0；[0]–[9] confirmed head-zero 未動。
- confirmed=true 與 reviewed 未改；114 個 confirmed:false 由 refiner 缺省化，未新增或移除任何 true。
- 非目標講次 canonical JSON 完全相同；pid／text／audio／duration 未改。
- L22 structural defects=0、new_defects=0；末 READ end=duration。
- L22 pin bleed 0→0；全系列 bleed 1→1（其他講次既有）。

## 後續

- 詳細逐段證據：`liuzutanjing_L22_adjudication_r3.json`。
- 逐筆覆核：`liuzutanjing_L22_review_r3.json`。
- 殘餘裁定：`liuzutanjing_L22_metric_batch_rulings_r3.json`、`liuzutanjing_L22_span_pin_rulings_r3.json`。
- ebook 重建延後至全部目標講次完成；reviewed=false 時不注入新講次是正常閘門。
