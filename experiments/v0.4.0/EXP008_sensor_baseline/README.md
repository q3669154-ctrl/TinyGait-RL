# EXP008 感測器基準測試計畫

## 要回答的問題

靜止時超音波會跳動多少？機體位置固定時，改變馬達姿態會使讀值偏移多少？這些變化和固定動作序列中的單步測距差有多接近？先回答這三個問題，再決定如何研究獎勵門檻。

## 實驗安排

1. 沿用 SG90、原硬體、25 種姿態及 8 種動作。固定障礙物、地面、機體位置及供電，記錄朝向、電池和輪胎狀態。
2. 按尺量參考距離分開取樣。每個距離至少記錄一輪 200 筆，做不同距離和重複試次時各自另存。靜止模式不會 HOME、驅動馬達或發送 OFF。
3. 在同一個實體位置，先確認機體不會滑動，再做不同姿態的測距。比較各姿態的中位數及離散程度。程式會記錄到達目標前的量測，主要統計只採用目標姿態的正式取樣。
4. 用固定的閉合動作序列比較測距和離線獎勵，另以尺或影像記錄實際位移。正值的原始測距差代表感測器讀值靠近目標。候選門檻為 0、0.1、0.2、0.3、0.5 cm，均保留每步 −0.02。候選值尚未選定，也不做 Q-Learning。

## PowerShell 操作

從 TinyGait 根目錄執行。每個指令請按實驗需要分開使用。姿態和循環模式會驅動馬達，執行前須完成[實機安全確認](../../../README.md#實機安全)並全程監督。參考距離請改為現場實際尺量值。腳本每次會自動產生新的試次 ID，原有 CSV 會保留。

```powershell
$script = './versions/v0.4.0/run_exp008.ps1'
$esp32Ip = Read-Host '輸入 ESP32-S3 的 IPv4 位址'

# 分別執行所需模式
& $script -Mode Connect -TargetIp $esp32Ip -TcpPort 8765
& $script -Mode Static -TargetIp $esp32Ip
& $script -Mode Distance30 -TargetIp $esp32Ip -NearCm 30
& $script -Mode Distance60 -TargetIp $esp32Ip -FarCm 60
& $script -Mode Pose -TargetIp $esp32Ip -SafeRangeConfirmed
& $script -Mode Cycle -TargetIp $esp32Ip -SafeRangeConfirmed

# 或一次執行四組，連線或任一試次失敗即停止
& $script -Mode Batch -TargetIp $esp32Ip -NearCm 30 -FarCm 60 -SafeRangeConfirmed

# 離線分析一份指定的原始 CSV
$inputCsv = Read-Host '輸入完整的原始 CSV 路徑'
& $script -Mode Analyze -InputCsv $inputCsv
```

離線分析也可讀取靜止或姿態 CSV，輸出到 `runs/v0.4.0/EXP008/`。原始 CSV 保留時間戳、當時的指令姿態、參考距離、試次、條件、感測器原始回覆及異常。靜止模式會保留無效測距並繼續取樣，過近或通訊／協定異常會停止。動作模式遇到無效測距、過近、突跳或通訊異常時會停止並嘗試 OFF。若 OFF 未確認，須在現場安全切斷馬達供電。

統計使用正常讀值，含平均、中位數、樣本標準差、未縮放的 MAD、最小及最大值。P95 和 P99 以相鄰兩筆正常讀值的絕對差做線性內插，中間有異常就不跨列配對。分析 CSV 保留全部原始欄位及異常列。循環中的動作前後有有限數值時會列出原始測距差，兩筆狀態都正常才計算原版與候選獎勵。

PowerShell 與 Python 都會驗證 IPv4 格式，並在連線前顯示 IP 和連接埠。批次先查詢控制器狀態，任何指令失敗即中止。有效測距為 0 時，量測及離線分析皆回傳失敗；分析 JSON 標記 `no_valid_samples`，原始資料依然保留。

## 目前進度

每次測試都在同一條 TCP 連線上先送 RESET，收到 `OK RESET` 後才查詢姿態與距離。靜止模式會在 RESET 前後及取樣完成時確認 `enabled=0`，並只發送狀態、RESET、姿態及距離查詢。若仍收到 `ERR STOPPED (send reset)`，程式會記錄 `stopped` 並停止本輪。

已完成靜止測距及固定循環實機測試，相關資料已封存。根據測試結果，下一階段先採用 0.1 cm 作為獎勵門檻，是否適用於其他姿態及環境仍需進一步驗證。
