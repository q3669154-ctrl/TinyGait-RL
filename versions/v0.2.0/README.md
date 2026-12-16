# v0.2.0 延長探索（本階段研究完成）

## 多練幾千步，會走得不一樣嗎？

上一版的小車兩步就回到原來的姿態。這次把訓練從 2,000 步拉長到 [10,000 步](../../experiments/v0.2.0/EXP004_extended_exploration/REPORT.md)，讓它有更多機會試試不同的動作組合。

測試下來還真的換了個走法，只是兩步變成了三步。[EXP005](../../experiments/v0.2.0/EXP005_greedy_test/REPORT.md) 從第 5 步開始，上軸固定不動，下軸先加 100 μs，再分兩次各減 50 μs，剛好回到原位。剩下這 96 步，它就這樣重複了 32 次。

這一輪 100 步裡，有 67 步只動了 50 μs。既然小車這麼常選小動作，[下一版](../v0.3.0/README.md) 乾脆把 ±50 μs 這個選項拿掉。

## 存檔與操作說明

原內部 V7.6，使用獨立 Checkpoint，要求版本欄位為 `7.6`，並含 `visits`、`updates` 和 `decay_steps`。v0.1.0 的存檔無法用於本版。載入或續跑前確認 CSV 與 Checkpoint 來自同一次訓練。

下列實機範例在專案根目錄以 PowerShell 執行，先將環境變數 `TINYGAIT_HOST` 設為實機位址。操作前請完成[安全確認](../../README.md#實機安全)。EXP004 的 10,000 步訓練與 EXP005 的一輪純策略測試均已封存。[EXP005 報告](../../experiments/v0.2.0/EXP005_greedy_test/REPORT.md)記錄了三步循環及量測限制，重跑方式見[測試指令](../../experiments/v0.2.0/EXP005_greedy_test/README.md)。以下訓練範例適用於新的獨立執行。

```powershell
python ./versions/v0.2.0/train.py --host $env:TINYGAIT_HOST --mode train --episodes 20 --steps 100 --decay-steps 8000 --safe-range-confirmed --fresh
```

續跑時改用 `--resume`，保留每輪步數、衰減步數與檔案路徑。輪數 20、50、100 分別對應累積 2,000、5,000、10,000 步。各階段完成後，待程式退出再成對備份至 `step_02000/`、`step_05000/`、`step_10000/`。目前預設路徑為 `runs/v0.2.0/`，測試預設寫入 `evaluation.csv`，每次重測請用 `--csv` 指定未使用的檔名。明確指定的相對路徑以終端目前目錄為基準。

同一個 Checkpoint 和 CSV 應由單一程序使用。中斷後先核對 CSV 尾端與 Checkpoint，再續跑。[EXP004 實驗報告](../../experiments/v0.2.0/EXP004_extended_exploration/REPORT.md)
