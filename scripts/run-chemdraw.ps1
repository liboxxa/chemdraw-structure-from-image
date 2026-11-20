<#
.SYNOPSIS
    Drive the locally installed ChemDraw (22.x) through its COM automation
    interface: open a CDXML drawing, apply the ACS Document 1996 style sheet,
    and save only the editable ChemDraw (.cdx) original and PNG preview.

.DESCRIPTION
    Requires ChemDraw to be installed and activated for the current user.
    Exported test documents close by default. Pass -KeepOpen only for the
    final document the user needs to inspect or edit.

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
    [switch]$Close,
    [switch]$KeepOpen
)

$ErrorActionPreference = 'Stop'
if ($Close -and $KeepOpen) { throw 'Choose either -Close or -KeepOpen.' }
$Close = -not $KeepOpen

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
$result = $null
$documentClosed = $false
$applicationQuit = $false
$remainingDocuments = $null
$cleanupError = $null
$initialDocuments = $app.Documents
$initialDocumentCount = $initialDocuments.Count
try {
    $doc = $app.Documents.Open($src)
    if (-not $doc) { throw "ChemDraw could not open $src (is the file a valid CDXML?)" }

    if (-not $NoAcs -and $acs) {
        $bytes = [System.IO.File]::ReadAllBytes($acs)
        $doc.Settings.ApplySettings('chemical/x-cdx', $bytes)
    }

    $outCdx = Join-Path $OutDir ($base + '.cdx')
    $outPng = Join-Path $OutDir ($base + '.png')
    $outMol = Join-Path $OutDir ($base + '_roundtrip.mol')
    $outAudit = Join-Path $OutDir ($base + '_audit.cdxml')
    foreach ($f in @($outCdx, $outPng, $outMol)) {
        if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force }
    }

    $doc.SaveAs($outCdx)
    $pngError = $null
    try { $doc.SaveAs($outPng) } catch { $pngError = $_.Exception.Message }
    # Internal verification artifact; the caller deletes it after validation.
    $molError = $null
    try { $doc.SaveAs($outMol) } catch { $molError = $_.Exception.Message }
    if (-not (Test-Path -LiteralPath $outCdx)) { throw "ChemDraw did not create $outCdx" }
    if (-not (Test-Path -LiteralPath $outPng)) { throw "ChemDraw did not create ${outPng}: $pngError" }
    if (-not (Test-Path -LiteralPath $outMol)) { throw "ChemDraw did not create verification molfile: ${molError}" }
    # Warning messages are serialized on CDXML objects even when the COM
    # collection exposes only a count. Keep the evidence if anything warns.
    $warningDetails = @()
    $auditError = $null
    try {
        $doc.SaveAs($outAudit)
        [xml]$auditXml = Get-Content -LiteralPath $outAudit -Raw -Encoding UTF8
        $warningDetails = @($auditXml.SelectNodes('//*[@Warning]') | ForEach-Object {
            [ordered]@{ id = $_.GetAttribute('id'); message = $_.GetAttribute('Warning') }
        })
    } catch { $auditError = $_.Exception.Message }

    $result = [ordered]@{
        ok       = $true
        chemdraw = $exe
        acs      = $acs
        cdx      = $outCdx
        png      = if (Test-Path $outPng) { $outPng } else { $null }
        mol      = if (Test-Path $outMol) { $outMol } else { $null }
        atoms    = $doc.Atoms.Count
        bonds    = $doc.Bonds.Count
        warnings = $doc.NumChemicalWarnings
        warning_details = $warningDetails
        warning_audit_error = $auditError
        audit_cdxml = if (Test-Path -LiteralPath $outAudit) { $outAudit } else { $null }
        document_kept_open = [bool]$KeepOpen
    }
    if ($KeepOpen) { $doc.SaveAs($outCdx) }
}
catch {
    $result = [ordered]@{ ok = $false; error = $_.Exception.Message }
}
finally {
    if ($Close -and $doc) {
        try {
            $doc.Close()
            $documentClosed = $true
            # ChemDraw can defer removing a closed document until its COM
            # reference is released and the server processes the close event.
            if ([Runtime.InteropServices.Marshal]::IsComObject($doc)) {
                [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc)
            }
        } catch { $cleanupError = $_.Exception.Message }
    }
    if ($Close) {
        try {
            # Keep the COM collection in a variable before reading Count;
            # chaining can invoke PowerShell member enumeration instead.
            $remainingCollection = $app.Documents
            $remainingDocuments = $remainingCollection.Count
            if ($null -eq $remainingDocuments) { throw 'Could not verify remaining ChemDraw document count' }
            for ($attempt = 0; $attempt -lt 20 -and $remainingDocuments -gt $initialDocumentCount; $attempt++) {
                Start-Sleep -Milliseconds 100
                $remainingDocuments = $remainingCollection.Count
            }
            if ($remainingDocuments -eq 0) { $app.Quit(); $applicationQuit = $true }
        } catch { $cleanupError = $_.Exception.Message }
    }
}
$result.document_closed = $documentClosed
$result.application_quit = $applicationQuit
$result.remaining_documents = $remainingDocuments
$result.initial_documents = $initialDocumentCount
$result.cleanup_error = $cleanupError
if ($Close -and $doc -and -not $documentClosed) {
    $result.ok = $false
    $result.error = 'Export completed, but its ChemDraw document did not close: ' + $cleanupError
}
$result | ConvertTo-Json -Depth 6 -Compress
if (-not $result.ok) { exit 1 }
