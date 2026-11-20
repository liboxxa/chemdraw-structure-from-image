<#
.SYNOPSIS
    One-time environment setup + health check for the
    chemdraw-structure-from-image skill.

.DESCRIPTION
    Creates a private Python virtual environment (RDKit required, DECIMER
    optional) under %LOCALAPPDATA%\chemdraw-structure\venv, and reports where
    ChemDraw 22 and its ACS Document 1996 style sheet live.

.PARAMETER Check
    Only print the detected environment as JSON, do not install anything.

.PARAMETER WithOcr
    Also install DECIMER so images can be transcribed without a vision model
    (~1.5 GB of dependencies and model weights, CPU inference).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File setup.ps1
    powershell -ExecutionPolicy Bypass -File setup.ps1 -WithOcr
#>
[CmdletBinding()]
param(
    [switch]$Check,
    [switch]$WithOcr
)

$ErrorActionPreference = 'Stop'
$VenvDir = Join-Path $env:LOCALAPPDATA 'chemdraw-structure\venv'
$VenvPy = Join-Path $VenvDir 'Scripts\python.exe'

function Get-SystemPython {
    $candidates = @()
    $listing = & cmd /c "py -0p 2>nul"
    foreach ($line in @($listing)) {
        if ("$line" -match '-V:(3\.1[0-3])\s+(\S.*?)\s*$') {
            $candidates += $matches[2].Trim()
        }
    }
    foreach ($p in @(
            'C:\Python313\python.exe',
            "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
            'C:\Python312\python.exe',
            "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
            'C:\Python311\python.exe',
            "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
            'C:\Python310\python.exe',
            "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe")) {
        if (Test-Path $p) { $candidates += $p }
    }
    foreach ($c in $candidates) { if (Test-Path $c) { return $c } }
    return $null
}

function Get-ChemDrawExe {
    $keys = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    foreach ($k in $keys) {
        $hit = Get-ItemProperty $k -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -match 'ChemDraw|ChemOffice' -and $_.InstallLocation } |
            ForEach-Object {
                $p = Join-Path $_.InstallLocation 'ChemDraw\ChemDraw.exe'
                if (Test-Path $p) { $p }
            } | Select-Object -First 1
        if ($hit) { return $hit }
    }
    foreach ($p in @(
            'C:\Program Files\PerkinElmerInformatics\ChemOffice2022\ChemDraw\ChemDraw.exe',
            'D:\Program Files\PerkinElmerInformatics\ChemOffice2022\ChemDraw\ChemDraw.exe',
            'C:\Program Files\PerkinElmerInformatics\ChemOffice2021\ChemDraw\ChemDraw.exe')) {
        if (Test-Path $p) { return $p }
    }
    return $null
}

function Get-AcsStyleSheet {
    $base = Join-Path $env:ProgramData 'PerkinElmerInformatics'
    if (-not (Test-Path $base)) { return $null }
    $hit = Get-ChildItem $base -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        $p = Join-Path $_.FullName 'ChemDraw\ChemDraw Items\ACS Document 1996.cds'
        if (Test-Path $p) { $p }
    } | Select-Object -First 1
    return $hit
}

function Invoke-PythonProbe([string]$py, [string]$code) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $py -c $code 2>&1 | Out-String
        return [pscustomobject]@{ code = $LASTEXITCODE; out = $out.Trim() }
    }
    catch { return [pscustomobject]@{ code = 1; out = '' } }
    finally { $ErrorActionPreference = $old }
}

function Get-EnvReport {
    $report = [ordered]@{}
    $report.chemdraw = Get-ChemDrawExe
    $report.acs = Get-AcsStyleSheet
    $report.venv = if (Test-Path $VenvPy) { $VenvPy } else { $null }
    $py = if (Test-Path $VenvPy) { $VenvPy } else { Get-SystemPython }
    $report.python = $py
    $report.rdkit = $null
    $report.decimer = $null
    if ($py) {
        $rd = Invoke-PythonProbe $py "import rdkit; print(rdkit.__version__)"
        if ($rd.code -eq 0) { $report.rdkit = ($rd.out -split "`r?`n" | Select-Object -Last 1) }
        $env:PYSTOW_HOME = Join-Path $env:LOCALAPPDATA 'chemdraw-structure\pystow'
        $dc = Invoke-PythonProbe $py "import DECIMER; print('yes')"
        if ($dc.code -eq 0 -and $dc.out -match 'yes') { $report.decimer = 'yes' }
    }
    $report.ok = [bool]($report.chemdraw -and $report.acs -and $report.rdkit)
    return $report
}

if ($Check) {
    Get-EnvReport | ConvertTo-Json -Compress
    exit 0
}

if (-not (Test-Path $VenvPy)) {
    $sys = Get-SystemPython
    if (-not $sys) {
        throw 'No Python 3.10-3.12 found. Install Python from python.org (tick "Add to PATH") and rerun.'
    }
    Write-Host "Creating venv with $sys"
    & $sys -m venv $VenvDir
}

& $VenvPy -m pip install --upgrade pip --quiet
& $VenvPy -m pip install rdkit --quiet
if ($WithOcr) {
    Write-Host 'Installing DECIMER (large download, be patient)...'
    & $VenvPy -m pip install decimer --quiet
}

Get-EnvReport | ConvertTo-Json -Compress
exit 0