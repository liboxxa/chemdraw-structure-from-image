# ChemDraw Structure from Image

Reconstruct chemical structure images as editable ChemDraw CDX and PNG with source-coordinate tracing, literal condensed labels, chemical round-trip checks, and an aligned source/result review.

## Two delivery editions

- **Installed local edition:** use the root SKILL.md and scripts together in one skill folder.
- **Agensi edition:** use the separately built ZIP. Its root SKILL.md routes independent scripts executed unchanged from temporary files. Scripts exchange only user/job data, never import neighbouring package files, and are removed after use. No private GitHub access or permanent skill-code installation is required.

Both editions use the same core chemistry, CDXML, label, and review functions. Agensi scripts are composed from their Python ASTs as readable code, not an encoded runtime payload. Each generated Python stage stays under 20,000 bytes.

## Local setup and use

Requires Windows, an installed and activated ChemDraw 22 installation, Python (3.12 recommended), and an image-capable agent with local shell/file access.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -NoProfile -File scripts/setup.ps1 -Check
```

For an image, follow SKILL.md: prepare an image-bound graph, inspect/trace the actual image, then run reproduce.ps1. Do not substitute a named compound's SMILES or automatic layout for an image task. Explicit SMILES/MOL inputs have a separate drawing mode.

Chemical `verified` means the ChemDraw MOL round-trip matches the transcribed chemistry. It does not establish source recognition. Inspect the actual full-source/PNG comparison, ordinary atom labels, wedges, all word orders, and visible bond ends. Report unreadable source features rather than guessing.

Exported documents close by default. Keep at most one actively inspected final document open with KeepOpen. Other or unsaved user documents are outside the cleanup scope.

## Build the Agensi edition

```powershell
python scripts/build_agensi.py --outdir EMPTY_BUILD_DIRECTORY --revision SOURCE_REVISION
```

The build emits a separate ZIP with exactly one root SKILL.md, independent temporary scripts, reference text, and a build manifest. No Python venv, ChemDraw binaries, personal test outputs, or repository credentials are included. Source-folder CLI examples are removed from its reference guides.

The generated setup stage installs RDKit/Pillow into the user's own venv. All other generated stages need only their declared input data and installed third-party libraries. They do not fetch code from GitHub.

A locally validated delivery contract is not the same as a live Agensi MCP test: Agensi serves only approved live listings. State that distinction accurately in validation reports.

## Checks

```powershell
python tests/test_regressions.py
python tests/test_agensi_distribution.py
# Explicit integration check; opens local ChemDraw and closes its owned documents:
python tests/validate_agensi_windows.py --package GENERATED_DIRECTORY --outdir FRESH_OUTPUT --image IMAGE --graph REVIEWED_GRAPH --groups DISPLAY_GROUPS
```

The platform contract tests execute a single script in an isolated temporary directory and compare its CDXML with the installed core, including visible H, redundant wedges and condensed labels. They also exercise source binding, no-relayout and artifact-provenance rejection.

The runtime still needs manual source review and does not promise universal OCR accuracy, arbitrary query/R-group verification, or pixel-identical reproduction of every input.
