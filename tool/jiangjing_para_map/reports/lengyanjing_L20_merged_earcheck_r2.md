# 第 20 講人工耳核追加紀錄（r2 驗收）

- 人工耳核：待播放音訊，尚未執行。
- 初裁與 root 覆核：116/116；8 個 replace＝27、38、40、54、65、71、74、108。
- 結構與套用：negative 0、inversion 0、unlinked 0、zero-flag 衝突 0、pid/text 0、非目標變動 0；正式 `115 → 0 → 0`。
- canonical seq_align after：66 段，±0.3s 29、±0.7s 50、median −0.230s、mean −0.269s、min −2.220s、max +1.500s；16 個殘餘均保留。
- 保留殘餘：batch 6（22、33、34、82、88、89）、milli 9（5 zero＋22、33、34、88）、span 依正式 log、pin 依正式 log；均無新增 timing 變更。
- 兩個 ASR 空窗以切片文字定段序，strict/soft/contact 定邊界，未把切片時間戳當 golden。
- reviewed=false、confirmed=true=0。
