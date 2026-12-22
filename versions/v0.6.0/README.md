# v0.6.0｜同一套步態，可以走得更快嗎？

想先知道小車每走一步，時間都花在哪裡。這一版先沿用第 9,884 步策略、兩顆 MG996R、無砂紙腳掌和瑜珈墊，不重新訓練。

1. [EXP014 原速耗時分析](../../experiments/v0.6.0/EXP014_motion_timing/README.md) 已完成三輪原速測試，合計約 0.139 公分／秒。[查看耗時分析](../../experiments/v0.6.0/EXP014_motion_timing/REPORT.md)
2. [EXP015 綜合加速測試](../../experiments/v0.6.0/EXP015_motion_speed/README.md) 每輪可以選 15 或 25 毫秒，兩組共用同一份測試韌體。回刷後四輪平均約 0.163 公分／秒，暫用 15 毫秒。[查看完整結果與中止紀錄](../../experiments/v0.6.0/EXP015_motion_speed/REPORT.md)
3. [EXP016 重複驗證](../../experiments/v0.6.0/EXP016_repeatability/REPORT.md) 14 次有 6 次跑滿，其中 5 次有尺量。供電測試暫緩，15 毫秒仍是候選設定。下一步先離線比對 ESP32 版策略與 Python 的動作選擇。

[完整版本路線](../../docs/ROADMAP.md)
