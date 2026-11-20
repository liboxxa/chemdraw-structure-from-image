---
name: chemdraw-structure-from-image
description: Redraws a chemical structure from an image (or from SMILES/molfile) in the locally installed ChemDraw 22 and saves an editable .cdx plus PNG preview with ACS Document 1996 page, bond and font settings. Use when the user provides a structure picture, screenshot or journal figure and asks for it in ChemDraw, wants a .cdx file, or needs an ACS 1996 submission-quality structure drawing.
---

# ChemDraw structure from image

Turns a picture of a molecule into an editable ChemDraw document styled with
**ACS Document 1996**. The drawing is generated as CDXML (RDKit computes the 2D
layout), then ChemDraw 22 is driven through COM to apply the installed ACS style
sheet and export `.cdx`, `.cdxml`, `.svg`, `.png`.

```
image ──vision or DECIMER──▶ SMILES ──chemdraw_cdxml.py──▶ CDXML
      ──run-chemdraw.ps1──▶ ChemDraw (ACS 1996) ──▶ .cdx / .cdxml / .svg / .png
```

## One-time setup

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1            # RDKit venv
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -WithOcr  # + offline OCR
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -Check    # health check
```

`-Check` prints the ChemDraw path, the `ACS Document 1996.cds` path, the Python
interpreter and whether RDKit/DECIMER are available.

## Quick start

```powershell
# structure already known
powershell -ExecutionPolicy Bypass -File scripts/draw.ps1 -Smiles "CC(=O)Oc1ccccc1C(=O)O" -Name aspirin -OutDir .\out

# from an image on disk (needs a vision model, or setup.ps1 -WithOcr)
powershell -ExecutionPolicy Bypass -File scripts/draw.ps1 -Image .\figure3a.png -Name 3a -OutDir .\out -Title "3a"

# the user pasted/attached the picture in the chat instead of giving a path
powershell -ExecutionPolicy Bypass -File scripts/draw.ps1 -Image latest -Name 3a -OutDir .\out -Title "3a"

# from a molfile with 2D coordinates
powershell -ExecutionPolicy Bypass -File scripts/draw.ps1 -Mol .\ligand.mol -Name ligand
```

By default, output goes to the current user's Desktop. The only user deliverables
are the editable `.cdx` original and `.png` preview. Output JSON includes
`smiles`, `chemdraw_smiles`, `verified`, `formula`, `mw`, `net_charge`,
`fragments`, `atoms`, `bonds`, `bond_length`, `warnings`, plus `cdx` and `png` paths.
The internal round-trip MOL is deleted automatically.

## Workflow for an image

1. **Get a SMILES**, in this order of preference:
   - Read the image yourself (vision / `read_image`) and write the SMILES — best
     for hand-drawn, low-resolution or unusual figures. Keep stereochemistry
     (`@`/`@@`), charges, isotopes and explicit hydrogens.
   - Run `python scripts/recognize.py image.png` (DECIMER, offline once
     installed) when the running model cannot see images.
   - If the user **pasted or attached the picture in the chat** and gave no file
     path, pass `-Image latest` to `draw.ps1`: `find-attachment.ps1` resolves the
     newest chat image from the DSH paste/attachment store
     (`%TEMP%\codex-clipboard-*.png`, `%DSH_HOME%\attachments\...`) and copies it
     next to the outputs. Widen the search with `-AttachmentMinutes 120` if the
     picture was sent a while ago.
   - Ask the user for the SMILES, compound name or a file path if all of the
     above fail.
2. **Draw it** with `draw.ps1`. ChemDraw opens the document and is left open so
   the user can keep editing.
3. **Verify** the JSON:
   - `verified` must be `true`. It is a round-trip check: ChemDraw writes the
     drawing back out as MOL, RDKit re-reads it, and the canonical SMILES must
     equal the requested one. If `false`, compare `smiles` and `chemdraw_smiles`,
     fix the SMILES, re-run.
   - `warnings` should be `0` (small numbers are fine with deliberately
     unspecified stereochemistry).
   - `formula`/`mw` must match the image.
   - `net_charge` must be `0` for a neutral figure — a non-zero value usually
     means the OCR/model stole a proton (`COOH` → `COO-`).
   - `fragments` > 1 means salts/counter-ions were picked up; usually not wanted.
4. **Show** the exported `.png` and the open ChemDraw window to the user for
   confirmation; iterate if the drawing is wrong.
5. **Deliver** only `.cdx` (editable ChemDraw original) and `.png` preview.

## R-groups and generic labels

Use `*` in the SMILES and name the labels with `-Labels`:

```powershell
powershell -File scripts/draw.ps1 -Smiles "*c1ccc(cc1)C(=O)O" -Name 3a -Labels "R1"
```

Each `*` becomes a ChemDraw generic nickname (R, R1, Ar, …); verification then
checks the labels ChemDraw wrote instead of the SMILES.

## ACS Document 1996 settings applied

| Setting | Value |
|---|---|
| Page | US Letter, drawing area 540 × 720 pt, 0.5 in margins |
| Fixed length | 14.4 pt |
| Bond spacing | 18.5 % |
| Chain angle | 120° |
| Line width | 0.6 pt |
| Bold width | 2 pt |
| Margin width | 1.6 pt |
| Hash spacing | 2.5 pt |
| Atom label font/size | Arial 10 pt |
| Caption font/size | Arial 10 pt |

The CDXML already carries these attributes; `run-chemdraw.ps1` applies the genuine
`ACS Document 1996.cds` from the ChemDraw installation. Final user files are only
`.cdx` and `.png`, written to the Desktop by default. Existing same-name outputs
are never overwritten.

## Rules

- Always go through CDXML. Never drive the ChemDraw GUI by clicking tools or
  sending keystrokes.
- ChemDraw must be installed and activated for the current user. If COM hangs,
  start ChemDraw once manually, close it, then retry.
- One structure per drawing; split grids of compounds into separate runs.
- If the structure is too large it is scaled to fit and `bond_length` drops below
  14.4 — tell the user (ACS style expects 14.4 pt).
- Never claim OCR is chemically correct from `verified` alone: `verified` proves
  only that ChemDraw round-trips the generated SMILES. Compare `formula`, charge,
  fragments, stereo and the PNG against the source image.

## Files

- `scripts/draw.ps1` — orchestrator (image/SMILES/mol → all outputs)
- `scripts/chemdraw_cdxml.py` — SMILES or molfile → ACS-1996 CDXML (RDKit layout)
- `scripts/run-chemdraw.ps1` — open in ChemDraw, apply ACS sheet, export files
- `scripts/verify.py` — round-trip chemistry check
- `scripts/find-attachment.ps1` — resolve the newest chat-pasted/attached image
- `scripts/recognize.py` — optional DECIMER image → SMILES
- `scripts/setup.ps1` — venv creation and `-Check` diagnostics
- `REFERENCE.md` — CDXML internals, stereo, troubleshooting, limitations
