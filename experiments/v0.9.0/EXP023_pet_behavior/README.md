# EXP023｜加入類似眨眼的互動

目前想做出「單純喚醒」和「可以出發了」兩個狀態，一開始先在電腦上模擬，再接 USB 測試燈號和休眠，沿用原本的紅燈和觸控板，不重新訓練步態。

## 怎麼玩

| 狀態 | 反應 |
| --- | --- |
| 休眠時摸一下觸控板 | 紅燈閃兩下，這一秒內不接受出發指令 |
| 待機 | 每兩秒亮 150 毫秒，等 30 秒沒互動就回去睡 |
| 看到慢閃後再摸一下 | 先要求檢查前方距離，通過後才切到行走狀態 |
| 雙擊 | 要求停止並休眠 |
| 三擊 | 要求停止、重啟並回到休眠 |
| 異常或從要求測距起已過 208 秒 | 要求停機並鎖定，單摸不能直接恢復行走 |

以上時間是第一版試用值。等實際摸過再決定節奏合不合適。

## 這次能驗證什麼

[行為程式](../../../versions/v0.9.0/pet_behavior.h) 接收已辨識的手勢。[離線測試](../../../versions/v0.9.0/test_exp023.cpp) 模擬燈號、待機逾時、測距通過、異常、雙擊、三擊和計時器歸零。從專案根目錄使用 Zig 0.13.0 執行。

~~~powershell
zig cc -nostdlib++ -fno-exceptions -std=c++11 versions/v0.9.0/test_exp023.cpp -o "$env:TEMP\tinygait_exp023.exe"
if ($LASTEXITCODE -eq 0) { & "$env:TEMP\tinygait_exp023.exe"; $LASTEXITCODE }
~~~

本次離線測試回傳 0，模擬通過。整合版已保留 EXP022 的 150 毫秒測距間隔、三筆穩定檢查、25 公分停車門檻和 PWM 關閉確認。遠距離無回波仍需處理，不能直接當作前方淨空。實機行走只在地面測試。


## 接回程式後

喚醒後先放開感應區半秒，紅燈才開始閃兩下。等慢閃開始後重新摸一下再放開，程式會等半秒看有沒有第二下。確定是單摸才亮恆亮燈、倒數 3 秒，再檢查距離。208 秒從倒數開始算。行走時雙擊會先停車，若接著摸第三下，確認兩軸 PWM 關閉後才會重啟。

[整合測試](../../../versions/v0.9.0/test_walk023.cpp) 用模擬的手指、超音波和馬達控制板執行實際韌體。26 個情境都通過，包括喚醒後不動、跨過慢閃起點的觸摸不算出發、待機逾時、雙擊、三擊、測距中斷、近距離停止和 PWM 關閉失敗。這些結果還不能證明實機也會有相同反應。

在專案根目錄執行以下 PowerShell 指令可重跑模擬與編譯。需安裝 Zig 0.13.0、Arduino CLI、ESP32 開發板套件及 Adafruit PWM Servo Driver 相依函式庫。這段不會燒錄。

~~~powershell
$sk = python -B -X utf8 versions/v0.9.0/prepare_exp023.py
if ($LASTEXITCODE) { throw '無法建立草稿' }
$dir = Split-Path $sk
zig cc -nostdlib++ -fno-exceptions -std=c++11 -I versions/v0.7.0/mock_walk -I $sk versions/v0.9.0/test_walk023.cpp -o "$dir\walk.exe"
if ($LASTEXITCODE) { throw '模擬程式編譯失敗' }
foreach ($case in 'bigezjkpdaq6789345tfhxrmsn'.ToCharArray()) {
    & "$dir\walk.exe" "$case"
    if ($LASTEXITCODE) { throw "測試失敗 $case" }
}
arduino-cli compile --fqbn esp32:esp32:esp32s3 --build-path "$dir\build" $sk
~~~

## 第一次上板測測看有沒有辦法喚醒

這次只接 USB，馬達電池先拔掉。開機自測通過，板子回報兩軸 PWM 已關閉，接著進入休眠流程。

摸一下觸控板後紅燈閃兩下，接著每兩秒慢閃一次。放著約 30 秒，燈就熄了。再摸一次能進入喚醒狀態，快速摸兩下也能進入休眠。這一輪看起來都正常，沒有另外計時或量休眠電流。

後來也試了三擊重啟、待機時再摸一下出發，以及走到一半雙擊停車。這三項都正常。[看完整實測紀錄](REPORT.md)
