---
name: chemdraw-structure-from-image
description: Reconstruct chemical structure images as editable ChemDraw CDX and PNG through a local Windows installation, preserving source layout and notation with chemical round-trip validation and visual review. Also draw explicitly supplied SMILES or MOL structures.
summary: Recreate chemical structure images as editable ChemDraw files with source-layout tracing, chemical validation, and aligned visual review. Windows and activated ChemDraw required.
version: 1.0.0
tags: [chemistry, chemdraw, rdkit, scientific-figures]
---

# Reconstruct the supplied chemical figure

This is the Agensi temporary-execution edition. It does not require a GitHub
account, access to a private repository, or a permanent skill installation.
Requires Windows, installed/activated ChemDraw 22, Python (3.12 recommended),
Windows PowerShell, and an image-capable agent with local shell/file access.
ChemDraw and AI service charges are separate. Tested locally with Codex;
other agents still need the same Windows execution capabilities.

## Delivery and execution

Fetch each named script from this skill through Agensi when its stage is needed.
Write the exact unchanged text into a fresh temporary file, run it, then remove
that temporary script in a finally step. Fetch it again for a later execution.
Never reconstruct, shorten or rewrite code received from Agensi. Never install
or archive the skill code in a project, output directory or permanent skill folder.
All scripts are independent. They read only user inputs, third-party libraries,
and the generated job data from earlier stages. They do not import another file
from this package. Keep all user images, graphs, outputs, reports and comparisons;
remove only the temporary execution scripts. Installed third-party Python
dependencies can be reused. Source image interpretation uses the chosen AI agent.

Reference Markdown files are guidance fetched through Agensi, not filesystem
dependencies. Their installed-folder CLI examples do not apply to this edition;
use the stage commands below. Reference figures and coordinates are examples,
never answers for a new image.

## Essential source fidelity

When an image is supplied, reproduce THAT image. Do not replace it with a familiar
compound's database SMILES or an automatically rearranged layout. Inspect the full
source and enlarged crops. Trace every vertex, ring closure, atom, bond order,
charge, isotope, visible H/CH/CH2/CH3 and wedge/hash, including its narrow end.
Do not add stereo to bonds the source leaves plain. Unlabeled terminal wedge
endpoints are generally carbon, not decorative arrows.

Preserve condensed words and their literal order: HOOC must retain its C; OCH3
must not become a visible O–C bond. Keep chemistry and presentation separately.
Supported display groups are HOOC, COOH, OCH3 and CH3, with literal variants and
Left/Right/Center placement. Read references/display-groups.md and
references/tracing.md through Agensi before preparing the trace.

Record original image-pixel coordinates (not enlarged-preview pixels), resolve
every uncertainty, and retain the prepared image hash. Formula or SMILES derived
from your own trace is not independent proof of image recognition. If an actual
source feature is unreadable, identify it; never guess a standard named molecule.

## Stages for an image

All paths below are placeholders for actual paths in a fresh user job directory.
`input.py`, etc. refer to the temporary copy fetched for that invocation, NOT to
files inside the job or an installed package. Use absolute paths. Run Python with
`-B` to avoid writing bytecode. Each stage prints JSON; retain it as job evidence.

1. Fetch **setup.ps1**, run `powershell -NoProfile -File TEMP_SETUP -Check`.
   Read its `python`, `rdkit`, `chemdraw`, and `acs` fields. If dependencies are
   missing, run setup without `-Check` for a per-user venv with RDKit and Pillow;
   this needs internet. ChemDraw installation/activation is done by the user.
   `-WithOcr` optionally installs DECIMER for a second opinion. Use the reported
   venv Python for all Python stages. Remove the temporary setup script.
2. Fetch **input.py** and run:
   `<python> -B TEMP_INPUT prepare IMAGE --outdir JOB`
   It saves the original image, a 3x viewing aid and source.graph.json. Remove
   TEMP_INPUT. Read the actual images and fill the graph, preserving its source
   hash. See references/image-job.md for source style and graph fields. Measure
   complete word boxes including faint subscripts; do not pad with blank margins.
   `source.style.label_font_size_px` is the original-image font em size. A source
   may need a condensed installed font. `margin_width_px` controls source label
   spacing; omitted styles retain the ACS default. Record a user-specified
   tolerance as `source.acceptance.position_tolerance_px`; it affects display
   review only, not chemistry or the requirement to keep bonds visible.
3. Fetch **input.py** again and run:
   `<python> -B TEMP_INPUT trace --image JOB/source.jpg --graph JOB/source.graph.json --out JOB/source.mol --report JOB/trace.json`
   Use the actual prepared image extension, which may be PNG rather than JPG.
   Empty, unresolved or incorrectly image-bound traces fail closed.
4. Fetch **generate.py** and run:
   `<python> -B TEMP_GENERATE --mol JOB/source.mol --image JOB/source.jpg --graph JOB/source.graph.json --out JOB/raw.cdxml --layout-mol JOB/layout.mol --report JOB/generation.json`
   Source coordinates, explicit labels, original Kekule positions, visible H and
   wedge placement are preserved. Source mode cannot use `--coordgen` or SMILES.
5. Fetch **present.py** and run:
   `<python> -B TEMP_PRESENT --generation JOB/generation.json --graph JOB/source.graph.json --out JOB/candidate.cdxml --report JOB/presentation.json`
   This folds only explicitly recorded display_groups and applies optional source
   font/stroke proportions. A separate groups JSON can be passed with `--groups`;
   if used, pass that SAME file to registration and final review too.
6. Fetch **render.ps1** and export the initial candidate:
   `powershell -NoProfile -File TEMP_RENDER -Cdxml JOB/candidate.cdxml -OutDir JOB/export -PresentationReport JOB/presentation.json`
   Save its JSON stdout to JOB/initial-render.json. This stage opens local
   ChemDraw, saves CDX/PNG/MOL/audit, closes its owned document, and quits only an
   empty application. It preserves other documents. Source styling automatically
   prevents an ACS sheet from resetting measured source fonts. Never overwrite
   an existing export. Do not continue a failed export or unexplained warning.
7. If presentation.json has `has_label_boxes=true`, fetch **register.py**:
   `<python> -B TEMP_REGISTER --graph JOB/source.graph.json --groups JOB/source.graph.json --cdxml JOB/candidate.cdxml --audit INITIAL_AUDIT --png INITIAL_PNG --out JOB/registered.cdxml --report JOB/registration.json`
   Use actual audit/PNG paths returned by the initial render. Register only the
   outer words along their original connection direction; do not move a valid
   backbone. Then fetch render.ps1 again to export JOB/registered.cdxml with
   the SAME presentation report, saving its receipt as JOB/final-render.json.
   If no boxes are present, the initial export is the final export.
8. Fetch **finalize.py** and run:
   `<python> -B TEMP_FINALIZE --generation JOB/generation.json --presentation JOB/presentation.json --render FINAL_RENDER_JSON --cdxml FINAL_CDXML --image JOB/source.jpg --graph JOB/source.graph.json --outdir JOB/final-review`
   Add `--registration JOB/registration.json` if label registration was required.
   Add `--groups SAME_GROUPS_JSON` if a sidecar was used. Finalization checks
   provenance, required registration, ChemDraw's MOL round-trip, warnings and
   cleanup, then measures the actual final PNG against supplied source boxes.
   It saves result.json and an aligned original-left/result-right comparison.
   A failed round-trip, unsupported R-group verification or source mismatch is
   not an accepted deliverable. Keep all failure evidence.

## Final review and refinement

Inspect the whole comparison, then corresponding crops. Match all backbone
vertices, ring/chain turns, carbonyl directions, ordinary O/OH/HO/N, every
visible wedge/hash, label order, faint subscripts and visible bond ends. The
condensed-label metrics do not cover ordinary atom labels or prove correct
source tracing. `source_verified` remains null until actual source review;
`ok`/`verified` establish chemical export, not automatic image acceptance.

Read references/label-registration.md. If over the user's tolerance, check tight
source boxes, attachment-side Left/Right/Center, terminal/carbonyl endpoints,
font width AND height, and label margin before requesting a clearer source.
Left extends the word rightward from its anchor; Right extends it leftward.
A vertical connection into the first C/O does not mean whole-word Center.
Make a few controlled, source-supported candidates in fresh job directories.
Do not change correct backbone coordinates to fit a font, and do not keep
tuning differences already within the user's tolerance. A 15% font metric is
diagnostic, not a substitute for actual visual review. When a component or
word rectangle includes neighbouring bonds or OH letters, inspect the actual
image region rather than moving a correctly placed label to satisfy bad data.

Deliver links to editable CDX and actual PNG, review findings, and any remaining
source ambiguity. Do not promise universal error-free recognition or a fixed
pixel accuracy for every input. The tested source example does not establish
general OCR accuracy.

## Supplied SMILES or MOL

Only when the user supplies a SMILES/MOL or expressly permits relayout, start
generate.py with `--smiles SMILES` or `--mol INPUT_MOL`, plus `--out`,
`--layout-mol`, and `--report`. Omit `--image`/`--graph`. MOL coordinates are
preserved unless `--coordgen` is explicitly selected; SMILES generates a layout.
Run present.py with the generation report, optionally `--groups`, then render
with the presentation report. Run finalize.py without image/graph/registration.
Do not substitute this mode for source-image reproduction. No dedicated batch
processing interface is advertised.

## Window lifecycle

Close unused owned candidate documents promptly. The renderer closes by default.
Use `-KeepOpen` only when explicitly needed for at most one actively inspected
final document. Never leave the initial pass open while rendering another pass.
Unicode job paths use private temporary chemical-data staging, cleaned after
export. KeepOpen requires ASCII paths; otherwise use the default close mode.
Never bulk-close unsaved/user/other-test documents or kill all ChemDraw processes.
Removing temporary scripts must not remove the user's inputs, outputs or reports.

Optional **ocr.py** returns an unreviewed proposal from DECIMER. Its output
requires source inspection and cannot be used as verified automatic export.
