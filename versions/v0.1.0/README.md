# v0.1.0 基礎 Q-Learning

## 小車會自己找到往前爬的辦法嗎？

一開始先規範機械臂能做哪些動作，接著就讓它自己放膽嘗試。

[EXP001](../../experiments/v0.1.0/EXP001_baseline/REPORT.md) 練了 2,000 步後關掉隨機探索做兩輪[實機測試](../../experiments/v0.1.0/EXP002_greedy_test/REPORT.md)，發現其中一輪中途停了下來。跑完 100 步的那輪，從第 5 步開始，上軸就固定住了，下軸一來一回，整整重複了 48 次。

翻開[動作評分表](../../experiments/v0.1.0/EXP003_qtable_analysis/REPORT.md)，才看懂它為什麼一直來回嚕。下軸擺過去之後，分數最高的動作剛好又把它帶回來。

會不會是 2,000 步還不夠，很多動作都沒試到？[下一版](../v0.2.0/README.md) 就讓它多練一點，順便記下每個動作試了幾次。

## 存檔與操作說明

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
