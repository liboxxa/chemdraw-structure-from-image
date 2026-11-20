# What the complex-image regression exposed

A 352x340 macrocycle image was identified as a known compound. An agent
substituted database isomeric SMILES, ran automatic layout and optimized one
methyl's angle. The output passed a chemical round-trip but moved the small
rings, changed the macrocycle's shape and omitted two visible H labels.
It treated three chemical warnings as harmless without reading their messages.
Replaying its preserved tuned MOL reproduced all three warnings: an unlabeled
atom connected to two collinear bonds may appear invisible. Thus even a
chemically equivalent graph can lose visible carbon vertices in its depiction.
These steps do not establish image reproduction. The transcript alone cannot
prove that every chemical assignment was wrong: equivalent structures can look
very different. Preserve this distinction when explaining the failure.

Two serializer issues were reproducible: RDKit's default MOL reader removes
explicit H, and MOL writing may omit one of two visible stereobonds at the same
centre. `trace_graph.py` now retains H. `draw.ps1 -SourceGraph` additionally
supplies the audited graph to the CDXML generator to restore the exact source
stereobond endpoints, irrespective of a chemically equivalent MOL depiction.
Each atom may specify `label` as H, C, CH, CH2 or CH3 when valid for its valence.
The generator validates the atom/bond indices before applying source notation.

`tests/complex-source.graph.json` is a manual coordinate trace of that image;
`tests/complex-source.groups.json` records its condensed labels. It contains
57 heavy atoms plus two visible H atoms, 14 stereocentres, and C44H69NO12.
Run with a fresh output name:

```powershell
powershell -NoProfile -File scripts/draw.ps1 -SourceGraph tests/complex-source.graph.json -DisplayGroups tests/complex-source.groups.json -Name complex-check -OutDir tests/output -KeepIntermediates
```

Acceptance has three independent parts:

1. Source transcription: every atom/bond/centre corresponds to the actual image;
   neither a formula nor a database identity proves this.
2. Chemical export: the complete isomeric MOL round-trip matches the traced graph.
3. Presentation: full-view source/output match, visible H/CH2 and label order
   match, each source wedge/hash is on the same bond, and local labels are clear.

Do not call a result final because only part 2 passed. Keep the graph, source
path, presentation configuration and audit artifacts until all parts are reviewed.
The test fixture is a transcription, not a universal guarantee of OCR accuracy.
For ACS font readability, two terminal label endpoints were adjusted near
their source positions; the ring/backbone coordinates were retained. This is
a regression drawing, not a pixel-identical facsimile or a substitute for
final source-by-source visual acceptance.

Compatibility: SMILES automatic layouts and default condensed-label behavior
remain available. New source-label overrides are opt-in. Regression tests also
retain the previous C19 macrocycle, carboxyl/methoxy and E/Z cases.
