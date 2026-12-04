# EXP007 純策略測試

已完成一輪並封存。[EXP007 報告](REPORT.md)每輪使用 EXP006 的最終 Checkpoint，執行 100 步。測試模式將探索率設為 0，只在最高 Q 值並列時隨機挑選。程式只讀取 Checkpoint，測試時不更新 Q 值。

## PowerShell 啟動指令

從 TinyGait 根目錄執行。開始前請完成[實機安全確認](../../../README.md#實機安全)，確認輪胎、地面、供電和場地邊界，並全程監督。指令會產生本輪獨立的 CSV 和計時 JSON。

```powershell
$esp32Host = Read-Host '輸入 ESP32-S3 的主機位址'
if ([string]::IsNullOrWhiteSpace($esp32Host)) { throw '請輸入主機位址' }

$checkpoint = './experiments/v0.3.0/EXP006_action_space_optimization/checkpoint.json'
$expectedHash = '2db218923957d1d7dd642af7a767782c5ac18d2727523f5d7097a143727d1968'
if ((Get-FileHash -LiteralPath $checkpoint -Algorithm SHA256 -ErrorAction Stop).Hash -ne $expectedHash) {
    throw 'EXP006 Checkpoint 的 SHA-256 與封存紀錄不符'
}

$runDir = './runs/v0.3.0/EXP007'
New-Item -ItemType Directory -Path $runDir -Force -ErrorAction Stop | Out-Null
$trial = (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '-' + [guid]::NewGuid().ToString('N')
$csv = Join-Path $runDir "evaluation_$trial.csv"
$timing = Join-Path $runDir "timing_$trial.json"
$start = Get-Date
$clock = [System.Diagnostics.Stopwatch]::StartNew()
$exitCode = $null
try {
    python ./versions/v0.3.0/train.py --host $esp32Host --tcp-port 8765 --mode test --episodes 1 --steps 100 --safe-range-confirmed --qtable $checkpoint --csv $csv
    $exitCode = $LASTEXITCODE
} finally {
    $clock.Stop()
    $end = Get-Date
    [ordered]@{
        started_at = $start.ToString('o')
        ended_at = $end.ToString('o')
        elapsed_seconds = [math]::Round($clock.Elapsed.TotalSeconds, 3)
        exit_code = $exitCode
        csv = Split-Path -Leaf $csv
    } | ConvertTo-Json | Out-File -LiteralPath $timing -Encoding utf8 -NoClobber -ErrorAction Stop
}
if ((Get-FileHash -LiteralPath $checkpoint -Algorithm SHA256 -ErrorAction Stop).Hash -ne $expectedHash) {
    throw '測試後 Checkpoint 的 SHA-256 不符，請保留紀錄並停止重跑'
}
if ($exitCode -ne 0) { throw "本輪未正常完成（結束碼：$exitCode），請保留輸出與中止原因" }
```

CSV 保留動作、姿態、測距、獎勵和週期診斷。計時涵蓋 Python 指令的整段執行，包括連線、回 HOME 和關閉馬達。若要計算實際速度，請另外用影片或量尺記錄機體位移與運動時間。每輪從同一實體起點出發，若需調整車體或遇到輪胎異常，記錄當時步號與原因。
