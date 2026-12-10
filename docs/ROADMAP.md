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

[EXP007](../experiments/v0.3.0/EXP007_greedy_test/REPORT.md) 已完成一輪，仍有短循環。[EXP008](../experiments/v0.4.0/EXP008_sensor_baseline/REPORT.md) 已建立靜止基線並離線比較固定循環的獎勵。下一步 [EXP009](../experiments/v0.4.0/EXP009_reward_optimization/README.md) 從零訓練，以 0.1 cm 進行比較。多距離校正、受控姿態干擾和獨立位移量測仍待完成。

## 後續方向

- 補齊可公開的 V6 韌體、接線圖、硬體版本資料與機體照片。
- 比較 SG90 和 MG90S，重新校正安全活動範圍，並評估機體重量與馬達負載。
- 比較不同地面和負載。等基線與獨立量測建立後，再評估 DQN 與 MuJoCo 模擬到實機的可行性。
