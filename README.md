# chemdraw-structure-from-image

A DeepSeek Harness / Claude-style **agent skill** that turns a picture of a
chemical structure into an editable **ChemDraw 22** document with the
**ACS Document 1996** style applied, plus SVG/PNG exports.

Share the whole folder — it contains no keys, no absolute paths and no machine
state. Each recipient runs the one-time setup once.

## What it does

```
image ──(your vision model, or bundled DECIMER OCR)──▶ SMILES
      ──RDKit 2D layout──▶ CDXML (ACS 1996 page/bond/font settings baked in)
      ──ChemDraw COM automation──▶ apply "ACS Document 1996.cds"
      ──▶ .cdx (editable) + .cdxml + .svg + .png, document left open in ChemDraw
      ──round-trip MOL check──▶ verified: true/false
```

## Requirements

| Component | Notes |
|---|---|
| Windows | COM automation of ChemDraw |
| ChemDraw 22.x (2020+) | Installed **and activated**. The installer ships `ACS Document 1996.cds`, which the pipeline applies. |
| Python 3.10 – 3.12 | `setup.ps1` creates a private venv; nothing is installed globally. |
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
ChemDraw `warnings`, and the paths of `.cdx`, `.cdxml`, `.svg`, `.png`.

ChemDraw is left open with the drawing so it can be edited further; pass
`-Close` to quit it.

## Maintaining / publishing this skill

This folder is the author's working copy; the published repository is
<https://github.com/liboxxa/chemdraw-structure-from-image>. **After changing any
file, publish it immediately:**

```powershell
powershell -ExecutionPolicy Bypass -File scripts\sync.ps1 -Message "feat: ..."
powershell -ExecutionPolicy Bypass -File scripts\sync.ps1 -Check   # dry run
```

`sync.ps1` mirrors this folder into the local clone
(`C:\Users\xx\Documents\deepseek-harness\default-workspace\repo-chemdraw`, override
with `-RepoPath` or `%CHEM_DRAW_SKILL_REPO%`), commits and pushes to `main`.
Never leave local edits unpublished.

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
RDKit 2026.09.2, DECIMER 2.8.1 — aspirin, caffeine, ibuprofen, paclitaxel,
pyrrole, methylammonium, (R)-butan-2-ol.
