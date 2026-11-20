<# Image reproduction entry point; generated-layout modes are not accepted. #>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Image,
    [Parameter(Mandatory = $true)][string]$Graph,
    [string]$DisplayGroups,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [string]$Name = 'reproduced',
    [switch]$KeepOpen
)
$argsForDraw = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'draw.ps1'),
    '-SourceImage', $Image, '-SourceGraph', $Graph, '-OutDir', $OutDir, '-Name', $Name, '-KeepIntermediates')
if ($DisplayGroups) { $argsForDraw += @('-DisplayGroups', $DisplayGroups) }
if ($KeepOpen) { $argsForDraw += '-KeepOpen' }
& powershell.exe @argsForDraw
exit $LASTEXITCODE
