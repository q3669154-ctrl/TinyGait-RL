# TinyGait

![TinyGait 封面插畫，戴著黃色安全帽的小機器人坐在挖土機駕駛座上看圖紙](assets/cover.jpg)

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/ESP32-S3-E7352C?logo=espressif&logoColor=white)
![AI Assisted by OpenAI Codex](https://img.shields.io/badge/AI_Assisted-OpenAI_Codex-10A37F)
![RL Q-Learning](https://img.shields.io/badge/RL-Q--Learning-orange)
![正式版 v1.0.0](https://img.shields.io/badge/Release-v1.0.0-blue)

**如何讓機器人自己找到前進的辦法**

原本只是想讓小車自己學會往前走，後來想說既然機械臂剛好裝在後面不如讓它兼差當尾巴。現在摸頭它會模擬揮手(搖尾巴?)的互動。

| TinyGait 最終實體照 | 模擬摸頭，搖尾巴等互動 | 最終實機測試 |
| :---: | :---: | :---: |
| [![車頭的超音波感測器和觸控板](assets/pet-v09-thumb.jpg)](assets/pet-v09.jpg) | [![從上方看車尾的機械臂擺動](assets/pet-interaction.gif)](assets/pet-interaction.mp4) | [![小車在瑜珈墊上往前走](assets/pet-walk.gif)](assets/pet-walk.mp4) |
| [放大看照片](assets/pet-v09.jpg) | [完整影片 · 約 14 秒](assets/pet-interaction.mp4) | [完整影片 · 約 11 秒](assets/pet-walk.mp4) |

兩段影片都保留原速，已移除聲音。點開動圖就能看完整的直式畫面。

## 實驗動機

起因是看了 [Q-Learning Machine Learning Crawler](https://www.instructables.com/Q-Learning-machine-Learning-Crawler/)。
看完後想要嘗試做做看這種小型的RL實驗，但與範例不同的是我把機械臂放到後方，讓他在後方用「推」的讓小車前進。

第一階段使用兩顆伺服馬達和冰棒棍做了一支能上下、前後擺動的小機械臂，裝在小車上。在訓練前先設定好每次能動哪一軸、往哪個方向動、動多少，再讓小車自己試著把這些動作串起來。這就是 TinyGait。

到了 EXP009，小車進入第二階段。前幾次訓練的效果不太理想，我懷疑是 SG90 的推力不夠，就把兩顆馬達換成 MG996R，順便拿之前剩下的 MG996 支架來當下半截機械臂。
如果能早點發現推力不足的話，整個實驗其實可以更快完成，但就先這樣吧哈哈哈，還好有發現啦。

到了 EXP019把訓練時學到的走法放進 ESP32-S3。之前每動一下都是透過電腦決定好要動哪一軸。當時要按住 BOOT 約 3 秒再放開，小車就能自己決定下一步怎麼動了。到了 v0.8.0，我在車上加了一塊觸控板，現在摸一下就能叫醒它。

這個專案是我和 AI 一起完成的。
目前程式方面是使用Codex進行Vibe Coding還有提供實驗建議以及數據整理跟分析，硬體組裝、機構改裝、實機測試和實驗方向則由我負責。

## 動起來的樣子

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

## 使用到的演算法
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

## 練了 10,000 步的成果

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

### 磁磚上的測試

讓小車用同一套步態在兩種地面各跑完四輪。每輪 100 步，墊子上拿尺量約前進 24～25 公分，磁磚上四輪都是 0 公分。[看 EXP012 的比較和五次中斷紀錄](experiments/v0.5.0/EXP012_surface_generalization/REPORT.md)

後來我把腳掌底下的砂紙拿掉，小車在磁磚上也走得動了。四輪裡有三輪拿尺量，分別走了約 13、10、19 公分。最後一輪發現輪子經過磁磚縫就會卡住然後原地打滑。[看 EXP013 的測試紀錄](experiments/v0.5.0/EXP013_without_sandpaper/REPORT.md)

## 首次離開電腦運行

還記得前面那個練到一半，反而走得比較遠的步態嗎？最後我放進 ESP32-S3 的就是第 9,884 步學到的那一套。小車每做完一個動作，就照上、下兩軸剛才收到的位置指令查表，看看接下來該怎麼動。訓練還是在電腦上做，出門試跑就不用帶著電腦，也不用找 Wi-Fi 了。

有一次拔掉 USB 線試跑，長按 BOOT但小車完全沒反應。把它接回電腦再試一次才成功，但這次倒數跑完了，結果車頭的超音波感測器連續三次沒收到回波，它連第一步都還沒踏出去就停了。

後來把起跑前要等的穩定讀值從 12 筆改成 3 筆。改完後還是遇過收不到回波的情況。等小車能正常起跑後先把安全距離設在 45 公分，跑了 5 輪後再縮到 25 公分跑 5 輪。這 10 輪看起來都正常。

那我把停止距離設成 25 公分，小車真的會停在 25 公分的地方嗎？我又跑了 5 輪，結果每次停下來，離障礙物都還有 **約 22 公分**。這中間差了約 3 公分，原因還得再查。

[看 EXP019 的實機測試和除錯紀錄](experiments/v0.7.0/EXP019_standalone_walk/README.md)

## 目前遇到的問題

最近測試時發現機械臂有時只有一軸會動，偶爾兩軸都沒反應，但過一陣子又恢復正常。超音波測距也會偶爾失敗。超音波已經確認是偶爾線路鬆脫。而馬達的部分我懷疑是手臂加快後，電池可能一時供不上電，但我現在只想把它做完，如果後續有問題再把速度調慢吧。

## 嘗試加入互動

一開始只是想嘗試小型且平價的強化學習實驗，畢竟玩強化學習真的貴爛，做著做著就快要封版了，接著開始認真考慮這個機器人的去留，放在書架積灰塵又挺可惜的。所以就想說乾脆把它做成一隻桌邊寵物吧。原本想做成小萊徹但要設計外型所以又懶了。

一開始拿一顆紅色 LED 來試，摸一下燈亮模擬喚醒，連摸兩下燈滅模擬休眠。等手感差不多了才讓 ESP32-S3 真的進入休眠狀態，再把之前學會的走法接回來。

到了 v0.9.0，我把叫醒它跟叫它走分開了。不然怕有時候狀態會誤觸。


| 怎麼摸 | 小車的反應 |
| --- | --- |
| 再輕點一下 | 倒數 3 秒，確認前方測距穩定、距離足夠就出發 |
| 摸住約一秒再放開 | 紅燈快閃三下，放手後等一秒，測距通過就抬起揮手或尾巴搖兩下 |
| 快速摸兩下 | 停止並休眠，走到一半也可以用 |
| 快速摸三下 | 重新開機後回到休眠 |

放著不理它，待機約 30 秒後它就會自己進入休眠。往前走用的是之前訓練出來的步態，搖尾巴則是另外寫在程式裡的動作。

## 帶出去散步測試看看

在原本的場地，平均一分鐘還能往前走約 17.8 公分。後來真的把它帶出門，泥地跟木椅各試了五輪，每輪一分鐘。機械臂很努力地在推結果都在打滑，十輪的淨位移通通是 0 公分。

[看 EXP028 的兩段實測影片和紀錄](experiments/v1.0.0/EXP028_outdoor/REPORT.md)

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
| [v0.6.0](versions/v0.6.0/README.md) | [EXP014 步速時長測試](experiments/v0.6.0/EXP014_motion_timing/REPORT.md) | 原速三輪合計約 66 公分，平均每步 1.56 秒 |
| v0.6.0 | [EXP015 手臂加速，小車就走得快嗎？](experiments/v0.6.0/EXP015_motion_speed/REPORT.md) | 回刷後四輪跑完的平均速度約 0.163 公分／秒，測距和單軸停動仍待排查 |
| v0.6.0 | [EXP016 加速測試](experiments/v0.6.0/EXP016_repeatability/REPORT.md) | 14 次有 6 次跑滿，5 筆尺量平均約 20.6 公分，穩定性仍待確認 |
| [v0.7.0](versions/v0.7.0/README.md) | [EXP017 把學到的步態放進表格](experiments/v0.7.0/EXP017_policy_export/REPORT.md) | 把第 9,884 步的策略轉成 ESP32 能讀的格式 |
| v0.7.0 | [EXP018 換成 ESP32，選的動作會一樣嗎？](experiments/v0.7.0/EXP018_policy_validation/REPORT.md) | 已在電腦上比對 25 種姿態的動作選擇 |
| v0.7.0 | [EXP019 離線測試(離開電腦)](experiments/v0.7.0/EXP019_standalone_walk/README.md) | 45 公分版跑了 5 輪，25 公分版跑了 10 輪，最後 5 輪都停在約 22 公分處 |
| [v0.8.0](versions/v0.8.0/README.md) | [EXP020 LED紅燈測試](experiments/v0.8.0/EXP020_touch/README.md) | 單摸亮燈、雙擊熄燈，放手後能再摸醒 |
| v0.8.0 | [EXP021 讓 ESP32-S3 進入休眠狀態](experiments/v0.8.0/EXP021_sleep/README.md) | 板上確認兩次觸控喚醒，中間雙擊休眠 |
| v0.8.0 | [EXP022 加入喚醒模式](experiments/v0.8.0/EXP022_touch_walk/REPORT.md) | 一般模式跑了 10 輪，100 毫秒版再試 5 輪，150 毫秒版試跑 5 輪正常 |
| [v0.9.0](versions/v0.9.0/README.md) | [EXP023 燈號加入類似打招呼的狀態](experiments/v0.9.0/EXP023_pet_behavior/REPORT.md) | 喚醒後留在原地，再輕點才走 |
| v0.9.0 | [EXP024 模擬摸頭互動](experiments/v0.9.0/EXP024_petting/REPORT.md) | 長摸會閃燈，放手後不會誤出發 |
| v0.9.0 | [EXP025 模擬揮手(或搖尾巴?)的動作](experiments/v0.9.0/EXP025_wave/REPORT.md) | 先試上軸，再讓兩軸配合，最後保留 EXP025C |
| [v1.0.0](experiments/v1.0.0/README.md) | [EXP026 拔掉電腦的 USB，還能正常互動嗎？](experiments/v1.0.0/EXP026_interaction_stability/REPORT.md) | 使用獨立電源，5 輪互動都正常 |
| v1.0.0 | [EXP027 一分鐘能走多遠？](experiments/v1.0.0/EXP027_walk/REPORT.md) | 沿用 EXP026 的 5 輪紀錄，每輪 60 秒，平均前進約 17.8 公分 |
| v1.0.0 | [EXP028 帶到戶外還走得動嗎？](experiments/v1.0.0/EXP028_outdoor/REPORT.md) | 泥地和木椅各試了 5 輪，兩邊都會打滑，10 輪淨位移都是 0 公分 |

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

訓練時由電腦透過 TCP 把動作指令送給小車。到了 EXP019，換成 ESP32-S3 自己查表選動作。

| 元件 | 用途 |
| --- | --- |
| ESP32-S3 | 控制機械臂、讀取測距結果，獨立行走時也負責選動作 |
| PCA9685 | 產生控制伺服馬達的 PWM 訊號 |
| MG996R × 2 | 分別驅動機械臂的上軸和下軸 |
| HC-SR04 | 用超音波量測小車到前方目標的距離 |
| Arduino智能小車套件 | 裝載機械臂和電子元件 |
| 行動電源 | 透過 USB 替 ESP32-S3 供電 |
| 4 顆 AA 鹼性電池及電池盒 | 獨立供應兩顆伺服馬達 |
| 電容式觸控模組 | 單摸喚醒、雙擊休眠、三擊重啟 |
| 5 mm 紅色 LED 和 330 Ω 電阻 | 顯示喚醒與鎖定狀態，電阻串聯限流 |
| 冰棒棍 × 2 | 組合成機械臂，EXP009把下臂替換成MG996R支架 |

早期實驗使用兩顆 SG90，從 EXP009 開始換成 MG996R。

| EXP009 改裝前 | EXP009 改裝後 |
| :---: | :---: |
| ![改裝前的小車與車尾機械臂](assets/hardware-before.jpg) | ![改裝後的小車與車尾機械臂](assets/hardware-after.jpg) |

早期實驗用 [ESP32-S3 V6 韌體](firmware/README.md) 接收電腦指令。Wi-Fi 設定只填在本機，目前的觸控、指示燈和馬達接法見[硬體清單與接線](hardware/components.md)。[EXP022 報告](experiments/v0.8.0/EXP022_touch_walk/REPORT.md)也補上了調整測距後的 5 輪試跑。
左圖為EXP009前，右圖為EXP009，主要是換馬達以及更新下部支架，讓其比較穩固。

## 實機安全

- 全程由人監督，先校正兩軸及其組合的安全活動範圍。換馬達後重新校正，避免堵轉或過熱。
- 先確認供電能力、共地與接線，再通電。長時間訓練期間定期檢查供電與馬達狀態。
- 保持實驗區域淨空，避免寵物進入；需要移動機體或更換電池時，先停止訓練並記錄干預步數，恢復時重新建立測距基準。
- 通訊失敗立即停止訓練。若 OFF 沒有收到確認，馬達仍可能帶電，必要時手動切斷馬達電源。
- V6 程式會檢查 TCP 斷線和約 12 秒的指令逾時。這項保護依賴韌體持續執行。收到 `OK STOP` 時馬達仍可能出力，停用兩軸 PWM 要確認 `OK OFF`。
