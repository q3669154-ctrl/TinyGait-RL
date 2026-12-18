# EXP012｜試跑資料索引

[實驗報告](REPORT.md) · [現場紀錄](field_notes.csv) · [統計總表](trial_summary.csv) · [SHA-256 校驗清單](SHA256SUMS.txt)

依實際開始順序排列。每個試次都能查看逐步動作、尺量、測試摘要和指令回覆。只用跑滿 100 步的八輪比較兩種地面。

| 順序 | 試次 | 地面 | 狀態 | 步數 | 尺量（公分） | 原始讀值與紀錄 |
|---:|---|---|---|---:|---:|---|
| 1 | A1 | 墊子 | 完成 | 100 | 24 | [逐步](mat/trial_01/evaluation.csv) · [尺量](mat/trial_01/measurement.csv) · [摘要](mat/trial_01/summary.json) · [通訊](mat/trial_01/protocol.log) |
| 2 | B1 | 磁磚 | 中斷 | 24 | 0 | [逐步](tile/trial_01/evaluation.csv) · [尺量](tile/trial_01/measurement.csv) · [摘要](tile/trial_01/summary.json) · [通訊](tile/trial_01/protocol.log) |
| 3 | A2 | 墊子 | 中斷 | 8 | 未記錄 | [逐步](mat/trial_02/evaluation.csv) · [尺量](mat/trial_02/measurement.csv) · [摘要](mat/trial_02/summary.json) · [通訊](mat/trial_02/protocol.log) |
| 4 | A2重測1 | 墊子 | 中斷 | 63 | 18 | [逐步](mat/trial_02_retry01/evaluation.csv) · [尺量](mat/trial_02_retry01/measurement.csv) · [摘要](mat/trial_02_retry01/summary.json) · [通訊](mat/trial_02_retry01/protocol.log) |
| 5 | A2重測2 | 墊子 | 完成 | 100 | 24 | [逐步](mat/trial_02_retry02/evaluation.csv) · [尺量](mat/trial_02_retry02/measurement.csv) · [摘要](mat/trial_02_retry02/summary.json) · [通訊](mat/trial_02_retry02/protocol.log) |
| 6 | A3 | 墊子 | 完成 | 100 | 24 | [逐步](mat/trial_03/evaluation.csv) · [尺量](mat/trial_03/measurement.csv) · [摘要](mat/trial_03/summary.json) · [通訊](mat/trial_03/protocol.log) |
| 7 | A4 | 墊子 | 中斷 | 99 | 未記錄 | [逐步](mat/trial_04/evaluation.csv) · [尺量](mat/trial_04/measurement.csv) · [摘要](mat/trial_04/summary.json) · [通訊](mat/trial_04/protocol.log) |
| 8 | A4重測1 | 墊子 | 中斷 | 91 | 23 | [逐步](mat/trial_04_retry01/evaluation.csv) · [尺量](mat/trial_04_retry01/measurement.csv) · [摘要](mat/trial_04_retry01/summary.json) · [通訊](mat/trial_04_retry01/protocol.log) |
| 9 | A4重測2 | 墊子 | 完成 | 100 | 25 | [逐步](mat/trial_04_retry02/evaluation.csv) · [尺量](mat/trial_04_retry02/measurement.csv) · [摘要](mat/trial_04_retry02/summary.json) · [通訊](mat/trial_04_retry02/protocol.log) |
| 10 | B1重測1 | 磁磚 | 完成 | 100 | 0 | [逐步](tile/trial_01_retry01/evaluation.csv) · [尺量](tile/trial_01_retry01/measurement.csv) · [摘要](tile/trial_01_retry01/summary.json) · [通訊](tile/trial_01_retry01/protocol.log) |
| 11 | B2 | 磁磚 | 完成 | 100 | 0 | [逐步](tile/trial_02/evaluation.csv) · [尺量](tile/trial_02/measurement.csv) · [摘要](tile/trial_02/summary.json) · [通訊](tile/trial_02/protocol.log) |
| 12 | B3 | 磁磚 | 完成 | 100 | 0 | [逐步](tile/trial_03/evaluation.csv) · [尺量](tile/trial_03/measurement.csv) · [摘要](tile/trial_03/summary.json) · [通訊](tile/trial_03/protocol.log) |
| 13 | B4 | 磁磚 | 完成 | 100 | 0 | [逐步](tile/trial_04/evaluation.csv) · [尺量](tile/trial_04/measurement.csv) · [摘要](tile/trial_04/summary.json) · [通訊](tile/trial_04/protocol.log) |

## 怎麼讀這份資料？

- A 是墊子，B 是磁磚。編號沿用計畫，重測另存，沒有蓋掉原來的資料。尺量是現場約數，空白表示沒有紀錄。
- 測距變化只加總有效步，無法代替尺量。原連線未確認 OFF 的試次請一併看現場紀錄，A4 首次在重連後才確認停機。
- 逐步 CSV、尺量 CSV 和通訊紀錄逐位元保留。現場總表改用封存路徑，摘要以 duration_s 表示耗時，事件的 elapsed_s 是從試次開始算起的秒數。原始時間和時區只保留在本機。
- 校驗清單涵蓋 52 個試次檔和兩張總表，路徑相對於本目錄。原始檔與封存副本各自計算 SHA-256。
