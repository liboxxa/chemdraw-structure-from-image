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
    [string]$Name = 'structure',
    [string]$OutDir = '.',
    [string]$Title,
    [string]$Labels,
    [switch]$CoordGen,
    [switch]$Close,
    [int]$AttachmentMinutes = 30
)

$ErrorActionPreference = 'Stop'
$scripts = $PSScriptRoot

function Invoke-Json([string]$exe, [string[]]$argv) {
    $out = & $exe @argv 2>&1
    $text = ($out | Out-String).Trim()
    try { return $text | ConvertFrom-Json } catch { return [pscustomobject]@{ ok = $false; error = $text } }
}

$envReport = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts 'setup.ps1') -Check | ConvertFrom-Json
$py = $envReport.python
if (-not $py) { throw 'No Python with RDKit found. Run scripts/setup.ps1 first.' }
if (-not $envReport.rdkit) { throw "RDKit missing for $py. Run scripts/setup.ps1 first." }

$OutDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
if (-not (Test-Path -LiteralPath $OutDir)) { New-Item -ItemType Directory -Force -Path $OutDir | Out-Null }
$cdxml = Join-Path $OutDir ($Name + '.cdxml')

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
    $Smiles = $recognised.smiles
}

$genArgs = @((Join-Path $scripts 'chemdraw_cdxml.py'), '--out', $cdxml)
if ($PSCmdlet.ParameterSetName -eq 'Mol') { $genArgs += @('--mol', (Resolve-Path -LiteralPath $Mol).Path) }
else { $genArgs += @('--smiles', $Smiles) }
if ($Title) { $genArgs += @('--title', $Title) }
if ($Labels) { $genArgs += @('--labels', $Labels) }
if ($CoordGen) { $genArgs += '--coordgen' }

$drawn = Invoke-Json $py $genArgs
if (-not $drawn.ok) {
    $drawn | ConvertTo-Json -Compress
    exit 1
}

$runArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $scripts 'run-chemdraw.ps1'),
    '-Cdxml', $cdxml, '-OutDir', $OutDir)
if ($Close) { $runArgs += '-Close' }
$built = & powershell.exe @runArgs 2>&1 | Out-String
$builtJson = $null
try { $builtJson = $built.Trim() | ConvertFrom-Json } catch { $builtJson = [pscustomobject]@{ ok = $false; error = $built } }

# Round-trip check: let ChemDraw write a MOL file and compare it with the input
# structure, so silent chemical errors (lost aromaticity, wrong charge) fail loudly.
$verified = $null
if ($builtJson.ok -and $builtJson.mol) {
    $verifyArgs = @((Join-Path $scripts 'verify.py'), '--expected', $drawn.smiles, '--mol', $builtJson.mol)
    if ($Labels) { $verifyArgs += @('--labels', $Labels) }
    $verified = Invoke-Json $py $verifyArgs
}

$result = [ordered]@{
    ok         = [bool]$builtJson.ok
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
    engine     = if ($recognised) { $recognised.engine } else { $null }
    cdx        = $builtJson.cdx
    cdxml      = $builtJson.cdxml
    svg        = $builtJson.svg
    png        = $builtJson.png
    warnings   = $builtJson.warnings
    error      = $builtJson.error
}
$result | ConvertTo-Json -Compress
if (-not $result.ok) { exit 1 }
