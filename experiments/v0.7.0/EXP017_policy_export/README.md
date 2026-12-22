# EXP017｜把步態放進 ESP32 能讀的表格

[回到版本計畫](../../../versions/v0.7.0/README.md)

已完成離線轉換。[看結果與檢查範圍](REPORT.md)

我沿用 [EXP011 第 9,884 步策略](../../v0.4.0/EXP011_recovered_policy/checkpoint_9884.json)。來源檔 SHA-256 為 `39ce62572b02cd3b4617fcce25f4344da8b05410ed4830c8336a84c407f4afb4`。

1. 唯讀載入，核對雜湊、25 × 8 的尺寸、數值及動作順序。有任何不符就停止。
2. 逐一列出兩軸 1400～1800 μs、每隔 100 μs 的 25 種組合。沿用 ±100、±200 μs，先排除越界動作，再找最高分。非法姿態直接拒絕，不截斷。
3. 輸出唯讀 C++ 標頭檔與對照表，保留所有並列最高分動作。轉換前後核對來源雜湊，產物記下版本與來源，禁止寫入網路設定。

驗收時必須能從同一來源重建相同產物，25 種姿態都有合法選擇。這一步只轉換資料，不燒錄。

## 怎麼重新核對？

從專案根目錄執行，使用 Python 標準函式庫。

```powershell
python -B -X utf8 ./versions/v0.7.0/export_policy.py --check
python -B -X utf8 -m unittest discover -s ./versions/v0.7.0 -p test_export_policy.py -v
```

第一次產生檔案時，執行 `python -B -X utf8 ./versions/v0.7.0/export_policy.py`。工具只會在 generated 資料夾不存在時建立產物。已有資料時會重新計算並逐位元組比對，缺檔或內容不同就停止，不覆蓋。測試會在暫存資料夾獨立重建。
