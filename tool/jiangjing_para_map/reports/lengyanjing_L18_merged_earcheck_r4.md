# 第 18 講人工耳核追加紀錄（r3／r4 驗收）

- 人工耳核：待播放音訊，尚未執行。
- 初裁與 root 覆核：122/122；r2 有 i120/i121 strict 替換，r3 再以 raw ownership 修 i93＝1310.560。
- 結構與套用：negative 0、inversion 0、unlinked 0、zero-flag 衝突 0、pid/text 0、非目標變動 0；正式 `37 → 0 → 0`。
- canonical seq_align after：74 段，±0.3s 41、±0.7s 62、median −0.120s、mean −0.075s、min −2.080s、max +2.940s；12 個殘餘均保留。
- 保留殘餘：batch 1（i105 impossible rate）、milli 9（8 zero＋i105）、span 8（i45 span_bad＋7 unknown）、pin 依正式 log；均無新增 timing 變更。
- i105 段文字長但音檔只有短促宣讀，impossible rate 由文字與實際口述內容密度差異造成，非擴張到鄰段。
- L17 i68 r3 修正已先落入 baseline，L18 正式套用後非目標講次保持不變；reviewed=false、confirmed=true=0。
