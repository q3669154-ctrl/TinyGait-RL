# EXP005 純策略測試

已完成一輪 100 步測試。結果見 [EXP005 報告](REPORT.md)和[封存 CSV](evaluation.csv)。以下指令可用 EXP004 的 10,000 步 Checkpoint 重跑測試。v0.2.0 的 `--mode test` 設定探索率為 0，且不更新或寫回 Q-Table。最佳 Q 值平手時仍會隨機選擇。

## 執行前

使用已校正的硬體、固定地面及起點，準備電量充足的電池。清空實驗區域並全程監督。確認控制器位址、TCP 連接埠、關節安全範圍及手動斷電方式，參考[實機安全](../../../README.md#實機安全)。

## PowerShell 指令

從 TinyGait 根目錄執行。下列指令會啟動實機動作，完成上述安全確認後才執行。每次執行為一個獨立試次，最多 100 步。重複試次前先讓機體回到同一物理起點，並記錄初始條件。

```powershell
$esp32Host = Read-Host '輸入 ESP32-S3 的主機位址'
$checkpoint = './experiments/v0.2.0/EXP004_extended_exploration/checkpoint.json'
$trialId = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$output = "./runs/v0.2.0/EXP005/evaluation_$trialId.csv"

if ([string]::IsNullOrWhiteSpace($esp32Host)) { throw '請輸入主機位址' }
if (-not (Test-Path -LiteralPath $checkpoint -PathType Leaf)) { throw '找不到 EXP004 Checkpoint' }

python ./versions/v0.2.0/train.py --host $esp32Host --tcp-port 8765 --mode test --episodes 1 --steps 100 --safe-range-confirmed --qtable $checkpoint --csv $output
```

CSV 寫入 `runs/v0.2.0/EXP005/`。測試中若出現無效測距、過度靠近目標或通訊異常，請記錄中止原因與已完成步數。用尺與影片記錄實際起點、終點、耗時及干預，重點比較淨推進、速度、週期和供電是否一致。確認資料後再整理到此目錄。
