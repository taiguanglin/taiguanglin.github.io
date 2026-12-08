# 第 19 講人工耳核追加紀錄（r4 驗收）

- 人工耳核：待播放音訊，尚未執行。
- 初裁與 root 覆核：115/115；7 個實停 replace 後，canonical metric 再修 i85＝1468.440，共 8 個時間替換。
- 結構與套用：negative 0、inversion 0、unlinked 0、zero-flag 衝突 0、pid/text 0、非目標變動 0；正式 `115 → 0 → 0`。
- canonical seq_align after：69 段，±0.3s 23、±0.7s 55、median −0.350s、mean −0.369s、min −3.830s、max +1.040s；14 個殘餘均保留。
- 保留殘餘：batch 4（28、38、52、57）、milli 9（8 zero＋i52 impossible rate）、span 16（i91 span_bad＋15 unknown）、pin 依正式 log；均無新增 timing 變更。
- i52 的長印字經文與短促首讀形成 impossible rate，屬半讀／文字密度差，未擴張到 i53。
- i114 下一科 zero 以 duration 1925.055 為鏈錨，第二、三次 apply 均 0 段變更；reviewed=false、confirmed=true=0。
