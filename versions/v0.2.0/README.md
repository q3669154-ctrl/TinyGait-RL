# v0.2.0 延長探索

原內部 V7.6，使用獨立 Checkpoint，要求版本欄位為 `7.6`，並含 `visits`、`updates` 和 `decay_steps`。v0.1.0 的存檔無法用於本版。載入或續跑前確認 CSV 與 Checkpoint 來自同一次訓練。

下列實機範例在專案根目錄以 PowerShell 執行，先將環境變數 `TINYGAIT_HOST` 設為實機位址。操作前請完成[安全確認](../../README.md#實機安全)。EXP004 已完成並封存。以下訓練範例適用於新的獨立執行。若要測試已學得的策略，請參考 [EXP005 純策略測試](../../experiments/v0.2.0/EXP005_greedy_test/README.md)。

```powershell
python ./versions/v0.2.0/train.py --host $env:TINYGAIT_HOST --mode train --episodes 20 --steps 100 --decay-steps 8000 --safe-range-confirmed --fresh
```

續跑時改用 `--resume`，保留每輪步數、衰減步數與檔案路徑。輪數 20、50、100 分別對應累積 2,000、5,000、10,000 步。各階段完成後，待程式退出再成對備份至 `step_02000/`、`step_05000/`、`step_10000/`。目前預設路徑為 `runs/v0.2.0/`，測試預設寫入 `evaluation.csv`，每次重測請用 `--csv` 指定未使用的檔名。明確指定的相對路徑以終端目前目錄為基準。

同一個 Checkpoint 和 CSV 應由單一程序使用。中斷後先核對 CSV 尾端與 Checkpoint，再續跑。[EXP004 實驗報告](../../experiments/v0.2.0/EXP004_extended_exploration/REPORT.md)
