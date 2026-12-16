# v0.3.0 動作空間最佳化

## 把小動作拿掉，小車會怎麼走？

這次拿掉了 ±50 μs 的動作，只留下 ±100 和 ±200 μs。重新[訓練 10,000 步](../../experiments/v0.3.0/EXP006_action_space_optimization/REPORT.md) 後，關掉隨機探索一看，小車又回到了第一版的走法。上軸調整一次就停了，下軸來回擺，兩步一個循環。

翻開 [EXP007 的測試紀錄](../../experiments/v0.3.0/EXP007_greedy_test/REPORT.md)，**整整 100 步，每一步都拿到 −0.02 分。**

當時的規則是做完一個動作，超音波讀值至少要差 0.5 公分，才會把這個變化算進分數。這一輪沒有一步達到門檻，所以每次都只扣了動作本身的 0.02 分。

如果小車每次真的只往前挪一點點，程式會不會都漏算了？這一輪沒有實際量測位移，所以還沒辦法確認，到了[下一版](../v0.4.0/README.md)先讓小車停著，看看超音波讀值自己會跳多少。

[EXP007 測試指令](../../experiments/v0.3.0/EXP007_greedy_test/README.md)

## 動作與狀態

每次只讓一個關節移動，可增加或減少 100、200 μs。從 HOME（1600、1600 μs）出發，每軸只會到達 1400、1500、1600、1700、1800 μs，硬體安全範圍仍為 1350–1850 μs。25 種姿態乘以 8 種動作構成 25 × 8 的 Q-Table，其中 140 組狀態與動作可執行。

程式先排除會跑出合法姿態的動作。每次 HOME 和動作後都會檢查控制器回報的姿態。若回報不在狀態空間內，或與下達的指令不同，程式會停止並嘗試關閉馬達。

## PowerShell 操作

從 TinyGait 根目錄執行。連線測試只詢問控制器狀態。訓練和純策略測試會讓馬達動作，請先完成[實機安全確認](../../README.md#實機安全)，再單獨執行需要的指令。

```powershell
$esp32Host = Read-Host '輸入 ESP32-S3 的主機位址'

# 1. 連線測試
python ./versions/v0.3.0/train.py --host $esp32Host --tcp-port 8765 --mode connect

# 2. 從零開始訓練至 10,000 步
python ./versions/v0.3.0/train.py --host $esp32Host --tcp-port 8765 --mode train --episodes 100 --steps 100 --decay-steps 8000 --safe-range-confirmed --fresh

# 3. 訓練中斷後，接續至累計 10,000 步
python ./versions/v0.3.0/train.py --host $esp32Host --tcp-port 8765 --mode train --episodes 100 --steps 100 --decay-steps 8000 --safe-range-confirmed --resume

# 4. 使用訓練 Checkpoint 進行 100 步純策略測試
$trial = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
python ./versions/v0.3.0/train.py --host $esp32Host --tcp-port 8765 --mode test --episodes 1 --steps 100 --safe-range-confirmed --qtable ./runs/v0.3.0/EXP006/checkpoint.json --csv "./runs/v0.3.0/EXP006/evaluation_$trial.csv"
```

訓練預設寫入 `runs/v0.3.0/EXP006/training.csv` 和同目錄的 `checkpoint.json`，每 10 個累計步保存一次 Checkpoint。新訓練要求路徑未被使用。若用 `--qtable` 和 `--csv` 指定路徑，所有輸出仍須留在本實驗的 `runs` 目錄中。

同一組存檔請一次只交給一個程序。續跑要使用原本配對的兩個檔案，並保留每輪步數和探索率衰減步數。現場會重新 HOME，CSV 仍會接續原本的輪次和步數。若遇到斷電而使 CSV 與 Checkpoint 不一致，程式會在連線前拒絕續跑，應保留兩份原檔供核對。

純策略測試的探索率為 0，程式只讀取 v0.3.0 Checkpoint。最高分平手時仍會隨機挑選。若 OFF 未得到確認，務必依現場狀況手動切斷馬達電源。

## 離線驗證

```powershell
python -B ./versions/v0.3.0/test_train.py -v
python -B ./versions/v0.3.0/train.py --help
```

測試以模擬控制器驗證 25 種姿態的可達性、140 組合法動作、越界處理、保存與輪內續跑、純策略唯讀及異常時的 OFF 行為。
