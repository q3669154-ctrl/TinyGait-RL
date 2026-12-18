# v0.5.0｜換個地面，還走得動嗎？

上次小車在墊子上每 100 步大約走了 23～24 公分。換到磁磚上，手臂推地時會不會打滑？這次先把動作、速度和評分表都固定，只換地面，分別是原本的瑜珈墊跟磁磚地板。

[EXP012 實驗計畫與輪次表](../../experiments/v0.5.0/EXP012_surface_generalization/README.md) · [EXP011 歷史結果](../../experiments/v0.4.0/EXP011_recovered_policy/REPORT.md)

[EXP012 實驗報告](../../experiments/v0.5.0/EXP012_surface_generalization/REPORT.md)｜兩種地面各跑完四輪，每輪 100 步。墊子上每輪前進約 24～25 公分，磁磚上四輪都量到 0 公分。報告也記下了另外五次中斷的原因。

從專案根目錄可離線檢查，不連線、不驅動馬達。

```powershell
python -B .\versions\v0.5.0\test_exp012.py -v
python -B .\versions\v0.5.0\evaluate_exp012.py --help
```
