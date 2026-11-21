<#
.SYNOPSIS
    One-shot pipeline: structure image (or SMILES) -> ChemDraw drawing with
    ACS Document 1996 settings.

.DESCRIPTION
    Runs the three stages of the skill:
      1. (optional) recognise the image with DECIMER -> SMILES
      2. build an ACS-1996 CDXML drawing with RDKit coordinates
      3. open it in ChemDraw, apply the ACS style sheet, save .cdx/.cdxml/.svg/.png

    Prints a single JSON object describing every produced file.

.PARAMETER Image
    Structure image (PNG/JPG/TIFF). Requires the DECIMER extras (setup.ps1 -WithOcr).

.PARAMETER Smiles
    SMILES string, when the structure is already known or was read by a
    vision-capable model.

.PARAMETER Mol
    MDL molfile/SDF with 2D coordinates, alternative to -Smiles.

.PARAMETER Name
    Base file name for the outputs (default "structure").

.PARAMETER OutDir
    Output directory (default: current directory).

.PARAMETER Title
    Optional caption printed underneath the structure (e.g. "3a").

.PARAMETER Close
    Quit ChemDraw after saving instead of leaving the document open.

.EXAMPLE
    powershell -File draw.ps1 -Smiles "CC(=O)Oc1ccccc1C(=O)O" -Name aspirin -OutDir .\out
    powershell -File draw.ps1 -Image .\figure3a.png -Name 3a -OutDir .\out -Title "3a"
#>
[CmdletBinding(DefaultParameterSetName = 'Smiles')]
param(
    [Parameter(ParameterSetName = 'Image', Mandatory = $true)][string]$Image,
    [Parameter(ParameterSetName = 'Smiles', Mandatory = $true)][string]$Smiles,
    [Parameter(ParameterSetName = 'Mol', Mandatory = $true)][string]$Mol,
    [Parameter(ParameterSetName = 'SourceGraph', Mandatory = $true)][string]$SourceGraph,
    [string]$Name,
    [string]$OutDir,
    [string]$Title,
    [double]$BondLength = 14.4,
    [string]$Labels,
    [string]$DisplayGroups,
    [string]$SourceImage,
    [switch]$CoordGen,
    [switch]$Close,
    [switch]$KeepOpen,
    [switch]$KeepIntermediates,
    [int]$AttachmentMinutes = 30
)

$ErrorActionPreference = 'Stop'
$scripts = $PSScriptRoot
if ($Close -and $KeepOpen) { throw 'Choose either -Close or -KeepOpen.' }
if ($SourceImage -and $PSCmdlet.ParameterSetName -ne 'SourceGraph') {
    throw 'Image reproduction requires -SourceGraph. SMILES/database/MOL automatic layouts cannot be substituted for the supplied image.'
}

function Invoke-Json([string]$exe, [string[]]$argv) {
    $out = & $exe @argv 2>&1
    $text = ($out | Out-String).Trim()
    try { return $text | ConvertFrom-Json } catch { return [pscustomobject]@{ ok = $false; error = $text } }
}

$envReport = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts 'setup.ps1') -Check | ConvertFrom-Json
$py = $envReport.python
if (-not $py) { throw 'No Python with RDKit found. Run scripts/setup.ps1 first.' }
if (-not $envReport.rdkit) { throw "RDKit missing for $py. Run scripts/setup.ps1 first." }
$sourceBinding = $null
if ($SourceImage) {
    $sourceBinding = Invoke-Json $py @((Join-Path $scripts 'source_job.py'), 'check',
        (Resolve-Path -LiteralPath $SourceImage).Path, (Resolve-Path -LiteralPath $SourceGraph).Path)
    if (-not $sourceBinding.ok) { $sourceBinding | ConvertTo-Json -Compress; exit 1 }
    $KeepIntermediates = $true
    # The graph may carry its presentation sidecar, so an agent cannot forget
    # source CH3/OCH3 labels just by omitting -DisplayGroups.
    if (-not $DisplayGroups) { $DisplayGroups = $SourceGraph }
}

if (-not $OutDir) { $OutDir = [Environment]::GetFolderPath('Desktop') }
if (-not $Name) { $Name = 'ChemDraw-' + (Get-Date -Format 'yyyyMMdd-HHmmss') }
$OutDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
if (-not (Test-Path -LiteralPath $OutDir)) { New-Item -ItemType Directory -Force -Path $OutDir | Out-Null }
$cdxml = Join-Path $OutDir ($Name + '.cdxml')
# Never overwrite an existing user deliverable by accident.
foreach($existing in @((Join-Path $OutDir ($Name + '.cdx')), (Join-Path $OutDir ($Name + '.png')))) {
    if (Test-Path -LiteralPath $existing) { throw "Output already exists: $existing. Choose another -Name or -OutDir." }
}

$recognised = $null
if ($PSCmdlet.ParameterSetName -eq 'Image') {
    if ($Image -match '^(latest|chat|paste|last)$') {
        # the user pasted/attached the picture in the chat instead of giving a path
        $found = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts 'find-attachment.ps1') `
            -Minutes $AttachmentMinutes -OutDir (Join-Path $OutDir 'input') | ConvertFrom-Json
        if (-not $found.ok) {
            $found | ConvertTo-Json -Compress
            exit 1
        }
        $img = $found.path
    }
    else {
        $img = (Resolve-Path -LiteralPath $Image).Path
    }
    $recognised = Invoke-Json $py @((Join-Path $scripts 'recognize.py'), $img)
    if (-not $recognised.ok) {
        $recognised | ConvertTo-Json -Compress
        exit 1
    }
    # OCR is a proposal, never an image-verified chemical structure.
    [ordered]@{ ok = $false; status = 'needs_image_review'; candidate = $recognised;
        source_image = $img; error = 'Compare every atom, bond and stereo feature against the image, then call -Smiles or -Mol with the reviewed structure.' } | ConvertTo-Json -Depth 8 -Compress
    exit 2
}

$genArgs = @((Join-Path $scripts 'chemdraw_cdxml.py'), '--out', $cdxml)
if ($PSCmdlet.ParameterSetName -eq 'SourceGraph') {
    if ($CoordGen) { throw '-SourceGraph cannot be combined with -CoordGen: source layout must be retained.' }
    $Mol = Join-Path $OutDir ($Name + '_source.mol')
    if (Test-Path -LiteralPath $Mol) { throw "Output already exists: $Mol" }
    $traced = Invoke-Json $py @((Join-Path $scripts 'trace_graph.py'), (Resolve-Path -LiteralPath $SourceGraph).Path, '--out', $Mol)
    if (-not $traced.ok) { $traced | ConvertTo-Json -Compress; exit 1 }
}
if ($PSCmdlet.ParameterSetName -in @('Mol', 'SourceGraph')) { $genArgs += @('--mol', (Resolve-Path -LiteralPath $Mol).Path) }
else { $genArgs += @('--smiles', $Smiles) }
if ($Title) { $genArgs += @('--title', $Title) }
if ($Labels) { $genArgs += @('--labels', $Labels) }
if ($DisplayGroups) { $genArgs += @('--display-groups', (Resolve-Path -LiteralPath $DisplayGroups).Path) }
if ($BondLength -ne 14.4) { $genArgs += @('--bond-length', $BondLength.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSCmdlet.ParameterSetName -in @('Mol', 'SourceGraph')) { $genArgs += '--preserve-coordinates' }
if ($PSCmdlet.ParameterSetName -eq 'SourceGraph') { $genArgs += @('--source-graph', (Resolve-Path -LiteralPath $SourceGraph).Path) }
if ($CoordGen) { $genArgs += '--coordgen' }

$drawn = Invoke-Json $py $genArgs
if (-not $drawn.ok) {
    $drawn | ConvertTo-Json -Compress
    exit 1
}

$hasLabelBoxes = $false
if ($SourceGraph -and $DisplayGroups) {
    $presentationData = Get-Content -LiteralPath $DisplayGroups -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($g in @($presentationData.display_groups)) {
        if ($g -and $g.PSObject.Properties['label_box']) { $hasLabelBoxes = $true }
    }
}

$runArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $scripts 'run-chemdraw.ps1'),
    '-Cdxml', $cdxml, '-OutDir', $OutDir)
if ($KeepOpen -and -not $hasLabelBoxes) { $runArgs += '-KeepOpen' } else { $runArgs += '-Close' }
if ($drawn.source_style) { $runArgs += '-NoAcs' }
$builtLines = & powershell.exe @runArgs 2>&1
$built = ($builtLines | Where-Object { $_ -match '^\s*\{' } | Select-Object -Last 1)
$builtJson = $null
try { $builtJson = ($built | Out-String).Trim() | ConvertFrom-Json } catch { $builtJson = [pscustomobject]@{ ok = $false; error = (($builtLines | Out-String).Trim()) } }

$registration = $null
if ($hasLabelBoxes -and $builtJson.ok) {
    $registered = Join-Path $OutDir ($Name + '_registered.cdxml')
    $registration = Invoke-Json $py @((Join-Path $scripts 'register_labels.py'), '--graph', (Resolve-Path -LiteralPath $SourceGraph).Path,
        '--groups', (Resolve-Path -LiteralPath $DisplayGroups).Path, '--cdxml', $cdxml, '--audit', $builtJson.audit_cdxml,
        '--png', $builtJson.png,
        '--out', $registered, '--report', (Join-Path $OutDir ($Name + '_label-registration.json')))
    if (-not $registration.ok) {
        $builtJson.ok = $false
        $builtJson | Add-Member -NotePropertyName error -NotePropertyValue ('Source label registration failed: ' + $registration.error) -Force
    } elseif ($registration.changed) {
        $registeredArgs = @($runArgs)
        $registeredArgs[[array]::IndexOf($registeredArgs, $cdxml)] = $registered
        if ($KeepOpen) { $registeredArgs[[array]::IndexOf($registeredArgs, '-Close')] = '-KeepOpen' }
        $registeredLines = & powershell.exe @registeredArgs 2>&1
        $registeredJson = ($registeredLines | Where-Object { $_ -match '^\s*\{' } | Select-Object -Last 1)
        try { $builtJson = ($registeredJson | Out-String).Trim() | ConvertFrom-Json } catch {
            $builtJson = [pscustomobject]@{ ok = $false; error = (($registeredLines | Out-String).Trim()) }
        }
    }
}

# Round-trip check: let ChemDraw write a MOL file and compare it with the input
# structure, so silent chemical errors (lost aromaticity, wrong charge) fail loudly.
$verified = $null
if ($builtJson.ok -and $builtJson.mol) {
    $verifyArgs = @((Join-Path $scripts 'verify.py'), '--expected', $drawn.smiles, '--mol', $builtJson.mol)
    if ($Labels) { $verifyArgs += @('--labels', $Labels) }
    $verified = Invoke-Json $py $verifyArgs
}

$sourceReview = $null
if ($sourceBinding -and $builtJson.ok) {
    $reviewCdxml = if ($registration -and $registration.changed) { $registration.out } else { $cdxml }
    $sourceReview = Invoke-Json $py @((Join-Path $scripts 'review_source.py'), '--source', (Resolve-Path -LiteralPath $SourceImage).Path,
        '--graph', (Resolve-Path -LiteralPath $SourceGraph).Path, '--groups', (Resolve-Path -LiteralPath $DisplayGroups).Path,
        '--cdxml', $reviewCdxml, '--audit', $builtJson.audit_cdxml, '--png', $builtJson.png,
        '--outdir', (Join-Path $OutDir ($Name + '_source-review')))
}

$result = [ordered]@{
    ok         = [bool]($builtJson.ok -and $verified -and $verified.ok -and $verified.match)
    verified   = if ($verified) { [bool]$verified.match } else { $null }
    name       = $Name
    smiles     = $drawn.smiles
    chemdraw_smiles = if ($verified) { $verified.chemdraw } else { $null }
    formula    = $drawn.formula
    mw         = $drawn.mw
    atoms      = $drawn.atoms
    bonds      = $drawn.bonds
    bond_length = $drawn.bond_length
    net_charge = $drawn.net_charge
    fragments  = $drawn.fragments
    recognised = if ($recognised) { $recognised.smiles } else { $null }
    recognition_raw = if ($recognised) { $recognised.raw_smiles } else { $null }
    recognition_warnings = if ($recognised) { $recognised.warnings } else { $null }
    engine     = if ($recognised) { $recognised.engine } else { $null }
    cdx        = $builtJson.cdx
    png        = $builtJson.png
    warnings   = $builtJson.warnings
    warning_details = $builtJson.warning_details
    warning_audit_error = $builtJson.warning_audit_error
    needs_warning_review = [bool]($builtJson.warnings -gt 0)
    status = if (-not $builtJson.ok) { 'export_failed' } elseif ($builtJson.warnings -gt 0) { 'needs_warning_review' } else { 'exported_requires_source_review' }
    source_verified = $null
    layout_mode = if ($PSCmdlet.ParameterSetName -eq 'SourceGraph') { 'source_coordinates' } elseif ($PSCmdlet.ParameterSetName -eq 'Mol' -and -not $CoordGen) { 'mol_coordinates' } else { 'generated' }
    source_binding = $sourceBinding
    source_style = $drawn.source_style
    label_registration = $registration
    source_review = $sourceReview
    needs_presentation_review = [bool](($registration -and $registration.changed -and (-not $registration.font_metrics_match -or -not $registration.position_metrics_match)) -or ($sourceReview -and (-not $sourceReview.ok -or $sourceReview.measured_labels_within_tolerance -eq $false)))
    audit_cdxml = $builtJson.audit_cdxml
    document_closed = $builtJson.document_closed
    application_quit = $builtJson.application_quit
    cleanup_error = $builtJson.cleanup_error
    error      = $builtJson.error
}
# The MOL is an internal verification artifact, never a user deliverable.
if (-not $KeepIntermediates -and $result.ok -and -not $result.needs_warning_review -and $builtJson.mol -and (Test-Path -LiteralPath $builtJson.mol)) {
    Remove-Item -LiteralPath $builtJson.mol -Force -ErrorAction SilentlyContinue
}
if (-not $KeepIntermediates -and $result.ok -and -not $result.needs_warning_review -and (Test-Path -LiteralPath $cdxml)) {
    Remove-Item -LiteralPath $cdxml -Force -ErrorAction SilentlyContinue
}
if ($verified -and -not $verified.match) { $result.ok = $false; $result.error = 'Round-trip verification failed; drawing was not accepted.' }
if (-not $result.ok -and -not $result.error) { $result.error = 'Required round-trip verification is missing or failed; intermediates retained.' }
if ($result.ok -and $result.verified -eq $false) { $result.ok = $false; if (-not $result.error) { $result.error = 'Round-trip verification failed; drawing was not accepted.' } }
if (-not $KeepIntermediates -and $result.ok -and -not $result.needs_warning_review -and $builtJson.audit_cdxml) {
    Remove-Item -LiteralPath $builtJson.audit_cdxml -Force -ErrorAction SilentlyContinue
    $result.audit_cdxml = $null
}
if ($sourceBinding) {
    $inputImageCopy = Join-Path $OutDir ($Name + '_input' + [System.IO.Path]::GetExtension($SourceImage))
    Copy-Item -LiteralPath $SourceImage -Destination $inputImageCopy
    Copy-Item -LiteralPath $SourceGraph -Destination (Join-Path $OutDir ($Name + '_input.graph.json'))
    if ($DisplayGroups) { Copy-Item -LiteralPath $DisplayGroups -Destination (Join-Path $OutDir ($Name + '_input.groups.json')) }
    $result.archive_manifest = Join-Path $OutDir ($Name + '_result.json')
    $result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $result.archive_manifest -Encoding UTF8
}
$result | ConvertTo-Json -Depth 8 -Compress
if (-not $result.ok) { exit 1 }
