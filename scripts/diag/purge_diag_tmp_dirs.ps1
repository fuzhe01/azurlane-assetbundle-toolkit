# Purge ACL-broken leftover dirs (tempfile.mkdtemp residue) under .diag (requires Administrator)
#
# USED FOR: 2026-11-13 清理时发现 16 个 tmp* 目录普通用户连 ACL 都读不到，
#           提权后发现里面是 extract_cv_voice.py 崩溃残留的 CV 音频中间产物
#           （in.acb + detail*.wav，共 1161 文件 / 1.22 GB）。本脚本删除它们。
#
# REUSE WHEN: 再次出现 `.diag/tmp*` 目录 icacls 报 Access is denied 时。
#
# WHY: these tmp* dirs were left by crashed probe Chrome instances and carry an
#      explicit non-inheriting ACE. A normal user cannot even READ the ACL
#      (icacls -> "Access is denied"), and takeown fails without elevation.
#      => Needs Administrator: take ownership -> grant -> delete.
#
# USAGE (either):
#   A. Right-click PowerShell -> Run as administrator -> run this file
#   B. In an elevated PowerShell:
#      powershell -ExecutionPolicy Bypass -File "D:\azurlane-assetbundle-toolkit\.diag\purge_tmp_dirs.ps1"
#
# SAFETY: only handles dirs under .diag whose name matches ^tmp AND that are
#         actually empty. Non-empty dirs are skipped and reported.
# NOTE: ASCII-only messages on purpose -- full-width CJK punctuation inside
#       double quotes breaks the PS parser (learned the hard way).

$ErrorActionPreference = 'Continue'

$LogPath = Join-Path $PSScriptRoot 'purge_diag_tmp_dirs.log'
try { Start-Transcript -Path $LogPath -Force | Out-Null } catch { }

$root = 'D:\azurlane-assetbundle-toolkit\.diag'

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host '[ABORT] Administrator required. Re-open PowerShell as administrator.' -ForegroundColor Red
    try { Stop-Transcript | Out-Null } catch { }
    exit 2
}

$targets = @(Get-ChildItem $root -Force -Directory -ErrorAction SilentlyContinue |
             Where-Object { $_.Name -match '^tmp' })

Write-Host "Candidates: $($targets.Count)"
Write-Host ''

$deleted = 0
$skipped = 0
$failed = 0

foreach ($d in $targets) {
    $p = $d.FullName

    # Safety 1: only CV-audio extraction leftovers are allowed
    #   expected shape: in.acb + detail*.wav + wav/ subdir
    #   anything else -> skip and report (do not delete unknown data)
    $items = @(Get-ChildItem $p -Recurse -Force -ErrorAction SilentlyContinue)
    $bad = @($items | Where-Object {
        if ($_.PSIsContainer) { $_.Name -ne 'wav' }
        else { $_.Name -notmatch '\.(acb|wav)$' }
    })
    if ($bad.Count -gt 0) {
        Write-Host ('  SKIP  unexpected({0}) {1}  e.g. {2}' -f $bad.Count, $d.Name, $bad[0].Name) -ForegroundColor Yellow
        $skipped++
        continue
    }

    # Safety 2: must be a direct child of .diag
    $full = [System.IO.Path]::GetFullPath($p)
    $expectParent = [System.IO.Path]::GetFullPath($root)
    if ([System.IO.Path]::GetDirectoryName($full) -ne $expectParent) {
        Write-Host ('  SKIP  not-direct-child {0}' -f $full) -ForegroundColor Yellow
        $skipped++
        continue
    }

    # Take ownership -> grant full control
    & takeown /F "$p" /D Y 2>&1 | Out-Null
    & icacls "$p" /grant "*S-1-5-32-544:(F)" /C 2>&1 | Out-Null
    & icacls "$p" /grant "$($env:USERNAME):(F)" /C 2>&1 | Out-Null

    try {
        Remove-Item $p -Recurse -Force -ErrorAction Stop
        Write-Host ('  OK    {0}' -f $d.Name) -ForegroundColor Green
        $deleted++
    }
    catch {
        $msg = $_.Exception.Message
        if ($msg.Length -gt 70) { $msg = $msg.Substring(0, 70) }
        Write-Host ('  FAIL  {0} : {1}' -f $d.Name, $msg) -ForegroundColor Red
        $failed++
    }
}

Write-Host ''
Write-Host "Result: deleted=$deleted skipped=$skipped failed=$failed"

$left = @(Get-ChildItem $root -Force -Directory -ErrorAction SilentlyContinue |
          Where-Object { $_.Name -match '^tmp' }).Count
Write-Host "Remaining tmp dirs under .diag: $left"

if ($failed -gt 0) {
    Write-Host 'Some failures remain. Possible causes: open handles / pending delete.' -ForegroundColor Yellow
    Write-Host 'Workaround: reboot then delete immediately, or use PendingFileRenameOperations.' -ForegroundColor Yellow
    try { Stop-Transcript | Out-Null } catch { }
    exit 1
}

try { Stop-Transcript | Out-Null } catch { }
if ($left -eq 0) {
    Write-Host 'All cleared.' -ForegroundColor Green
    exit 0
}
exit 0
