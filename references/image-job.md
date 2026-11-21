# One image, one source-bound job

The prior failure succeeded on one image using a fixture, then quietly used a
database SMILES/automatic layout on the next image. Zero warnings and a matching
SMILES do not make that an image reproduction. Every new image gets a new trace.

`source_job.py prepare` makes a source copy, 3x viewing aid and an empty graph.
Use original pixel coordinates: divide positions measured on the viewing aid
by 3. Keep the generated `source.sha256`. Fill `atoms`, `bonds`, and any visible
`display_groups`; remove `uncertainties` only after resolving them.

Measure source typography as well. Set source.style.label_font_size_px using
the font em height in ORIGINAL pixels: a capital glyph typically occupies about
0.72 of the em. This is a starting estimate; compare the final glyph/bond ratio
and refine the measurement if needed. It avoids forcing 10 pt lettering into a
source whose lettering was much smaller relative to its bonds. Optional
line_width_px and bold_width_px preserve measured source stroke proportions.
If the actual export leaves a visibly larger gap between labels and connecting
bonds, measure that gap in the original and optionally set
`source.style.margin_width_px`. This sets ChemDraw's label/bond margin under
the same source scale (zero is allowed). The ordinary ACS margin stays unchanged
when omitted. Reinspect every label/bond junction after changing this document
setting; correct source spacing must not create ink overlaps elsewhere.
Do not rotate or move the backbone just to compensate for incorrect label size.
Check both text height AND width. If the source uses a condensed face, setting
ordinary Arial from cap height alone can make words too wide. Set optional
source.style.font_family to an installed matching family (e.g. Arial Narrow)
and recheck actual export metrics. Do not shrink height just to hide excess width.
When tracing condensed labels, distinguish the chemical group's attachment-side
label anchor from the centre of the entire printed word; inspect its bounding
box and the actual source connection line. Left-side literals normally use Right
justification. A wrong anchor can shift the word even with the correct font.

```json
{"source":{"sha256":"hash produced by prepare"},
 "atoms":[{"element":"C","x":20,"y":30,"label":"CH3"},
          {"element":"O","x":40,"y":40}],
 "bonds":[{"begin":0,"end":1,"order":1}],
 "display_groups":[],"uncertainties":[]}
```

For a source OCH3 group use the full O/C graph and a `display_groups` entry
as described in display-groups.md. Exact display_text variants include OCH3,
H3CO and CH3O, all with label OCH3. CH3/H3C is a singleton carbon group or a
visible CH3 atom label. Do not replace text labels with bare endpoints.

Plain bonds carry no `stereo`; add up/down only where the source draws a wedge
or hash, with begin at its narrow end. Do not fill all potential centres from
a named compound. Source geometry determines the actual drawn alkene geometry.
Foreign letters at the crop boundary are not atoms unless connected to the figure.

Run reproduce.ps1. It retains original image, input graph, presentation,
CDXML, CDX, PNG, MOL, warning audit and result JSON. Keep this job until reviewed.
Record the skill commit used separately when testing a particular revision.
Exports close their own ChemDraw document by default to avoid window buildup.
Use -KeepOpen only for a final result actively being reviewed; close the prior
owned candidate before keeping another open. Other and unsaved documents are
outside this cleanup scope.

Compare full source and full result, then inspect crops by corresponding atoms:

- Same ring shapes/positions, chain turns, branch attachment and double bonds.
- Same visible labels (including terminal CH3, not just chemical equivalence).
- Same wedges/hashes on the same bonds; no added database-only stereocentres.
- Complete labels, no clipping, no hidden single bonds or unlabeled collinear C.
- Chemical round-trip passes. Explain every warning; never use zero warnings
  as a substitute for the other checks.

If the source does not specify stereochemistry, preserving that omission is
correct. If the image is unreadable, state the exact unresolved feature rather
than delivering a standardized guessed structure. A source hash prevents using
the wrong fixture; it does not prove the transcription or visual comparison.
