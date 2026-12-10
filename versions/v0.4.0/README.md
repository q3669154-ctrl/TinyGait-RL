# v0.4.0 獎勵機制研究

第一步是 [EXP008 感測器基準測試](../../experiments/v0.4.0/EXP008_sensor_baseline/README.md)。先量測靜止時的超音波變動，以及相同地點在不同姿態下的讀值差，再把固定動作序列的原始測距代入不同獎勵門檻。

`sensor_diagnostic.py` 沿用 v0.3.0 的 TCP 控制、25 種姿態、8 種合法動作和 1350–1850 μs 安全範圍。靜止模式只讀取姿態與距離。姿態和循環模式需要先確認現場安全範圍，發生異常會停下並嘗試確認 OFF。工具不載入或更新 Q-Table。

[EXP008 報告](../../experiments/v0.4.0/EXP008_sensor_baseline/REPORT.md)已封存靜止及完整循環試次。下一步 [EXP009](../../experiments/v0.4.0/EXP009_reward_optimization/README.md)將採用 0.1 cm 作為訓練門檻，尚未開始實機訓練。v0.4.0 使用獨立的 Checkpoint 與輸出目錄。

```powershell
python -B ./versions/v0.4.0/test_sensor_diagnostic.py -v
python -B ./versions/v0.4.0/sensor_diagnostic.py --help
```

## EXP009 PowerShell 操作

從 TinyGait 根目錄執行。先測連線，再按需執行一項指令。訓練和純策略測試會驅動馬達，請在現場完成安全確認。中斷後以同一組 CSV 與 Checkpoint 續跑。

```powershell
$esp32Ip = Read-Host '輸入 ESP32-S3 的 IPv4 位址'
python ./versions/v0.4.0/train.py --host $esp32Ip --tcp-port 8765 --mode connect
python ./versions/v0.4.0/train.py --host $esp32Ip --tcp-port 8765 --mode train --episodes 100 --steps 100 --decay-steps 8000 --safe-range-confirmed --fresh
python ./versions/v0.4.0/train.py --host $esp32Ip --tcp-port 8765 --mode train --episodes 100 --steps 100 --decay-steps 8000 --safe-range-confirmed --resume
$trial = [guid]::NewGuid().ToString('N')
python ./versions/v0.4.0/train.py --host $esp32Ip --tcp-port 8765 --mode test --episodes 1 --steps 100 --safe-range-confirmed --qtable ./runs/v0.4.0/EXP009/checkpoint.json --csv "./runs/v0.4.0/EXP009/evaluation_$trial.csv"
```
