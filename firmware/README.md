# TinyGait 的 ESP32-S3 韌體（V6）

電腦決定下一步怎麼走，小車上的 ESP32-S3 負責控制兩軸、讀取超音波距離，再把結果傳回電腦。這版韌體沒有載入 Q-Table，單獨燒錄後不會自行執行學到的步態。

## 先在電腦上準備

公開版已用範例設定在 Arduino CLI 1.5.1 編譯通過。驗證環境為 ESP32-S3 Dev Module（`esp32:esp32:esp32s3`）、ESP32 核心 2.0.17、Adafruit PWM Servo Driver Library 3.0.3 和 Adafruit BusIO 1.17.4。這次只驗證編譯，未燒錄或實機測試。

1. 在 Arduino IDE 安裝 ESP32 開發板套件、Adafruit PWM Servo Driver Library 和 Adafruit BusIO。這份程式使用套件內建的 WiFi 和 Wire。
2. 開啟 [crawler_v6_wifi_fixed.ino](crawler_v6_wifi_fixed/crawler_v6_wifi_fixed.ino)。在同一個資料夾將 [config.example.h](crawler_v6_wifi_fixed/config.example.h) 複製成 `config.h`，只在副本填入 2.4 GHz Wi-Fi 名稱和密碼。
3. 依實際板型選擇 ESP32-S3 開發板，先按「驗證」做編譯。這一步不用連接小車。若看到找不到 `config.h`，請確認副本和程式放在同一層。

從專案根目錄使用 PowerShell 也可以建立設定檔。已有設定時會保留原檔。

```powershell
$sketch = '.\firmware\crawler_v6_wifi_fixed'
if (-not (Test-Path "$sketch\config.h")) {
    Copy-Item "$sketch\config.example.h" "$sketch\config.h"
}
```

本機設定和含有連線資料的編譯成品都應留在自己的電腦。分享程式時只附範本。V6 的 TCP 控制沒有身分驗證或加密，請使用受信任的區域網路，不要將控制埠開放至網際網路。

## 連線時會發生什麼？

先對照[接線紀錄](../hardware/components.md)及[實機注意事項](../README.md#實機安全)。上電後程式會檢查 PCA9685，停用兩軸 PWM，再嘗試連線。序列監控設為 115200，連線成功時可以看到目前的 IP 和 TCP 埠 8765。若出現 `WIFI_FAILED`，仍可使用 USB 序列診斷。

每條新 TCP 連線都從停用 PWM、等待重設的狀態開始。每條指令以換行結尾。要讀取距離，先在同一條連線送出 `reset`，收到 `OK RESET` 再送 `distance`。重新連線後要重新初始化。

| 指令 | 實際行為 |
| --- | --- |
| `status` | 查看指令姿態、PWM 狀態和停止旗標。停止時也能查詢。 |
| `reset` | 清除停止旗標，不改變 PWM 狀態，也不會回到 HOME。 |
| `pose` | 回傳最後寫入的兩軸邏輯指令值，無法得知實際角度。 |
| `distance`、`sample N` | 回傳距離或連續取樣。N 可填 1～30。 |
| `home` | 兩軸移到 (1600, 1600) μs，會驅動馬達。 |
| `upper N`、`lower N` | 設定單軸目標，韌體會寫入兩路 PWM。從停用狀態啟動時兩軸都可能移動。 |
| `act 0`～`act 3` | 舊版的四個 50 μs 相對動作。v0.4.0 的八個動作由電腦換算成單軸目標後送出。 |
| `stop` | 中止動作，保留目前的 PWM 輸出狀態。 |
| `off` | 中止動作並停用兩路 PWM，回覆 `OK OFF`。馬達電源仍可能接通。 |

韌體接受的邏輯範圍是 1350～1850 μs，v0.4.0 使用 1400～1800 μs 的五個格點。兩軸都有反向校正，換機構後要重新確認可用範圍。

TCP 連線中，程式偵測到斷線或超過 12 秒沒有收到指令時會嘗試停用輸出。這項檢查靠主迴圈及動作中的輪詢執行，無法涵蓋程式卡死或所有硬體故障。若未確認 OFF，請在現場安全切斷馬達供電。
