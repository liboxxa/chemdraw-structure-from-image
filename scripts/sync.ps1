<#
.SYNOPSIS
    Publish the current state of this skill to its GitHub repository.

.DESCRIPTION
    Mirrors this skill folder into the local clone of
    https://github.com/liboxxa/chemdraw-structure-from-image, commits any change
    and pushes it to main. Run it after every edit of SKILL.md / REFERENCE.md /
    README.md / scripts/*.

    The target clone can be given with -RepoPath, with the CHEM_DRAW_SKILL_REPO
    environment variable, or defaults to the author's working copy below.

.PARAMETER Message
    Commit message. Defaults to "sync skill: <yyyy-MM-dd HH:mm>".

.PARAMETER RepoPath
    Local clone of the skill repository (the folder that contains .git).

.PARAMETER Check
    Only report whether the skill folder differs from the clone; do not commit.

.EXAMPLE
    powershell -File sync.ps1 -Message "feat: new option"
    powershell -File sync.ps1 -Check
#>
[CmdletBinding()]
param(
    [string]$Message,
    [string]$RepoPath,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$skillDir = Split-Path -Parent $PSScriptRoot

if (-not $RepoPath) { $RepoPath = $env:CHEM_DRAW_SKILL_REPO }
if (-not $RepoPath) {
    $RepoPath = Join-Path $env:USERPROFILE 'Documents\deepseek-harness\default-workspace\repo-chemdraw'
}
if (-not (Test-Path -LiteralPath (Join-Path $RepoPath '.git'))) {
    [ordered]@{ ok = $false; error = "no git clone at $RepoPath (pass -RepoPath or set CHEM_DRAW_SKILL_REPO)" } | ConvertTo-Json -Compress
    exit 1
}
$RepoPath = (Resolve-Path -LiteralPath $RepoPath).Path

if (-not $Message) { $Message = 'sync skill: ' + (Get-Date -Format 'yyyy-MM-dd HH:mm') }

function Invoke-Git {
    param([string[]]$GitArgs)
    # native tools write progress/warnings to stderr; that must not abort the script
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & git -C $RepoPath @GitArgs 2>&1
        $code = $LASTEXITCODE
        $text = (($out | ForEach-Object { "$_" }) -join "`n").Trim()
    }
    finally { $ErrorActionPreference = $prev }
    return [pscustomobject]@{ code = $code; out = $text }
}

# 1) mirror skill -> clone (keeps .git and .gitignore of the clone)
$rc = & robocopy $skillDir $RepoPath /MIR /XD .git /XF .gitignore /NFL /NDL /NJH /NJS /NP 2>&1
$mirrorCode = $LASTEXITCODE
if ($mirrorCode -ge 8) {
    [ordered]@{ ok = $false; error = "robocopy failed ($mirrorCode): $($rc -join ' ')" } | ConvertTo-Json -Compress
    exit 1
}

# 2) anything to commit?
$status = Invoke-Git @('status', '--porcelain')
if (-not $status.out) {
    $head = Invoke-Git @('rev-parse', '--short', 'HEAD')
    [ordered]@{ ok = $true; changed = $false; commit = $head.out; message = 'already up to date' } | ConvertTo-Json -Compress
    exit 0
}

if ($Check) {
    [ordered]@{ ok = $true; changed = $true; diff = ($status.out -split "`n" | Select-Object -First 40) } | ConvertTo-Json -Compress
    exit 0
}

# 3) commit + push
$add = Invoke-Git @('add', '-A')
if ($add.code -ne 0) {
    [ordered]@{ ok = $false; error = "git add failed: $($add.out)" } | ConvertTo-Json -Compress
    exit 1
}
$commit = Invoke-Git @('-c', 'user.name=liboxxa', '-c', 'user.email=2583036483@qq.com', 'commit', '-m', $Message)
if ($commit.code -ne 0) {
    [ordered]@{ ok = $false; error = "git commit failed: $($commit.out)" } | ConvertTo-Json -Compress
    exit 1
}
$push = Invoke-Git @('push', 'origin', 'main')
if ($push.code -ne 0) {
    [ordered]@{ ok = $false; error = "git push failed: $($push.out)" } | ConvertTo-Json -Compress
    exit 1
}

$sha = Invoke-Git @('rev-parse', '--short', 'HEAD')
$remote = Invoke-Git @('rev-parse', '--short', 'origin/main')
[ordered]@{
    ok      = $true
    changed = $true
    commit  = $sha.out
    remote  = $remote.out
    message = $Message
    repo    = 'https://github.com/liboxxa/chemdraw-structure-from-image'
} | ConvertTo-Json -Compress
