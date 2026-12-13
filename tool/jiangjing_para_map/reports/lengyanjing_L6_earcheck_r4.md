# 《楞嚴經》L6 r4 人工試聽與殘餘清單

## 狀態與量化結果

- L6[6]–[129] 共 **124/124 個可調段**完成全講 68 個重疊切片時基複核、逐段裁決、root 自我覆核與後半[68]–[129] 62 段補強；[0]–[5] confirmed zero 未動。
- **只有 [67] start 改變**：788.392 → **787.580**。其餘 123 個 start 保留，124 行皆更新證據 metadata。
- 正式套用第 1 次 124 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`3c846d240bb2556dd05ac08d518b0eb5559fb7a8bc2eff5020a887ecef4451d8`，與 sandbox byte-identical。
- `lead=clip_own_first−start`：晚切 <−0.3s **1 段 → 0 段**；lead 中位數 **+0.4075s**。實體停頓支持 108 → 107，減少的一段正是 [67]：舊值雖在停頓內，卻吞了段首「那」，不能為支持率保留錯誤內容邊界。
- 鏈、單調、負長度、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過；沒有短胖 span。**L6 reviewed=false 未代勾**，這是 agent 候選。

## 最高優先試聽

- **[67] 787.580（interp）**：前段結論「這說明心在外也是錯誤的」末啊 @787.51，本段「那麼再看下一段」自那 @787.65。strict 787.766–789.056 在「那」之後，舊 788.392 吞完整段首；改取「啊／那」接觸估計。
- **32 個 local-offset 段**：舊內容所有權可沿用，但主 dump 對應字未能逐字映射到切片，已降 `method=interp`／conf≤0.8；請依裁決表逐段複查，不把 lead 中位正數當人工正確率。
- **[53] 538.893（conf 0.7）**：主 dump 漏掉「那麼這裡阿難說心在外」段頭，切片恢復文字；現值取合併 strict 實停中點，屬本講較弱證據。

## 工具殘餘裁定

- `span_audit`：114 span_ok、6 skip_ok、**2 span_bad、8 unknown**。
  - [14] span_bad：主 dump 把「下一句」誤成「操你媽」；84–92 與 86–94 兩切片均恢復「下一句」，保留長實停 86.905，不能依主 dump 改 zero。
  - [53] span_bad：主 dump `t_head=543.05` 已到後面「佛駁斥」，切片證明本段導言早在 539.67；現值 538.893 不後移。
  - unknown [17][24][41][48][62][76][88][110]：短導言、同音經句或長洞；r3 原音切片與本輪全講切片所有權一致，無需為指標改時間。
- `milli_audit`：鏈破口 0；5 個 READ no-evidence（[14][17][24][58][62]）全為「下一句／下一段」短導言，已逐段證明 READ，未 auto-fix。
- **batch [89] auto-fix 1225.6 不採用**：主 dump 把我放早；兩個切片與重映射均顯示本段「我現在」約 1225.99，原 1225.76 在前段「如是思惟」之後且未切字。`pin_check` 唯一 bleed 也是同一主 dump 假象。
- metric 晚切 [72][102][109]：clip lead 分別 **−0.039／0.000／+0.243s**，均非真晚切；t_first 命中較早重文／前段內容，不據此改值。
- `pin_check`（L6 單講、主 dump）：verbatim-verifiable 34、pinned 2、lead-in 31、bleed 1（即上述 [89]）；其餘 lead-in 是停頓轉場設計，不作正確率。
- 重疊報告有 19 組個別字時間離群 >0.3s，沒有共同文字不足組；合成 END 一律不作 contact 真值。

## 證據文件

- `lengyanjing_L6_adjudication_r4.json`：124 段正式裁決表。
- `lengyanjing_L6_review_r4.json`：124 筆 root 自我覆核，**不是獨立 reviewer**。
- `lengyanjing_L6_second_half_audit_r4.json`：後半 62 段三欄補強。
- `lengyanjing_L6_structural_r4.json`、`lengyanjing_L6_sandbox_r4.json`：保護與冪等驗收。
- `span_audit_lengyanjing_L6_r4.json`、`lengyanjing_L6_milli_r4.json`、`lengyanjing_L6_batch_r4.json`、`lengyanjing_L6_metric_r4.json`、`lengyanjing_L6_pin_only_r4.log`。
