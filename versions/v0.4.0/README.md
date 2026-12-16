# v0.4.0 獎勵機制研究

## 小車明明有動，為什麼每一步拿到的分數都差不多？

前幾次訓練，小車常常來回嚕，每動一下就拿到 −0.02 分。當時的規則是前後兩次測距至少要差 0.5 公分，才會把距離變化算進分數。如果小車每次只往前挪一點點，程式可能就漏算了。

所以在 [EXP008](../../experiments/v0.4.0/EXP008_sensor_baseline/REPORT.md)時先讓小車停著，看看超音波讀值自己會跳多少。接著讓手臂反覆推拉，把同一批讀值拿來試算幾種門檻，最後決定先試試看 0.1 公分。

到了 [EXP009](../../experiments/v0.4.0/EXP009_reward_optimization/REPORT.md)，我開始懷疑原本的 SG90 推力不太夠，就換上 MG996R，還把之前剩下的支架拿來當下半截手臂。這次用新門檻從頭訓練了 10,000 步。

這次同時換了馬達和調整獎勵門檻，所以還沒辦法確定哪一項對爬行能力的改善影響比較大。

## 訓練到最後，反而走得比較短？

關掉隨機探索後，小車只剩上軸來回擺。可是訓練時，明明看過兩軸輪流動。把紀錄倒回去看，才發現最後 116 步裡小車選動作的順序變了。

| 拿哪一步的評分表來測？ | 小車怎麼動？ | 100 步走了多遠？ |
| --- | --- | --- |
| [EXP010 訓練結束時的第 10,000 步](../../experiments/v0.4.0/EXP010_greedy_test/REPORT.md) | 起步後只擺上軸 | 第 3～5 輪量到約 17、18、17 公分，前兩輪沒用尺量 |
| [EXP011 從紀錄重建的第 9,884 步](../../experiments/v0.4.0/EXP011_recovered_policy/REPORT.md) | 兩軸輪流動，四步一輪 | 五輪都在約 23～24 公分 |

這次是看過訓練紀錄後，才挑出第 9,884 步來試。它在這幾輪確實走得比較遠，至於整段訓練裡還有沒有更好的走法，就要再測了。

## 程式怎麼用？

[EXP010 操作說明](../../experiments/v0.4.0/EXP010_greedy_test/README.md) 和 [EXP011 操作說明](../../experiments/v0.4.0/EXP011_recovered_policy/README.md) 各有自己的測試入口。兩邊都會核對存檔，分開保存每輪的結果。測試時指令會到 1800 μs。

感測器工具 `sensor_diagnostic.py` 沿用 v0.3.0 的 TCP 通訊、25 種姿態、8 種動作和 1350～1850 μs 安全範圍。靜止模式不驅動馬達。姿態和循環模式要先確認活動範圍，遇到異常會停下並嘗試確認 OFF。工具不讀取或更新 Q-Table。

以下兩行可以離線檢查工具和查看用法。

```powershell
python -B ./versions/v0.4.0/test_sensor_diagnostic.py -v
python -B ./versions/v0.4.0/sensor_diagnostic.py --help
```

## EXP009 歷史操作紀錄（已封存，請勿重跑）

從 TinyGait 根目錄執行。先測連線，再按需執行一項指令。訓練和純策略測試會驅動馬達，請在現場完成安全確認。中斷後以同一組 CSV 與 Checkpoint 續跑。

```powershell
$esp32Ip = Read-Host '輸入 ESP32-S3 的 IPv4 位址'
python ./versions/v0.4.0/train.py --host $esp32Ip --tcp-port 8765 --mode connect
python ./versions/v0.4.0/train.py --host $esp32Ip --tcp-port 8765 --mode train --episodes 100 --steps 100 --decay-steps 8000 --safe-range-confirmed --fresh
python ./versions/v0.4.0/train.py --host $esp32Ip --tcp-port 8765 --mode train --episodes 100 --steps 100 --decay-steps 8000 --safe-range-confirmed --resume
$trial = [guid]::NewGuid().ToString('N')
python ./versions/v0.4.0/train.py --host $esp32Ip --tcp-port 8765 --mode test --episodes 1 --steps 100 --safe-range-confirmed --qtable ./runs/v0.4.0/EXP009/checkpoint.json --csv "./runs/v0.4.0/EXP009/evaluation_$trial.csv"
```
