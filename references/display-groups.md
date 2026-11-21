# Preserve condensed labels from the image

`HOOC` represents an entire carboxylic acid group, including its carbon;
`OCH3` represents oxygen plus methyl with no visible internal O–C bond.
Do not replace either with a skeletal expansion when reproducing an image.
Do not globally show/hide carbon labels: that would alter unrelated atoms.

Keep the full expanded molecular graph in the MOL/SMILES for chemistry checks.
Provide an explicit presentation JSON using zero-based indices from that input:

```json
{"display_groups":[
  {"anchor":3,"atoms":[3,4,5],"label":"HOOC"},
  {"anchor":1,"atoms":[0,1],"label":"OCH3"}
]}
```

This example uses `COCC(=O)O`; inspect atom indices for each actual molecule.
`anchor` is the carbon of HOOC/COOH, oxygen of OCH3, or carbon of CH3.
`atoms` lists all atoms represented by that label. Exactly one external bond
must connect at the anchor. Groups cannot overlap or contain stereocentres.
The currently supported labels are HOOC, COOH, OCH3 and CH3; the selected
subgraph must match the requested label. Do not use R-group dummy atoms or
standalone text to fake these groups: that loses their chemical meaning.

```powershell
powershell -NoProfile -File scripts/draw.ps1 -Mol traced.mol -DisplayGroups presentation.json -Name faithful -OutDir .\out -KeepIntermediates
```

The exporter creates a ChemDraw Fragment node with a visible condensed label
and a nested chemical graph plus external connection point. Internal bonds
remain chemically editable but are not drawn separately. The external bond,
including wedge/hash style, remains connected to the displayed group.
ChemDraw formula text is stored in attachment-first order: visible `HOOC`
uses internal text `COOH` with right justification. Do not reverse this string
by hand after export; check the rendered PNG instead of guessing from XML.
ChemDraw's exported MOL must still match the complete original molecule.
After export, visually confirm the exact label order, subscripts, attachment
side, bond clipping and stereo against the source. A round-trip check alone
does not establish matching presentation. Do not automatically condense all
matching groups; apply only to groups shown condensed in the source.

If ChemDraw automatically reverses a label in a way the source does not,
specify `display_text` (OCH3/H3CO for methoxy, CH3/H3C for methyl, or the
matching HOOC/COOH acid label). It uses literal text and explicit subscript
runs while retaining the same nested chemistry. Optional `justification` is
Left, Right or Center. Choose Center with literal display_text when the source
connection approaches the middle of the whole word from above/below; inspect
the source connection rather than choosing by the word's left/right position
alone. See [label-registration.md](label-registration.md) for measured alignment.
These overrides are opt-in; existing formula-mode labels are
unchanged. Always inspect the rendered result rather than just the XML string.
When display_text is supplied without justification, the exporter chooses the
attachment side from the external bond and freezes LabelDisplay automatically.
A label to the left of its parent normally needs Right justification, so its
text extends away from the parent. This is independent of letter order: use
display_text CH3 for visible CH3 even on the left; do not substitute H3C to
compensate for alignment. Override justification only when the source calls for it.
Set justification on the fragment node via `LabelDisplay`: text-only
`LabelAlignment` can be recalculated by ChemDraw for a single attachment.
See the [ChemDraw CDXML specification](https://chemapps.stolaf.edu/iupac/cdx/sdk/properties/Node_LabelDisplay.htm).
