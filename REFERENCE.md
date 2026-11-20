# Reference — chemdraw-structure-from-image

## Why this pipeline

ChemDraw has no public "draw this molecule" API, and clicking bond tools through
UI automation is fragile (tool modes, snapping, zoom). ChemDraw *does* open
**CDXML**, its documented XML exchange format, and it exposes a small COM
automation object (`ChemDraw.Application`). So:

1. Build a CDXML file whose coordinates and document settings are already
   correct (RDKit gives a clean 2D layout).
2. Ask ChemDraw to open it, apply the ACS style sheet, and save `.cdx`/`.cdxml`/
   `.svg`/`.png`.

Everything the user then edits is a normal ChemDraw document.

## CDXML facts that matter

- **Coordinates**: CDXML `p="x y"` is in points with **y growing downwards**
  (screen convention). RDKit's 2D coordinates grow upwards, so the generator
  flips y around the page centre.
- **Elements**: the `Element` attribute is the **atomic number** (`Element="8"`
  for O), not the symbol. Writing `Element="O"` silently produces a carbon.
- **Hydrogens**: implicit hydrogens are inferred by ChemDraw from valence.
  Explicit ones (pyrrole `[nH]`, `[NH4+]`) need `NumHydrogens="n"`.
- **Charge / isotope**: `Charge="-1"`, `Isotope="13"`.
- **Stereo**: single bonds carry `Display="WedgeBegin"` or
  `"WedgedHashBegin"`; the wedge tip is the `B` atom. E/Z geometry is implied
  by the coordinates.
- **Dummy atoms**: ChemDraw renders generic labels (R groups, `Ar`, …) as
  `NodeType="GenericNickname"` nodes that carry their own `<t>` text object;
  the generator emits these for `*` atoms, labels come from `--labels`.

## Chat pasted / attached images

DSH keeps images that were pasted or uploaded in the chat:

| Location | What it is |
|---|---|
| `%TEMP%\codex-clipboard-<uuid>.png` | picture pasted into the chat window (contents pasted, not a file) |
| `%DSH_HOME%\attachments\v1\objects\<sha256>` | files/images attached or uploaded to the conversation (content-addressed, no extension) |

`scripts/find-attachment.ps1` scans both, sniffs the image signature, sorts by
modification time and returns the newest one (JSON: `path`, `source`, `time`).
`draw.ps1 -Image latest` calls it, copies the picture into `<OutDir>\input\`,
and feeds it to the candidate-only recognition step. Review the candidate
against the actual image before calling -Smiles or -Mol. `-AttachmentMinutes` (default 30)
controls how far back to look.

Caveats: the store is shared by all sessions, so "latest" means "the most recent
image anywhere on this machine"; if several pictures were attached recently,
pass the explicit path instead, or copy the wanted one manually. A text-only
model still needs DECIMER installed to read the picture — `-Image latest` only
solves the "where is the file" problem.

## Round-trip verification

`run-chemdraw.ps1` also saves `<name>_roundtrip.mol` (ChemDraw's own
interpretation). `verify.py` compares it with the requested structure:

- normal molecules — canonical SMILES must be identical; a mismatch reports
  both formulas (lost aromaticity, wrong charge, extra/missing hydrogens);
- R-group structures — label presence is diagnostic only; verification fails
  closed until connectivity and label attachment can be verified.

This is what makes silent chemistry corruption (e.g. writing `Order="1"` for an
aromatic bond) fail loudly instead of producing a plausible-looking drawing.
- **BoundingBox**: the `<page>` bbox is the *drawing area*, not the physical
  page. ACS 1996 uses `0 0 540 720` with `PrintMargins="36 36 36 36"`, i.e. US
  Letter (612×792 pt) minus 0.5 in margins.

## ACS Document 1996 settings

Applied twice: baked into the CDXML root attributes and applied again by
`run-chemdraw.ps1` from the ChemDraw style sheet
`%ProgramData%\PerkinElmerInformatics\ChemOffice<ver>\ChemDraw\ChemDraw Items\ACS Document 1996.cds`.

| Attribute | Value |
|---|---|
| `BondLength` | 14.4 pt |
| `BoldWidth` | 2 pt |
| `LineWidth` | 0.6 pt |
| `MarginWidth` | 1.6 pt |
| `HashSpacing` | 2.5 pt |
| `ChainAngle` | 120 |
| `BondSpacing` | 18.5 % |
| `LabelFont` / `LabelSize` | Arial / 10 pt |
| `CaptionFont` / `CaptionSize` | Arial / 10 pt |
| Page | US Letter, 540×720 pt drawing area, 0.5 in margins |

To use a different journal style, drop another `.cds` next to the ACS one (or
pass its path) and change `Find-AcsStyleSheet` in `run-chemdraw.ps1`. The CDXML
root attributes in `chemdraw_cdxml.py` (`ACS = {...}`) should be changed too.

## Recognition options

| Method | When | Notes |
|---|---|---|
| Vision model (`read_image`) | Preferred; model can see images | Handles hand-drawn, poor scans, odd abbreviations. Keep stereo/charges. |
| `scripts/recognize.py` (DECIMER) | Model cannot see images | Offline after first run; weights ~500 MB in `%LOCALAPPDATA%\chemdraw-structure\pystow`; CPU inference 5–30 s. |
| Ask the user | Both fail | A SMILES, InChI, or compound name is enough. |

DECIMER is weak on stereochemistry, reaction arrows and multiple structures in
one picture. Always re-check the resulting `formula`/`mw` and let the user
confirm the rendered PNG.

## Environment layout

- Private venv: `%LOCALAPPDATA%\chemdraw-structure\venv`
- DECIMER / PyStow cache: `%LOCALAPPDATA%\chemdraw-structure\pystow`
  (`PYSTOW_HOME` is set by `recognize.py`; the default `~/.data` can be
  unwritable on locked-down machines)
- `setup.ps1 -Check` prints ChemDraw path, `.cds` path, Python, RDKit and
  DECIMER status as JSON.

## Troubleshooting

**`New-Object -ComObject ChemDraw.Application` hangs.** ChemDraw is waiting on
a modal dialog. Typical cause: the "PerkinElmer Software Activation" window
("You do not have sufficient privileges to do this (13)") when the process runs
with a restricted token (sandbox / low integrity). Start ChemDraw once from a
normal user session, activate it, close it, then retry — or run the command
outside the sandbox.

**ChemDraw opens but the document is empty.** Check `atoms`/`bonds` in the JSON
and `warnings`. An empty doc usually means the CDXML was rejected — validate the
XML (`Element` numeric, unique ids, page present).

**`verified: false`.** ChemDraw parsed the drawing differently from the requested
SMILES (the JSON shows `smiles` vs `chemdraw_smiles` and both formulas). Most
common causes: aromatic bonds written as single, `Element` as a symbol instead
of an atomic number, missing `NumHydrogens` on `[nH]`, or a charge the molfile
cannot represent. Fix the generator/SMILES, not the export.

**Labels missing / all atoms are carbon.** `Element` must be the atomic number.
For text labels (R groups) a plain `Label` attribute is ignored by ChemDraw 22 —
use a `NodeType="GenericNickname"` node with a child `<t>` text object.

**Drawing is upside down or mirrored.** The y flip in `build_cdxml` should be
present exactly once; do not flip coordinates twice (e.g. in a post-processing
step).

**`No module named rdkit`.** Run `setup.ps1`; `draw.ps1` uses the venv Python
reported by `setup.ps1 -Check`.

**DECIMER: `PermissionError ... C:\Users\<user>\.data`.** Set
`PYSTOW_HOME` to a writable directory (the bundled `recognize.py` does it).

**File paths with spaces / Chinese characters.** All scripts quote paths; when
calling `draw.ps1` from PowerShell, quote `-OutDir` and `-Name` only if they
contain spaces. SMILES should be single-quoted to protect `(`, `)`, `[`, `]`,
`=`, `#`, `@`.

**Long structures overflow the page.** The generator shrinks the drawing to
fit and reports a `bond_length` below 14.4. Split the scheme into fragments or
use a larger page if that matters.

## Limitations

- One structure per run; grids/schemes with arrows, reagents and labels are not
  reconstructed automatically (run per compound and assemble in ChemDraw).
- Reaction arrows, polymer brackets, R-group tables and stoichiometry grids are
  not generated.
- Enhanced stereo (AND/OR groups), axial chirality and E/Z descriptors are not
  explicitly written; plain wedges/hashes and coordinates are.
- Text annotations from the source figure are dropped on purpose — add
  captions with `-Title` or edit in ChemDraw.
- CDX is ChemDraw's binary format; this skill always goes through CDXML, so
  anything CDXML cannot express is lost.

## Verified against

ChemDraw 22.0.0 (ChemOffice Suite 2022), Windows 11, Python 3.12, RDKit
2026.09.2, DECIMER 2.8.1. Tested molecules: aspirin (aromatic ring, ester,
carboxylic acid), pyrrole (`[nH]`), methylammonium (charge), (R)-butan-2-ol
(wedge).
