# 跑一轮自检并按 PID 精确读标题（零 CDP）
#
# 用法: .\scripts\diag\run_selftest.ps1 <skin> [sleepSec]
#   例: .\scripts\diag\run_selftest.ps1 pizibao_2 78
#
# ⚠️ 2026-12-12：页面上可能同时存在多个 SELFTEST 窗口（别的会话/审核子代理起的 Edge
#   不会自清，标题里同样含 SELFTEST 且是旧脚本的）。
#   ⇒ 本脚本：① 先杀掉**所有** SELFTEST 窗口 ② 起本次实例 ③ 记下主进程 PID
#     ④ 用 read_selftest_title.ps1 -ProcId 精确读 ⑤ 按 profile 名强杀 + 删 profile。
param(
  [Parameter(Mandatory=$true)][string]$Skin,
  [int]$SleepSec = 78
)

$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$prof = Join-Path $env:TEMP ("azdiag\st_" + $Skin + "_" + (Get-Random))
New-Item -ItemType Directory -Force -Path $prof | Out-Null

# ① 清掉所有 SELFTEST 窗口（别的会话留下的）
Get-Process msedge -ErrorAction SilentlyContinue |
  Where-Object { $_.MainWindowTitle -like '*SELFTEST*' } |
  ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 3

$url = "http://127.0.0.1:8777/gallery_v2/index.html?ship=$Skin&selftest=1"
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
Start-Process -FilePath $edge -ArgumentList `
  "--user-data-dir=$prof","--no-first-run","--disable-extensions","--new-window",`
  "--disable-session-crashed-bubble",$url | Out-Null

Start-Sleep -Seconds $SleepSec

# ③ 找本次实例的主进程 PID（按 profile 名匹配命令行）
$main = Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" |
  Where-Object { $_.CommandLine -match [regex]::Escape($prof) -and $_.CommandLine -notmatch '--type=' } |
  Select-Object -First 1

if ($main) {
  Write-Host ("MAIN_PID=" + $main.ProcessId)
  & (Join-Path $PSScriptRoot 'read_selftest_title.ps1') -ProcId $main.ProcessId
} else {
  Write-Host "MAIN_PID=NONE（实例未起或已退出）"
  & (Join-Path $PSScriptRoot 'read_selftest_title.ps1')
}

# ⑤ 收尾：按 profile 名强杀 + 删 profile
Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" |
  Where-Object { $_.CommandLine -match [regex]::Escape($prof) } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 3
Remove-Item -Recurse -Force $prof -ErrorAction SilentlyContinue
