# 版本紀錄

## [v1.0.0｜第一代獨立電子寵物](experiments/v1.0.0/README.md)

沿用 EXP025C 完成獨立供電與戶外測試。原場地五輪平均每分鐘前進約 17.8 公分，換到泥地和木椅後十輪淨位移都是 0 公分。長時間穩定性及續航尚未驗證。

## v0.9.0

加入喚醒後待機、摸頭閃燈和雙軸搖尾巴。輕點出發，雙擊休眠，三擊重啟後休眠。

## v0.8.0

加上觸控喚醒和深度休眠，測距間隔調整為 150 毫秒。

## v0.7.0

將第 9,884 步的行走策略放進 ESP32-S3，離開電腦後也能自主選動作。

## v0.6.0

封存 [EXP014 原速耗時分析](experiments/v0.6.0/EXP014_motion_timing/REPORT.md)。新增逐步計時工具與離線測試。保留三輪完整測試與一次中止紀錄，作為原速基準。

整理 [EXP015 加速測試](experiments/v0.6.0/EXP015_motion_speed/REPORT.md) 的 69 筆試次與 11 輪完整資料。恢復舊版分段計時，暫用 15／250／50 毫秒。回刷後四輪完整測試共前進約 75 公分，仍有測距失敗與單軸停動問題。

## v0.5.0（本階段研究完成）

完成 [EXP013 無砂紙測試](experiments/v0.5.0/EXP013_without_sandpaper/REPORT.md)，封存八輪完整測試和六次中止紀錄。補充 EXP010～EXP013 的量法，每輪用當下位置當作 0 公分，前方空間足夠時接著跑。

新增[地面測試程式](versions/v0.5.0/README.md)與 [EXP012 報告](experiments/v0.5.0/EXP012_surface_generalization/REPORT.md)。沿用 EXP011 的第 9,884 步策略，沒有重訓。兩種地面各完成四輪，另保留五次中斷的[試跑紀錄](experiments/v0.5.0/EXP012_surface_generalization/INDEX.md)。

## v0.4.0（本階段研究完成）

[EXP008](experiments/v0.4.0/EXP008_sensor_baseline/REPORT.md) 已封存靜止基線及固定循環。診斷在同一條 TCP 連線先確認 RESET，再查詢姿態和距離。[EXP009](experiments/v0.4.0/EXP009_reward_optimization/REPORT.md) 完成 MG996R 硬體升級，封存 0.1 cm 門檻的 10,000 步訓練、圖表及現場事件。[EXP010](experiments/v0.4.0/EXP010_greedy_test/REPORT.md) 已完成五輪實機純策略測試，封存 500 步資料和現場紀錄。

[EXP011](experiments/v0.4.0/EXP011_recovered_policy/REPORT.md) 從訓練紀錄重建第 9,884 步的評分表。五輪測試中，小車都用兩軸交替的四步循環前進，每 100 步尺量約 23～24 公分。另補上[腳位對照圖](hardware/pinout.svg)。

## v0.3.0（本階段研究完成）

[EXP006](experiments/v0.3.0/EXP006_action_space_optimization/REPORT.md) 移除 ±50 μs 動作，採用 25 × 8 的獨立 Q-Table，共 140 組合法狀態與動作。每次 HOME 和動作後驗證控制器回報的姿態，異常時停止並嘗試關閉馬達。保留原有獎勵、探索率排程及硬體安全範圍。已完成 10,000 步實機訓練並封存。[EXP007](experiments/v0.3.0/EXP007_greedy_test/REPORT.md) 完成一輪 100 步純策略測試並封存。

## v0.2.0（原 V7.6，本階段研究完成）

與 v0.1.0 相比，探索率改為按累計步數線性衰減，預設在 8,000 步降至 0.1。採用獨立的 7.6 Checkpoint 格式，記錄動作造訪及有效更新次數，並在 CSV 加入累計步數、探索標記與閉合循環診斷。EXP004 專用程式按 Checkpoint 的步數接續輪內未完成的步驟。

[EXP004](experiments/v0.2.0/EXP004_extended_exploration/REPORT.md) 已完成 10,000 步並封存資料。[EXP005](experiments/v0.2.0/EXP005_greedy_test/REPORT.md) 已完成一輪 100 步的純策略測試，並封存原始 CSV。測試觀察到三步循環，持續向前爬行及雙軸協同仍待驗證。

## v0.1.0（原 V7.5）

以表格式 Q-Learning 建立基線，探索率按輪調整。沿用 V7.4 的存檔格式，支援中斷保存與 OFF 回應確認。涵蓋 EXP001 基礎訓練、EXP002 純策略測試及 EXP003 Q-Table 診斷。

## Prototype（原 V1–V7.4）

保存找到的歷史程式與早期資料。V1–V7.4 為開發階段的名稱，現有檔案無法重建每次內部修訂。

軟體版本採 Major、Minor、Patch，分別記錄重大架構或相容性變更、重要功能及修復。研究實驗使用獨立 EXP 編號，調整步數或研究參數可在實驗紀錄保留。硬體版本另記，現有資料未提供編號。
