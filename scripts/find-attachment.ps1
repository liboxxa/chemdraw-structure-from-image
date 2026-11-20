<#
.SYNOPSIS
    Resolve the image the user just pasted/attached in the chat into a real file path.

.DESCRIPTION
    The DSH chat stores pasted images as %TEMP%\codex-clipboard-*.png and uploaded
    attachments in %DSH_HOME%\attachments\v1\objects\<sha256>. This script finds the
    newest image among those locations (within -Minutes) so scripts from this skill
    can consume it, optionally copying it next to the output with a proper extension.

.PARAMETER Minutes
    Only consider files modified in the last N minutes (default 30).

.PARAMETER OutDir
    Copy the resolved image into this directory (as attachment_<timestamp>.<ext>)
    and return the copy instead of the volatile original.

.EXAMPLE
    powershell -File find-attachment.ps1 -OutDir .\out
    # {"ok":true,"path":"...attachment_20261120_174500.png","source":"clipboard",...}
#>
[CmdletBinding()]
param(
    [int]$Minutes = 30,
    [string]$OutDir
)

$ErrorActionPreference = 'Stop'

function Get-ImageKind([string]$path) {
    try {
        $fs = [System.IO.File]::OpenRead($path)
        try {
            $buf = New-Object byte[] 12
            $n = $fs.Read($buf, 0, 12)
        }
        finally { $fs.Dispose() }
    }
    catch { return $null }
    if ($n -lt 4) { return $null }
    if ($buf[0] -eq 0x89 -and $buf[1] -eq 0x50 -and $buf[2] -eq 0x4E -and $buf[3] -eq 0x47) { return 'png' }
    if ($buf[0] -eq 0xFF -and $buf[1] -eq 0xD8 -and $buf[2] -eq 0xFF) { return 'jpg' }
    if ($buf[0] -eq 0x47 -and $buf[1] -eq 0x49 -and $buf[2] -eq 0x46) { return 'gif' }
    if ($buf[0] -eq 0x42 -and $buf[1] -eq 0x4D) { return 'bmp' }
    if ($n -ge 12 -and $buf[0] -eq 0x52 -and $buf[1] -eq 0x49 -and $buf[2] -eq 0x46 -and $buf[3] -eq 0x46 -and
        $buf[8] -eq 0x57 -and $buf[9] -eq 0x45 -and $buf[10] -eq 0x42 -and $buf[11] -eq 0x50) { return 'webp' }
    return $null
}

$since = (Get-Date).AddMinutes(-1 * $Minutes)
$candidates = New-Object System.Collections.Generic.List[object]

# 1) images pasted into the chat window
$temp = [System.IO.Path]::GetTempPath()
Get-ChildItem -LiteralPath $temp -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match 'clipboard|paste|screenshot' -and $_.LastWriteTime -ge $since } |
    ForEach-Object {
        $kind = Get-ImageKind $_.FullName
        if ($kind) {
            $candidates.Add([pscustomobject]@{ Path = $_.FullName; Kind = $kind; Time = $_.LastWriteTime; Source = 'clipboard' })
        }
    }

# 2) attachments uploaded through the chat (content-addressed store)
$dshHome = if ($env:DSH_HOME) { $env:DSH_HOME } else { Join-Path $env:USERPROFILE '.dsh' }
$store = Join-Path $dshHome 'attachments'
if (Test-Path -LiteralPath $store) {
    Get-ChildItem -LiteralPath $store -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -ge $since -and $_.Length -gt 1024 } |
        ForEach-Object {
            $kind = Get-ImageKind $_.FullName
            if ($kind) {
                $candidates.Add([pscustomobject]@{ Path = $_.FullName; Kind = $kind; Time = $_.LastWriteTime; Source = 'attachment' })
            }
        }
}

if ($candidates.Count -eq 0) {
    [ordered]@{ ok = $false; error = "no image pasted/attached in the last $Minutes minutes" } | ConvertTo-Json -Compress
    exit 1
}

$best = $candidates | Sort-Object Time -Descending | Select-Object -First 1
$path = $best.Path

if ($OutDir) {
    $OutDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
    if (-not (Test-Path -LiteralPath $OutDir)) { New-Item -ItemType Directory -Force -Path $OutDir | Out-Null }
    $copy = Join-Path $OutDir ('attachment_' + $best.Time.ToString('yyyyMMdd_HHmmss') + '.' + $best.Kind)
    Copy-Item -LiteralPath $path -Destination $copy -Force
    $path = $copy
}

[ordered]@{
    ok       = $true
    path     = $path
    original = $best.Path
    source   = $best.Source
    kind     = $best.Kind
    time     = $best.Time.ToString('s')
    bytes    = (Get-Item -LiteralPath $best.Path).Length
} | ConvertTo-Json -Compress
