# 研究路線圖

## 已完成

v0.2.0 已完成 EXP004 的 10,000 步訓練與 EXP005 的單輪純策略測試。EXP005 觀察到下軸的三步循環，仍需獨立量測來驗證持續推進。[EXP005 報告](../experiments/v0.2.0/EXP005_greedy_test/REPORT.md)

## v0.3.0／EXP006 動作空間最佳化

1. 移除 ±50 μs 動作，保留兩軸的 ±100 和 ±200 μs，共 8 種動作。
2. 暫時維持獎勵設定、學習率 0.1、折扣因子 0.95、硬體和安全活動範圍。
3. 使用獨立 Q-Table，從零開始訓練。
4. 固定起點、地面及供電，以尺或影片量測實際位移和耗時。比較移除小幅動作後的推進、週期與雙軸配合情形。

[EXP006](../experiments/v0.3.0/EXP006_action_space_optimization/REPORT.md) 已完成 10,000 步並封存。累積獎勵高於 EXP004，但訓練後期仍有短循環。

## v0.3.0／EXP007 純策略測試

[EXP007](../experiments/v0.3.0/EXP007_greedy_test/REPORT.md) 已完成一輪，仍有短循環。[EXP008](../experiments/v0.4.0/EXP008_sensor_baseline/REPORT.md) 已建立靜止基線並離線比較固定循環的獎勵。

## v0.4.0／硬體升級與步態驗證

[EXP009](../experiments/v0.4.0/EXP009_reward_optimization/REPORT.md) 已完成 MG996R 升級與訓練。[EXP010](../experiments/v0.4.0/EXP010_greedy_test/REPORT.md) 已完成五輪純策略測試。後續可用固定鏡頭及量尺檢驗姿態與測距跳變的關係。

## [EXP011 歷史策略測試](../experiments/v0.4.0/EXP011_recovered_policy/README.md)（已完成）

第 9,884 步的策略會讓兩軸輪流動。這個步數是在檢視訓練紀錄後選出的。關掉隨機探索後，[五輪測試](../experiments/v0.4.0/EXP011_recovered_policy/REPORT.md) 每輪都跑了 100 步，尺量約前進 23～24 公分。

## v0.5.0／地面測試（已完成）

[EXP012](../experiments/v0.5.0/EXP012_surface_generalization/REPORT.md) 已完成。每 100 步在墊子上前進約 24～25 公分，在這片磁磚上四輪都量到 0 公分。

[EXP013](../experiments/v0.5.0/EXP013_without_sandpaper/REPORT.md) 已完成。拆掉砂紙後，磁磚上有尺量的三輪都能前進。B4 看到輪子到縫時原地打滑，這次先記下這個限制，不另排跨縫實驗。測距跳變與通訊延遲的原因仍待釐清。

## 後續方向

- 已整理 [V6 韌體](../firmware/README.md)及[機體照片](../README.md#硬體)。後續補齊實際供電規格與開發板型號。
- 比較 SG90 和 MG90S，重新校正安全活動範圍，並評估機體重量與馬達負載。
- 評估其他地面和負載。等基線與獨立量測建立後，再評估 DQN 與 MuJoCo 模擬到實機的可行性。
