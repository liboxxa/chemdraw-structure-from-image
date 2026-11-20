# chemdraw-structure-from-image

A DeepSeek Harness / Claude-style **agent skill** that turns a picture of a
chemical structure into an editable **ChemDraw 22** document with the
**ACS Document 1996** style applied, plus a PNG preview export. By default,
outputs go to the current user's Desktop.

Share the whole folder �?it contains no keys, no absolute paths and no machine
state. Each recipient runs the one-time setup once.

## Current validation behavior

Image input returns an OCR candidate (needs_image_review) without exporting.
Review the image, then use -Smiles or the source-coordinate -Mol workflow.
See SKILL.md and references/tracing.md. Missing verification and R-group
label-only checks fail closed.

## What it does

```
image ──(your vision model, or bundled DECIMER OCR)──�?SMILES
      ──RDKit 2D layout──�?CDXML (ACS 1996 page/bond/font settings baked in)
      ──ChemDraw COM automation──�?apply "ACS Document 1996.cds"
      ──�?.cdx (editable) + .png preview, owned document closed after export
      ──round-trip MOL check──�?verified: true/false
```

## Requirements

| Component | Notes |
|---|---|
| Windows | COM automation of ChemDraw |
| ChemDraw 22.x (2020+) | Installed **and activated**. The installer ships `ACS Document 1996.cds`, which the pipeline applies. |
| Python 3.10 �?3.12 | `setup.ps1` creates a private venv; nothing is installed globally. |
| Internet (first run only) | pip packages; DECIMER model weights (~285 MB) if `-WithOcr` is used. |

## Install

1. Copy this folder into your skills directory, e.g.
   `%USERPROFILE%\.agents\skills\chemdraw-structure-from-image`
   (or `~/.claude/skills/...` / `~/.codex/skills/...` depending on the harness).
2. Run once:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
# add -WithOcr if your model cannot see images and you want offline OCR
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -WithOcr
```

3. Check:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Check
# {"chemdraw":"...ChemDraw.exe","acs":"...ACS Document 1996.cds","python":"...","rdkit":"2026.09.2","decimer":"yes","ok":true}
```

## Use

From the agent (preferred): ask *"redraw this structure in ChemDraw with ACS
1996 settings"* and provide an image or a SMILES. The skill walks through
recognition, drawing, verification and delivery.

From a terminal:

```powershell
# SMILES
powershell -File scripts\draw.ps1 -Smiles "CC(=O)Oc1ccccc1C(=O)O" -Name aspirin -OutDir .\out

# image (vision model not needed if DECIMER is installed)
powershell -File scripts\draw.ps1 -Image .\figure3a.png -Name 3a -OutDir .\out -Title "3a"

# image the user pasted / attached in the chat (no file path needed)
powershell -File scripts\draw.ps1 -Image latest -Name 3a -OutDir .\out

# molfile with 2D coordinates
powershell -File scripts\draw.ps1 -Mol .\ligand.mol -Name ligand
```

Output JSON contains `verified` (round-trip chemistry check), `formula`, `mw`,
ChemDraw `warnings`, and the paths of the `.cdx` and `.png` outputs. By default,
files are written to the current user's Desktop.

Exported test documents close automatically. Pass `-KeepOpen` only for a final
result you are actively inspecting or editing. Other and unsaved documents are
never bulk-closed.

## Notes for recipients

- If `New-Object -ComObject ChemDraw.Application` hangs, ChemDraw is showing its
  activation dialog. Start ChemDraw manually once, activate it, close it, retry.
- The private venv lives in `%LOCALAPPDATA%\chemdraw-structure\venv`, the OCR
  model cache in `%LOCALAPPDATA%\chemdraw-structure\pystow`; delete that folder
  to uninstall.
- Different journal style: point `Find-AcsStyleSheet` in `run-chemdraw.ps1` at
  another `.cds` file and update `ACS` in `chemdraw_cdxml.py`.
- See `REFERENCE.md` for CDXML internals, troubleshooting and limitations.

## Verified on

ChemDraw 22.0.0.22 (ChemOffice Suite 2022), Windows 11, Python 3.12,
RDKit 2026.09.2, DECIMER 2.8.1 �?aspirin, caffeine, ibuprofen, paclitaxel,
pyrrole, methylammonium, (R)-butan-2-ol.
