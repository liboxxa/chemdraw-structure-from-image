# One image, one source-bound job

The prior failure succeeded on one image using a fixture, then quietly used a
database SMILES/automatic layout on the next image. Zero warnings and a matching
SMILES do not make that an image reproduction. Every new image gets a new trace.

`source_job.py prepare` makes a source copy, 3x viewing aid and an empty graph.
Use original pixel coordinates: divide positions measured on the viewing aid
by 3. Keep the generated `source.sha256`. Fill `atoms`, `bonds`, and any visible
`display_groups`; remove `uncertainties` only after resolving them.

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
