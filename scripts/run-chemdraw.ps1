<#
.SYNOPSIS
    Drive the locally installed ChemDraw (22.x) through its COM automation
    interface: open a CDXML drawing, apply the ACS Document 1996 style sheet,
    and save ChemDraw (.cdx), CDXML, SVG and PNG copies.

.DESCRIPTION
    Requires ChemDraw to be installed and activated for the current user.
    The ChemDraw window is left open by default so the user can keep editing;
    pass -Close to quit the document when done.

.PARAMETER Cdxml
    Path to the CDXML file produced by chemdraw_cdxml.py.

.PARAMETER OutDir
    Directory for the outputs. Defaults to the folder of the input file.

.PARAMETER NoAcs
    Do not apply the ACS Document 1996 style sheet (the CDXML already carries
    ACS page/bond settings, so this is only a belt-and-braces step).

.PARAMETER Close
    Close the document and quit ChemDraw afterwards.

.EXAMPLE
    powershell -File run-chemdraw.ps1 -Cdxml .\aspirin.cdxml -OutDir .\out
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Cdxml,
    [string]$OutDir,
    [switch]$NoAcs,
    [switch]$Close
)

$ErrorActionPreference = 'Stop'

function Write-Json($obj) {
    $obj | ConvertTo-Json -Compress
}

function Find-ChemDraw {
    $candidates = New-Object System.Collections.Generic.List[string]
    $keys = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    foreach ($k in $keys) {
        Get-ItemProperty $k -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -match 'ChemDraw|ChemOffice' -and $_.InstallLocation } |
            ForEach-Object {
                $candidates.Add((Join-Path $_.InstallLocation 'ChemDraw\ChemDraw.exe'))
                $candidates.Add((Join-Path $_.InstallLocation 'ChemDraw.exe'))
            }
    }
    $candidates.Add('C:\Program Files\PerkinElmerInformatics\ChemOffice2022\ChemDraw\ChemDraw.exe')
    $candidates.Add('D:\Program Files\PerkinElmerInformatics\ChemOffice2022\ChemDraw\ChemDraw.exe')
    foreach ($c in $candidates) { if ($c -and (Test-Path $c)) { return $c } }
    $hit = Get-ChildItem 'C:\Program Files','C:\Program Files (x86)','D:\Program Files' -Filter 'ChemDraw.exe' -Recurse -Depth 4 -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($hit) { return $hit.FullName }
    throw 'ChemDraw.exe not found. Install ChemDraw 22 or edit Find-ChemDraw in this script.'
}

function Find-AcsStyleSheet {
    $roots = @($env:ProgramData) | Where-Object { $_ }
    foreach ($r in $roots) {
        $hit = Get-ChildItem (Join-Path $r 'PerkinElmerInformatics') -Directory -ErrorAction SilentlyContinue |
            ForEach-Object { Join-Path $_.FullName 'ChemDraw\ChemDraw Items\ACS Document 1996.cds' } |
            Where-Object { Test-Path $_ } | Select-Object -First 1
        if ($hit) { return $hit }
    }
    return $null
}

$src = (Resolve-Path -LiteralPath $Cdxml).Path
if (-not (Test-Path -LiteralPath $src)) { throw "Input not found: $src" }
if (-not $OutDir) { $OutDir = Split-Path -Parent $src }
$OutDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
if (-not (Test-Path -LiteralPath $OutDir)) { New-Item -ItemType Directory -Force -Path $OutDir | Out-Null }
$base = [System.IO.Path]::GetFileNameWithoutExtension($src)
$exe = Find-ChemDraw
$acs = Find-AcsStyleSheet

$app = New-Object -ComObject ChemDraw.Application
try { $app.Visible = $true } catch { }

$doc = $null
try {
    $doc = $app.Documents.Open($src)
    if (-not $doc) { throw "ChemDraw could not open $src (is the file a valid CDXML?)" }

    if (-not $NoAcs -and $acs) {
        $bytes = [System.IO.File]::ReadAllBytes($acs)
        $doc.Settings.ApplySettings('chemical/x-cdx', $bytes)
    }

    $outCdx = Join-Path $OutDir ($base + '.cdx')
    $outCdxml = Join-Path $OutDir ($base + '_acs.cdxml')
    $outSvg = Join-Path $OutDir ($base + '.svg')
    $outPng = Join-Path $OutDir ($base + '.png')
    $outMol = Join-Path $OutDir ($base + '_roundtrip.mol')
    foreach ($f in @($outCdx, $outCdxml, $outSvg, $outPng, $outMol)) {
        if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force }
    }

    $doc.SaveAs($outCdx)
    $doc.SaveAs($outCdxml)
    try { $doc.SaveAs($outSvg) } catch { }
    try { $doc.SaveAs($outPng) } catch { }
    try { $doc.SaveAs($outMol) } catch { }

    $result = [ordered]@{
        ok       = $true
        chemdraw = $exe
        acs      = $acs
        cdx      = $outCdx
        cdxml    = $outCdxml
        svg      = if (Test-Path $outSvg) { $outSvg } else { $null }
        png      = if (Test-Path $outPng) { $outPng } else { $null }
        mol      = if (Test-Path $outMol) { $outMol } else { $null }
        atoms    = $doc.Atoms.Count
        bonds    = $doc.Bonds.Count
        warnings = $doc.NumChemicalWarnings
    }
    Write-Json $result
}
catch {
    Write-Json ([ordered]@{ ok = $false; error = $_.Exception.Message })
    exit 1
}
finally {
    if ($Close -and $doc) { try { $doc.Close() } catch { } }
    if ($Close) {
        try { if ($app.Documents.Count -eq 0) { $app.Quit() } } catch { }
    }
}
