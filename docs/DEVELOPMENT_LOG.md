# 開發紀錄

- v0.4.0 的 EXP008 封存了 200 筆有效靜止測距和 60 個完整循環動作，並記錄 STOPPED 初始化失敗及修正。EXP009 已準備 0.1 cm 門檻的訓練程式，實機待執行。[EXP008 報告](../experiments/v0.4.0/EXP008_sensor_baseline/REPORT.md)

- V1–V7.4 歸為原型。V7.3 探索多種動作幅度，V7.4 的資料格式包含累積步數及 Checkpoint。
- V7.5 歸為 v0.1.0。程式使用 TCP 讀取及核對控制器回覆，結束時保存訓練進度並確認 OFF。舊紀錄提及第 1,124 步測距及 OFF 逾時，缺少通訊原始日誌供重核。
- v0.1.0 保存 2,000 步基礎訓練、一筆中止與一筆完整的純策略測試，並依 Checkpoint 重算合法 Q 值分布與循環。
- V7.6 歸為 v0.2.0。從獨立 Q-Table 啟動，延長探索排程並記錄造訪、更新及短週期診斷。[EXP004](../experiments/v0.2.0/EXP004_extended_exploration/REPORT.md) 已完成 10,000 步並封存。
- [EXP005](../experiments/v0.2.0/EXP005_greedy_test/REPORT.md) 已完成一輪 100 步純策略測試。第 5–100 步重複 32 次三步循環，Checkpoint 的 SHA-256 前後一致。v0.2.0 的研究階段已完成。
- [EXP006](../experiments/v0.3.0/EXP006_action_space_optimization/REPORT.md) 已完成 10,000 步，累積獎勵為 −3.476，140 組合法狀態與動作全數造訪。報告保留十筆操作者紀錄，包括人工復位、暫停及輪胎異常。後期仍觀察到短週期。
- [EXP007](../experiments/v0.3.0/EXP007_greedy_test/REPORT.md) 完成一輪 100 步，觀察到 49 次雙步循環，尚缺獨立位移量測。
- Checkpoint 採暫存檔替換，CSV 逐筆寫入。突然中斷可能讓兩者尾端不一致，續跑前應核對。重新 HOME 後，機器人的物理狀態可能和中斷位置不同。
- 原型程式供研究回顧。有些程式需另裝 pySerial，硬體條件與新版 CLI 也不同。早期資料檔名依原樣保存。
