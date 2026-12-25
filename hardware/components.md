# 硬體清單與接線

目前用的是 [EXP022 一般模式](../experiments/v0.8.0/EXP022_touch_walk/REPORT.md)。行動電源供應控制板，馬達另外用電池盒。改接線前先拔掉 USB 和馬達電池。小車睡著後，馬達電池仍然接著，關閉 PWM 無法切斷電源。

| 元件 | 數量 | 用途 |
| --- | ---: | --- |
| ESP32-S3 開發板 | 1 | 執行步態、處理觸控和測距 |
| PCA9685 | 1 | 控制上、下兩軸 |
| MG996R | 2 | 推動機械臂，EXP009 起替換原本的 SG90 |
| HC-SR04 | 1 | 量測前方距離 |
| 電容式觸控模組 | 1 | 摸一下喚醒、兩下休眠、三下重啟 |
| 5 mm 紅色 LED、330 Ω 電阻 | 各 1 | 狀態指示與限流 |
| USB 行動電源 | 1 | 供應 ESP32-S3 |
| 1.5 V AA 鹼性電池、四槽串聯電池盒 | 4 顆、1 個 | 馬達電源，標稱 6 V，負載下電壓未量測 |
| 小車底盤、冰棒棍、MG996 支架 | 1 組 | 底盤及車尾機械臂，見[改裝照片](../README.md#硬體) |

## 訊號接線

![EXP022 訊號與供電對照](pinout-v0.8.0.svg)

| ESP32-S3 | 另一端 | 備註 |
| --- | --- | --- |
| GPIO4 | 觸控模組 SIG／OUT | 模組 VCC 接 3.3 V，GND 接共地。摸到輸出高電位，放開回低電位 |
| GPIO5 | 330 Ω 電阻串接紅色 LED 正極 | LED 負極接 GND |
| GPIO8 | PCA9685 SDA | I²C 資料 |
| GPIO9 | PCA9685 SCL | I²C 時鐘 |
| GPIO10 | HC-SR04 TRIG | 觸發測距 |
| GPIO11 | HC-SR04 ECHO | 只接符合 3.3 V 邏輯的回波訊號 |
| GPIO0 | 板載 BOOT | 行走時按下可停止並鎖定 |

## 電源和馬達

- PCA9685 的 VCC 接 ESP32-S3 的 3.3 V，GND 和 ESP32-S3 共地。電池盒正極接 PCA9685 的 V+，負極接伺服電源端 GND。V+ 與 VCC 分開。
- 上軸 MG996R 接 CH0，下軸接 CH1。HOME 指令為兩軸各 1600 μs，策略使用 1400～1800 μs。換機構後需重新確認活動範圍。
- HC-SR04 的 GND 接共地。這台小車目前把 VCC 接回 3.3 V。先前試過的 5 V 分壓接法沒有沿用，ECHO 線上目前是否保留其他元件尚未核對。
- [標準 HC-SR04 規格](https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf)列出 5 V 供電。上面的 3.3 V 是這台小車的試跑紀錄，不能保證其他模組也能穩定工作。若採用 5 V 模組，請先依[回波電位轉換說明](https://learn.adafruit.com/ultrasonic-sonar-distance-sensors/pinouts)處理 ECHO，避免 5 V 直接進入 GPIO11。

[舊版 v0.4.0 接線圖](pinout.svg) · [早期 V6 通訊韌體](../firmware/README.md) · [目前的 EXP022 韌體](../firmware/exp022_pet/exp022_pet.ino)
