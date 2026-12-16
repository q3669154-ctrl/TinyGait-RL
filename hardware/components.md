# 硬體清單

| 項目 | 依據與待確認事項 |
| --- | --- |
| ESP32-S3 | 透過 TCP 與訓練程式通訊，預設連接埠為 8765。見 [V6 韌體及設定](../firmware/README.md)。 |
| MG996R × 2 | EXP009 完成升級。正式策略有 25 種姿態，兩軸指令格點為 1400～1800 μs。實際供電規格待補。 |
| SG90 × 2 | 舊研究紀錄所列。程式將馬達分成上、下兩軸，指令 HOME 為 1600、1600 μs，程式範圍為 1350–1850 μs。這些數值需要逐一實機校正。 |
| HC-SR04 | VCC 接 3.3 V，TRIG 接 GPIO10，ECHO 降至 3.3 V 後接 GPIO11。 |
| PCA9685 | SDA 接 GPIO8，SCL 接 GPIO9，VCC 接 3.3 V，舊紀錄 V+ 接 4 顆 AA 電池正極。V6 韌體上軸 CH0、下軸 CH1。 |
| 爬行機構及供電 | 機體尺寸、電池盒負極接點及供電能力待確認。 |

## 接線紀錄

### PCA9685 接線

| PCA9685 | 接至 |
| --- | --- |
| SDA | ESP32-S3 GPIO8 |
| SCL | ESP32-S3 GPIO9 |
| VCC | ESP32-S3 3.3 V |
| GND | ESP32-S3 GND |
| CH0 | 上軸 MG996R（Upper） |
| CH1 | 下軸 MG996R（Lower） |
| V+ | 外接伺服電源。4 顆 AA 為舊接線紀錄，升級後電源規格待補 |

### HC-SR04 接線

| HC-SR04 | 接至 |
| --- | --- |
| TRIG | ESP32-S3 GPIO10 |
| ECHO | 經降壓至 3.3 V 後接 ESP32-S3 GPIO11 |
| VCC | ESP32-S3 3.3 V |
| GND | ESP32-S3 GND |

[腳位對照圖](pinout.svg) 依現有接線紀錄整理。[改裝前後的照片](../README.md#硬體) 放在首頁。MG90S 屬於日後比較項目。
