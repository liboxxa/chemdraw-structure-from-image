# Measure labels independently of chemical atom coordinates

A condensed label's chemical attachment atom, its word centre, and the character
beside the external bond are different points. Guessing which one ChemDraw uses
can shift CH3 even when the backbone and font are correct. Do not keep moving
backbone atoms or shrinking the font to compensate.

Add a whole-word source ink box to a display group:

```json
{"anchor":12,"atoms":[12],"label":"CH3","display_text":"CH3",
 "label_box":[111,136,140,158]}
```

The numbers are only a schema example, not coordinates for any molecule.
`label_box` is [left, top, right, bottom], in ORIGINAL image pixels. Include
all letters AND the full subscript; faint or clipped subscripts require explicit
inspection rather than fitting a box around just CH. Do not include a nearby
ring line or another label. Keep chemistry atoms and backbone vertices where
they were traced. Use the actual source image, not a target box invented to
avoid a collision. Box fields are optional; old jobs without them are unchanged.
Use a tight ink box, not a padded crop rectangle. Inspect it against the source
at enlarged scale: adding blank margins shifts the target centre and can make
a correct rendering appear wrong. Keep the complete subscript even when faint.

Check the visible source connection before choosing justification. Left/Right
align the word to opposite sides of the attachment point. If the source bond
approaches above/below the word near its middle, use explicit
`"justification":"Center"` with `display_text` to keep that literal word
centred on the attachment. A side-aligned word on such a diagonal branch can
leave a large perpendicular residual that moving along the bond cannot fix.
Do not change justification solely to reduce a metric if the source shows a
different attachment. This option preserves the chemical graph and leaves
existing automatic Left/Right choices unchanged.
Left means the word extends rightward from the anchor; Right extends leftward.
A vertical bond into the first C/O of a word normally needs Left, not Center.
Do not explicitly set every label to Left or every vertical label to Center.
The word order and the attachment-side alignment are separate decisions.

`reproduce.ps1` automatically performs a second render for these groups:

1. Save the initial CDX/PNG/audit and close its owned document.
2. Match each visible fragment to the actual audit by its initial position.
3. Establish source-to-drawing scale from all traced atom coordinates.
4. Measure rendered PNG ink inside the label's audited text box; PNG DPI
   metadata is not trusted because it may disagree with the export pixel size.
5. Project the required label translation onto its ORIGINAL connection line.
   Move only along that line; never change a vertical line into a slanted line
   or alter a branch angle to match a word centre. Do not change backbone nodes,
   connectivity, wedges or nested chemistry. A residual perpendicular offset
   must be diagnosed through source box/font/anchor measurements, not hidden.
6. Save a separate `_registered` CDX/PNG/MOL/audit and verify chemistry again.

The result reports per-label deltas, perpendicular residuals, width/height ratios, and whether font metrics
match within 15%. Ratios are diagnostic tolerances for a blurred source, not an
automatic visual acceptance threshold. A false `font_metrics_match` sets
`needs_presentation_review`; a perpendicular residual over one source pixel
also requires review by default. If the user permits a larger presentation
tolerance, set `source.acceptance.position_tolerance_px` in the source graph
(for example `5` means five ORIGINAL-image pixels, not five export pixels).
This changes the diagnostic review threshold only; it never moves additional
atoms, permits chemical errors, hides bonds, or proves final visual acceptance.
`predicted_center_error_source_px` describes the predicted word-centre residual
after constrained translation, not glyph-edge error or a measurement of the
final re-render. Compare the actual registered PNG with the source at matching
scale; verify visible connection lines and complete labels even inside tolerance.
Measure both ends of visible connection lines as well as the word boxes. If
the line direction and lettering fit but the line stops too far from the label,
check `source.style.margin_width_px` before moving the backbone or shrinking
all lettering. ChemDraw's default ACS margin can exceed the gap in the source.
Font width/height ratios are separate diagnostics; a font mismatch is not by
itself a failure if the actual differences meet the user's visual tolerance.
Measure the source boxes/font again instead of
pretending the output is perfect. The saved registered PNG still needs full-view
and local comparison, including the exact visible connection lines. KeepOpen
applies only to the final registered candidate, never both passes.

## Review and refine the actual final export

Image jobs run `review_source.py` after export. Its `source_review` output saves
`review.json`, `aligned-result.png`, and `source-left-result-right.png` at a common
source scale. It measures each supplied whole-word box in the actual final PNG,
reports edge and centre errors in original pixels, and never sets source_verified.
These metrics cover only supplied label boxes; inspect all backbone vertices,
carbonyl directions, ordinary atom labels and visible bond ends in the comparison.
Standalone use on an archived export:

```powershell
<venv-python> scripts/review_source.py --source source.jpg --graph source.graph.json --groups groups.json --cdxml final.cdxml --audit final_audit.cdxml --png final.png --outdir fresh-review
```

When over tolerance, diagnose before stopping at a partial result:

1. Recheck tight source ink boxes and the original connection lines, including
   a reused trace's terminal and carbonyl endpoints. Correct mistaken tracing
   from the actual source; do not move valid backbone vertices to fit labels.
2. Check Left/Right/Center against the attachment letter and visible line.
   Override only where the source calls for it. Then compare BOTH font width
   and height; a condensed source cannot be fitted by ordinary Arial height alone.
3. Make a small measured font family/em adjustment and, if visible line ends
   stop too far from text, adjust measured margin_width_px. Change one cause at
   a time, render to a fresh name and inspect the aligned final PNG. Archive each
   candidate and close its document. A few controlled candidates are enough to
   distinguish a presentation issue from genuinely unreadable source detail.
4. Accept based on the user's original-pixel tolerance, source chemistry and
   visibility. A 15% font-ratio diagnostic does not override that tolerance.
   Request a clearer image only for an actual unresolved source feature; a
   residual from wrong alignment/font or a padded box is not evidence that the
   source lacks chemical or positional information. If refinement still fails,
   report the exact remaining feature/error and attempted corrections.
