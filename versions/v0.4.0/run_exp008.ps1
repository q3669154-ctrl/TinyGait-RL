param(
    [ValidateSet('Connect', 'Static', 'Distance30', 'Distance60', 'Pose', 'Cycle', 'Batch', 'Analyze')]
    [string]$Mode = 'Connect',
    [string]$TargetIp,
    [ValidateRange(1, 65535)][int]$TcpPort = 8765,
    [ValidateRange(0.001, 250)][double]$NearCm = 30,
    [ValidateRange(0.001, 250)][double]$FarCm = 60,
    [string]$InputCsv,
    [switch]$SafeRangeConfirmed
)

$ErrorActionPreference = 'Stop'
$tool = Join-Path $PSScriptRoot 'sensor_diagnostic.py'
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$run = Join-Path $project 'runs/v0.4.0/EXP008'
$trial = [guid]::NewGuid().ToString('N')

function Invoke-Diagnostic {
    param([string[]]$Cli)
    & python $tool @Cli
    if ($LASTEXITCODE -ne 0) {
        throw "EXP008 $($Cli[0]) 失敗（結束碼 $LASTEXITCODE），已停止批次；保留已寫入的 CSV。"
    }
}

if ($Mode -eq 'Analyze') {
    if ([string]::IsNullOrWhiteSpace($InputCsv)) { throw '分析需要 -InputCsv' }
    Invoke-Diagnostic -Cli @('analyze', '--input', $InputCsv)
    return
}

if (-not $PSBoundParameters.ContainsKey('TargetIp')) {
    $TargetIp = Read-Host '輸入 ESP32-S3 的 IPv4 位址'
}
$octet = '(?:0|[1-9][0-9]{0,2})'
if ($TargetIp -notmatch "\A$octet(?:\.$octet){3}\z" -or
    @($TargetIp.Split('.') | Where-Object { [int]$_ -gt 255 }).Count -gt 0) {
    throw '請輸入有效的 IPv4 位址，勿包含空白、連接埠、網址或占位文字。'
}
if ($Mode -in @('Pose', 'Cycle', 'Batch') -and -not $SafeRangeConfirmed) {
    throw '姿態、循環與批次模式須先確認實機安全範圍，再加上 -SafeRangeConfirmed。'
}

Write-Host "TCP 目標：${TargetIp}:$TcpPort"
$connection = @('--host', $TargetIp, '--tcp-port', "$TcpPort")
Invoke-Diagnostic -Cli (@('connect') + $connection)
if ($Mode -eq 'Connect') { return }

$measurement = $connection + @('--interval', '0.25', '--trial', $trial)
$sampling = $measurement + @('--samples', '200')
$pose = $measurement + @('--upper', '1500', '--lower', '1700', '--safe-range-confirmed')
if ($Mode -in @('Static', 'Batch')) {
    Invoke-Diagnostic -Cli (@('static') + $sampling + @('--conditions', '靜止基線', '--csv', (Join-Path $run "static_$trial.csv")))
}
if ($Mode -in @('Distance30', 'Batch')) {
    if ($Mode -eq 'Batch') { [void](Read-Host "調整並尺量近距離 $NearCm cm 後，按 Enter 繼續") }
    $cm = $NearCm.ToString([Globalization.CultureInfo]::InvariantCulture)
    Invoke-Diagnostic -Cli (@('static') + $sampling + @('--reference-cm', $cm, '--conditions', '近距離尺量', '--csv', (Join-Path $run "distance30_$trial.csv")))
}
if ($Mode -in @('Distance60', 'Batch')) {
    if ($Mode -eq 'Batch') { [void](Read-Host "調整並尺量遠距離 $FarCm cm 後，按 Enter 繼續") }
    $cm = $FarCm.ToString([Globalization.CultureInfo]::InvariantCulture)
    Invoke-Diagnostic -Cli (@('static') + $sampling + @('--reference-cm', $cm, '--conditions', '遠距離尺量', '--csv', (Join-Path $run "distance60_$trial.csv")))
}
if ($Mode -eq 'Pose') {
    Invoke-Diagnostic -Cli (@('pose') + $pose + @('--samples', '200', '--conditions', '固定位置姿態', '--csv', (Join-Path $run "pose_$trial.csv")))
}
if ($Mode -in @('Cycle', 'Batch')) {
    if ($Mode -eq 'Batch') { [void](Read-Host '確認循環試次的起始位置與場地安全後，按 Enter 繼續') }
    Invoke-Diagnostic -Cli (@('cycle') + $pose + @('--actions', '2', '3', '--cycles', '10', '--conditions', '下軸雙步循環', '--csv', (Join-Path $run "cycle_$trial.csv")))
}
