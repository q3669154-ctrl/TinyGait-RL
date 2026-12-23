# TinyGait

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/ESP32-S3-E7352C?logo=espressif&logoColor=white)
![AI Assisted by OpenAI Codex](https://img.shields.io/badge/AI_Assisted-OpenAI_Codex-10A37F)
![RL Q-Learning](https://img.shields.io/badge/RL-Q--Learning-orange)
![Version v0.5.0](https://img.shields.io/badge/Version-v0.5.0-blue)

**如何讓機器人自己找到前進的辦法**

起因是看了https://www.instructables.com/Q-Learning-machine-Learning-Crawler/
看完後想要嘗試做做看這種小型的RL實驗，但與範例不同的是我把機械臂放到後方，讓他在後方用「推」的讓小車前進。

第一階段使用兩顆伺服馬達和冰棒棍做了一支能上下、前後擺動的小機械臂，裝在小車上。在訓練前先設定好每次能動哪一軸、往哪個方向動、動多少，再讓小車自己試著把這些動作串起來。這就是 TinyGait。

到了 EXP009，小車進入第二階段。前幾次訓練的效果不太理想，我懷疑是 SG90 的推力不夠，就把兩顆馬達換成 MG996R，順便拿之前剩下的 MG996 支架來當下半截機械臂。
如果能早點發現推力不足的話，整個實驗其實可以更快完成，但就先這樣吧哈哈哈，還好有發現啦。

這個專案是我和 AI 一起完成的。
目前程式方面是使用Codex進行Vibe Coding還有提供實驗建議以及數據整理跟分析，硬體組裝、機構改裝、實機測試和實驗方向則由我負責。

## 小車動起來的樣子

| 還沒練滿 10,000 步 | 練完 10,000 步後 |
| :---: | :---: |
| ![訓練滿一萬步前，從側面看車尾的機械臂推拉](assets/training-before.gif) | ![訓練滿一萬步後，從上方看小車與機械臂的動作](assets/training-after.gif) |
| [完整影片 · 約 22 秒](assets/training-before.mp4) | [完整影片 · 約 23 秒](assets/training-after.mp4) |

兩段動圖都取自影片的第 4～12 秒，原速播放。拍攝角度不同，可以看看手臂怎麼動。至於小車走了多遠，下面有實際拿尺量的結果。完整影片保留原速，已移除聲音。

## 它學會了什麼？

EXP009 訓練完 10,000 步後關掉隨機探索，用最後存下來的策略做了五輪測試（EXP010）。每一輪，小車都只在第一步調整下軸，接下來就只剩上軸來回擺。第一眼看會覺得只是在原地來回嚕，後來量測才發現它真的往前挪了一小段。

**第 3～5 輪量到小車分別前進約 17、18、17 公分，平均每 100 步約 17.3 公分。** 前兩輪沒有用尺量，事後估計都在 17 公分左右，所以沒算進這個平均。

這裡的「一步」是指一次馬達動作指令。這五輪每輪都跑了 100 步，扣掉第一步調整下軸，剛好是上軸來回 49 次，再多擺一下。

[看五輪測試結果](experiments/v0.4.0/EXP010_greedy_test/REPORT.md) · [看訓練過程和圖表](experiments/v0.4.0/EXP009_reward_optimization/REPORT.md)

## 小車怎麼學？
目前是使用Q-Learning
1. **試一個動作。** 電腦根據兩軸目前的位置，選一個能執行的動作，例如讓上軸抬高一點。
2. **看看距離怎麼變。** 車頭的超音波感測器會量前方目標有多遠。動作後如果距離明顯縮短，這一步就能得分。每動一次也會扣一點分。
3. **記住哪些動作有用。** 電腦用一張表記錄每種姿態下，各個動作預期能得到的分數。它會根據這一步的結果和接下來可能得到的分數更新表格。

訓練一開始小車會隨機嘗試動作，之後逐漸降低隨機探索的機率。測試時關掉隨機探索，固定使用學好的表格，每次都選分數最高的合法動作。這是報告裡的「純策略測試」。

超音波讀值也會受到車身傾斜和周圍物體影響。所以會另外量車體從起點到終點的距離。

### Q-Learning 更新公式

```math
Q_{new}=(1-\alpha)Q_{old}+\alpha(r+\gamma Q_{max})
```

- Q_old：目前動作的原始 Q 值
- Q_new：更新後的 Q 值
- Q_max：下一個狀態中合法動作的最高 Q 值
- r：這次動作取得的獎勵
- α：學習率（0.1）
- γ：折扣因子（0.95）

TinyGait 以兩軸馬達的指令位置作為狀態，透過超音波測距差計算獎勵，並扣除每次動作 0.02 分的成本。

以 EXP009 第 9,885 步為例，這次獎勵為 −11.254，使原本的 Q 值從 4.2595 降至 3.1467，低於另一個動作的 3.3595，進而改變後續步態。

這說明了感測器讀值如何影響機器人學到的策略。

## 練了 10,000 步，分數怎麼變？

![EXP009 累積獎勵曲線，前兩千步在零附近起伏，最後累積到 +917.560](assets/exp009-reward.png)

前兩千步，分數一直在零附近上下跑，之後才慢慢往上爬。圖上的空心圓是調整小車位置的 12 次紀錄，橘色菱形是第 6,770 步沒電、停下來充電的時候。

這條線把每一步拿到的分數加起來。分數越積越多，最後學到的走法也會走得最遠嗎？[看 EXP009 的完整紀錄和圖表](experiments/v0.4.0/EXP009_reward_optimization/REPORT.md)

## 兩軸輪流動，能走得更遠嗎？

訓練時兩軸都會動，為什麼測試時只剩上軸在擺？事後把訓練紀錄一筆筆重算，發現第 9,884 步的評分表會讓兩軸輪流動，四步形成一次循環。到了第 10,000 步，這套動作已經變了。

看過訓練結果後，挑出第 9,884 步的策略做 [EXP011](experiments/v0.4.0/EXP011_recovered_policy/README.md)。一樣做 100 個動作，這次能走多遠？

第一輪拿尺一量，小車往前走了約 **24 公分**。後來又測了四輪，每輪都走了約 23～24 公分。中間還有個小插曲，第 4 輪量尺擋到了輪子，所以那次的紀錄有留著，下面只算移開量尺後重跑的結果。

| 每輪 100 步 | EXP010 訓練結束時 | EXP011 回到訓練中途 |
| --- | --- | --- |
| 使用哪一步的評分表 | 第 10,000 步 | 第 9,884 步 |
| 起步後怎麼動 | 上軸來回擺，兩步一個循環 | 兩軸輪流動，四步一個循環 |
| 完成輪數 | 5 輪 | 5 輪 |
| 現場尺量 | 3 輪 | 5 輪 |
| 平均前進距離（只算尺量） | 約 17.3 公分 | 約 23.8～24 公分 |

EXP011 第 3 輪量到的終點落在 23 和 24 公分之間，所以平均也保留這個範圍。這次在同一個場地，訓練中途的走法反而走得更遠。

[看 EXP011 五輪的動作和量測紀錄](experiments/v0.4.0/EXP011_recovered_policy/REPORT.md)

### 換到磁磚上，還走得動嗎？

讓小車用同一套步態在兩種地面各跑完四輪。每輪 100 步，墊子上拿尺量約前進 24～25 公分，磁磚上四輪都是 0 公分。[看 EXP012 的比較和五次中斷紀錄](experiments/v0.5.0/EXP012_surface_generalization/REPORT.md)

後來我把腳掌底下的砂紙拿掉，小車在磁磚上也走得動了。四輪裡有三輪拿尺量，分別走了約 13、10、19 公分。最後一輪發現輪子經過磁磚縫就會卡住然後原地打滑。[看 EXP013 的測試紀錄](experiments/v0.5.0/EXP013_without_sandpaper/REPORT.md)

## 目前遇到的問題

最近測試時發現機械臂有時只有一軸會動，偶爾兩軸都沒反應，但過一陣子又恢復正常。超音波測距也會偶爾失敗。超音波已經確認是偶爾線路鬆脫。而馬達的部分我懷疑是手臂加快後，電池可能一時供不上電，但我現在只想把它做完，如果後續有問題再把速度調慢吧。

接下來就要讓小車離開電腦也能自己走。v0.7.0 會先在電腦上確認，先把學到的步態轉成 ESP32 能用的格式後，測試小車在同一個姿態下還會不會選擇相同的動作。等馬達、測距和安全停止的問題查清楚後再上車測試。

## 實驗紀錄

| 軟體版本 | 實驗 | 狀態 |
| --- | --- | --- |
| Prototype | [原型與歷史存檔](archive/prototype/) | 已封存 |
| [v0.1.0](versions/v0.1.0/README.md) | [EXP001 基礎訓練](experiments/v0.1.0/EXP001_baseline/REPORT.md) | 已完成 2,000 步 |
| v0.1.0 | [EXP002 純策略測試](experiments/v0.1.0/EXP002_greedy_test/REPORT.md) | 一輪完整、一輪中止 |
| v0.1.0 | [EXP003 Q-Table 診斷](experiments/v0.1.0/EXP003_qtable_analysis/REPORT.md) | 已完成離線分析 |
| [v0.2.0](versions/v0.2.0/README.md) | [EXP004 延長探索](experiments/v0.2.0/EXP004_extended_exploration/REPORT.md) | 已完成 10,000 步並封存 |
| v0.2.0 | [EXP005 純策略測試](experiments/v0.2.0/EXP005_greedy_test/REPORT.md) | 已完成一輪並封存 |
| [v0.3.0](versions/v0.3.0/README.md) | [EXP006 動作空間最佳化](experiments/v0.3.0/EXP006_action_space_optimization/REPORT.md) | 已完成 10,000 步並封存 |
| v0.3.0 | [EXP007 純策略測試](experiments/v0.3.0/EXP007_greedy_test/REPORT.md) | 一輪 100 步，已封存 |
| [v0.4.0](versions/v0.4.0/README.md) | [EXP008 測距基準](experiments/v0.4.0/EXP008_sensor_baseline/REPORT.md) | 量測靜止和重複動作時的讀值變化 |
| v0.4.0 | [EXP009 更換馬達與調整獎勵門檻](experiments/v0.4.0/EXP009_reward_optimization/REPORT.md) | 換上 MG996R，完成 10,000 步訓練 |
| v0.4.0 | [EXP010 最終策略測試](experiments/v0.4.0/EXP010_greedy_test/REPORT.md) | 完成 5 輪，每輪 100 步 |
| v0.4.0 | [EXP011 重建第 9,884 步的策略](experiments/v0.4.0/EXP011_recovered_policy/REPORT.md) | 完成 5 輪，每輪 100 步，前進約 23～24 公分 |
| [v0.5.0](versions/v0.5.0/README.md) | [EXP012 換個地面還走得動嗎？](experiments/v0.5.0/EXP012_surface_generalization/REPORT.md) | 各跑完四輪，每 100 步墊子約 24～25 公分，磁磚 0 公分 |
| v0.5.0 | [EXP013 拿掉腳掌的砂紙](experiments/v0.5.0/EXP013_without_sandpaper/REPORT.md) | 墊子四輪平均 22.25 公分，磁磚三輪有尺量，平均 14 公分 |
| [v0.6.0 開發中](versions/v0.6.0/README.md) | [EXP014 走一步要等多久？](experiments/v0.6.0/EXP014_motion_timing/REPORT.md) | 原速三輪合計約 66 公分，平均每步 1.56 秒 |
| v0.6.0 | [EXP015 手臂動得快，小車就走得快嗎？](experiments/v0.6.0/EXP015_motion_speed/REPORT.md) | 回刷後四輪跑完的平均速度約 0.163 公分／秒，測距和單軸停動仍待排查 |
| v0.6.0 | [EXP016 加快之後，每次都能走完嗎？](experiments/v0.6.0/EXP016_repeatability/REPORT.md) | 14 次有 6 次跑滿，5 筆尺量平均約 20.6 公分，穩定性仍待確認 |

[研究路線圖](docs/ROADMAP.md) · [開發紀錄](docs/DEVELOPMENT_LOG.md) · [版本紀錄](CHANGELOG.md)

## 怎麼看程式和資料？

- `versions/` 放各版程式與操作說明。可從 [v0.4.0](versions/v0.4.0/README.md) 開始。
- `experiments/` 放實驗報告、圖表和封存的原始資料。
- `runs/` 存放在本機執行時產生的檔案，不會隨 Git 下載。

沒有機器人也可以試。以下指令在專案根目錄用 PowerShell 執行，查看訓練參數並用模擬回覆檢查測試流程，全程不連接馬達。訓練程式使用 Python 3.9 以上的標準函式庫，離線檢查使用 Python 3.11。

```powershell
python -B .\versions\v0.4.0\train.py --help
python -B .\versions\v0.4.0\test_exp010.py -v
```

## 硬體

目前由電腦負責學習和選動作，再透過 TCP 把指令送給小車。

| 元件 | 用途 |
| --- | --- |
| ESP32-S3 | 接收電腦指令，控制機械臂並回傳測距結果 |
| PCA9685 | 產生控制伺服馬達的 PWM 訊號 |
| MG996R × 2 | 分別驅動機械臂的上軸和下軸 |
| HC-SR04 | 用超音波量測小車到前方目標的距離 |
| Arduino智能小車套件 | 裝載機械臂和電子元件 |
| 行動電源 | 替ESP32-S3供電 |
| 冰棒棍 × 2 | 組合成機械臂，EXP009把下臂替換成MG996R支架 |

早期實驗使用兩顆 SG90，從 EXP009 開始換成 MG996R。

| EXP009 改裝前 | EXP009 改裝後 |
| :---: | :---: |
| ![改裝前的小車與車尾機械臂](assets/hardware-before.jpg) | ![改裝後的小車與車尾機械臂](assets/hardware-after.jpg) |

小車用 [ESP32-S3 V6 韌體](firmware/README.md) 接收電腦指令。Wi-Fi 設定只填在本機，接線方式見[詳細硬體紀錄](hardware/components.md)。
左圖為EXP009前，右圖為EXP009，主要是換馬達以及更新下部支架，讓其比較穩固。

## 實機安全

- 全程由人監督，先校正兩軸及其組合的安全活動範圍。換馬達後重新校正，避免堵轉或過熱。
- 先確認供電能力、共地與接線，再通電。長時間訓練期間定期檢查供電與馬達狀態。
- 保持實驗區域淨空，避免寵物進入；需要移動機體或更換電池時，先停止訓練並記錄干預步數，恢復時重新建立測距基準。
- 通訊失敗立即停止訓練。若 OFF 沒有收到確認，馬達仍可能帶電，必要時手動切斷馬達電源。
- V6 程式會檢查 TCP 斷線和約 12 秒的指令逾時。這項保護依賴韌體持續執行。收到 `OK STOP` 時馬達仍可能出力，停用兩軸 PWM 要確認 `OK OFF`。
