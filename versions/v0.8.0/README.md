# v0.8.0｜摸一下，小車就醒了

之前要按住 BOOT 才能讓小車走。這次讓它平常在休眠狀態，摸一下觸控模組就會醒來走學到的那套步態。

1. [EXP020](../../experiments/v0.8.0/EXP020_touch/README.md) 先用紅燈試單摸和雙擊。
2. [EXP021](../../experiments/v0.8.0/EXP021_sleep/README.md) 接著讓 ESP32-S3 進入深度休眠，從板上紀錄確認觸摸能喚醒它。
3. [EXP022](../../experiments/v0.8.0/EXP022_touch_walk/REPORT.md) 把步態接回來，測試單摸行走、雙擊休眠、三擊重啟和遇到障礙物停車。

一般模式先跑了 10 輪。後來把測距間隔改成 100 毫秒，另外試了 5 輪，這幾輪沒再遇到測距中斷。現在保留 150 毫秒版，這次試跑 5 輪都正常。前方目標太遠時，測距偶爾還是不穩，有障礙物當反射目標時比較穩定。

[一般模式操作](../../experiments/v0.8.0/EXP022_touch_walk/README.md) · [硬體清單與接線](../../hardware/components.md) · [回首頁](../../README.md)
