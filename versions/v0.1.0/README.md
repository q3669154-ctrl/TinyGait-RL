# v0.1.0 基礎 Q-Learning

原內部 V7.5。訓練可讀取 V7.4 格式的 Checkpoint，本版測試也可讀取該資料。部分原型只保存矩陣，載入時累積步數會從零計算，請勿混用未經核對的存檔。

下列實機範例在專案根目錄以 PowerShell 執行，先將環境變數 `TINYGAIT_HOST` 設為實機位址。操作前請完成[安全確認](../../README.md#實機安全)。

```powershell
python ./versions/v0.1.0/train.py --host $env:TINYGAIT_HOST --mode train --episodes 20 --steps 100 --safe-range-confirmed --fresh
```

續跑時把 `--fresh` 改成 `--resume`，保留原本每輪步數及存檔位置。總目標為輪數乘每輪步數。預設資料保存在 `runs/v0.1.0/`，可用 `--qtable` 及 `--csv` 指定其他路徑，相對路徑以終端目前目錄為基準。若要延續封存實驗，先將成對的 CSV 和 Checkpoint 複製到新執行目錄。

使用封存 Checkpoint 做純策略測試時，測試輸出採用新檔名：

```powershell
python ./versions/v0.1.0/train.py --host $env:TINYGAIT_HOST --mode test --episodes 1 --steps 100 --safe-range-confirmed --qtable ./experiments/v0.1.0/EXP001_baseline/checkpoint.json --csv ./runs/v0.1.0/evaluation_new.csv
```

同一個 Checkpoint 和 CSV 應由單一程序使用。中斷後先核對 CSV 尾端與 Checkpoint，再續跑。
