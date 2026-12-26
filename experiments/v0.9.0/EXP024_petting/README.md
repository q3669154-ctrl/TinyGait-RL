# EXP024｜模擬摸頭互動

這階段想加入模擬摸頭互動，手指停留久一點，紅燈就快閃三下藉此模擬互動感並留在原地。

## 測試階段

先拔掉馬達電池，只接 USB。摸一下觸控板進入喚醒模式，等打招呼結束、紅燈開始慢閃，再試下面的手勢。

| 待機時的手勢 | 預期反應 |
| --- | --- |
| 輕點一下，在 0.3 秒內放開 | 等雙擊判斷結束後開始倒數，測距通過才走 |
| 單次觸碰超過 0.3 秒、最多 0.6 秒 | 不出發，也不快閃 |
| 持續摸超過 0.6 秒 | 紅燈快閃三下，每次亮、暗各 0.1 秒。繼續按住也不重複閃 |
| 長摸後放開，趁紅燈還在快閃時再輕點一次 | 不出發 |
| 等慢閃恢復，再重新輕點 | 可以再次要求出發 |
| 快速摸兩下或三下 | 沿用雙擊休眠、三擊重啟後休眠 |

這些時間是程式消除接點抖動後的判定值，還要看實際手感。第一次辨識到摸摸頭時重新計算 30 秒待機時間。一直按住不會一直延長待機，逾時後要放開才會進入深度休眠。

**只有待機時可以觸發。** 倒數、測距或行走時長按超過 0.6 秒，仍會停機鎖定。這次沒有更動 AI 步態、測距或馬達參數。

## 離線檢查

[整合測試](../../../versions/v0.9.0/test_walk024.cpp) 通過 34 個模擬情境。沿用 EXP023 的 26 項，新增長摸燈號與自動休眠、長摸後重新出發、持續觸碰、計時器歸零、301 毫秒、600 毫秒、快閃期間再摸和 300 毫秒短摸。已燒錄到 ESP32-S3。

## 第一次實測

這輪只接 USB，馬達電池沒接。開機自測通過，板子回報兩軸 PWM 已關閉，接著進入休眠流程。

摸一下喚醒，等紅燈開始慢閃，再摸住約一秒，紅燈就快閃三下。放手後又回到慢閃，最後快速摸兩下也能正常休眠。

這輪看的是燈號和手勢反應，沒有逐次計時。後來接上馬達電池，長摸後小車留在原地，再輕點才出發，途中雙擊也能停車並休眠。[看完整實測報告](REPORT.md)

## 重跑離線測試

從專案根目錄使用 PowerShell，工具需求沿用 [EXP023](../EXP023_pet_behavior/README.md)。

~~~powershell
$sk = python -B -X utf8 versions/v0.9.0/prepare_exp024.py
if ($LASTEXITCODE) { throw '無法建立草稿' }
$dir = Split-Path $sk
zig cc -nostdlib++ -fno-exceptions -std=c++11 -I versions/v0.7.0/mock_walk -I $sk versions/v0.9.0/test_walk024.cpp -o "$dir\walk.exe"
if ($LASTEXITCODE) { throw '模擬程式編譯失敗' }
foreach ($case in 'LFCWMBRSbigezjkpdaq6789345tfhxrmsn'.ToCharArray()) {
    & "$dir\walk.exe" "$case"
    if ($LASTEXITCODE) { throw "測試失敗 $case" }
}
arduino-cli compile --fqbn esp32:esp32:esp32s3 --build-path "$dir\build" $sk
~~~
