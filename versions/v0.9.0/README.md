# v0.9.0｜桌邊寵物互動設計

接下來想嘗試看看加入多點類似寵物的設計。

[EXP023 行為設計和測試方式](../../experiments/v0.9.0/EXP023_pet_behavior/README.md)

[EXP023 韌體](../../firmware/exp023_pet/exp023_pet.ino) 已接上觸控、深度休眠、測距和行走控制。26 個模擬情境都通過，已燒錄到 ESP32-S3。只接 USB 測試時，喚醒、燈號、待機後自動休眠和雙擊休眠都正常。後來也確認三擊會重啟並回到休眠，待機時再摸一下能出發，走到一半雙擊也能停下來休眠。[看 EXP023 實測報告](../../experiments/v0.9.0/EXP023_pet_behavior/REPORT.md)

## [EXP024｜模擬摸頭互動](../../experiments/v0.9.0/EXP024_petting/README.md)

等它醒來開始慢閃，摸久一點就讓紅燈快閃三下。如果醒觸發行走只要輕點一下就好。[新版韌體](../../firmware/exp024_pet/exp024_pet.ino) 已通過 34 個模擬情境，已燒錄到 ESP32-S3。只接 USB 試了喚醒、長摸快閃、放手恢復慢閃和雙擊休眠，都正常。接上馬達電池後，長摸不會讓小車出發，再輕點才走，途中雙擊也能停車並休眠。[看 EXP024 實測報告](../../experiments/v0.9.0/EXP024_petting/REPORT.md)

## [EXP025｜模擬揮手互動](../../experiments/v0.9.0/EXP025_wave/README.md)

用臨時校正版試了兩個方向。從 1600 μs 往 1400 調，尾巴往下壓，往 1800 調則往上抬。已燒錄大幅度版，開機自測通過，兩路 PWM 關閉後進入休眠流程。實際擺動仍待測試。

[EXP025B 雙軸版](../../firmware/exp025b_pet/exp025b_pet.ino) 先把尾巴抬起，再用下軸小幅搖兩次。已通過離線模擬，尚未上車。
