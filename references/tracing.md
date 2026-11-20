# Audited coordinate graphs

Create JSON with `atoms` and `bonds`, zero-based atom indices. Coordinates are
pixel positions in the unmodified source (x right, y down). List all carbons,
including unlabeled endpoints. Record heteroatoms separately from attached H
labels; RDKit computes ordinary implicit H by valence.

```json
{"atoms":[{"element":"C","x":10,"y":10},
          {"element":"O","x":40,"y":10}],
 "bonds":[{"begin":0,"end":1,"order":1}], "uncertainties":[]}
```

Optional atom keys: integer `charge`, `isotope`. Bond `order`: 1, 2 or 3.
Optional `label`: H, C, CH, CH2 or CH3 (must match that atom's valence).
Represent every explicitly drawn H as a separate H atom and its actual bond.
Use `draw.ps1 -SourceGraph graph.json` to carry notation into the final drawing;
MOL alone can omit redundant wedges even when its chemistry is equivalent.
Single-bond `stereo`: `up` (solid wedge) or `down` (hashed wedge); `begin`
must be the narrow end at the stereocentre. Omit stereo for plain bonds.
Do not assign R/S by eye and then guess @/@@. The converter derives tetrahedral
stereo from the traced wedge directions and double-bond stereo from coordinates.
Nonempty `uncertainties` blocks export. Do not use this schema for wavy bonds,
enhanced stereo, query atoms or partially visible structures.

Run trace_graph.py, inspect canonical isomeric SMILES, then pass the MOL to
draw.ps1. A successful MOL round-trip catches serialization errors. Compare
the actual PNG too: source coordinates can preserve source crowding. Move a
label's atom slightly outward along the original bond if its glyph hides a
short hash; retain connectivity, wedge direction and alkene geometry, then rerun.

For the supplied macrocycle fixture, inspect the upper methyl wedge, the
interior hashed OH and bottom solid OH separately. The bottom label is clipped
in the original. Its OH reading is a manual interpretation. Aromatic ring:
one OH and one methoxy; macrocycle: ester O, two carbonyl O, two OH, two C=C.
The trace gives C19H22O7, 26 heavy atoms, 27 bonds and three assigned centres.
These counts check transcription consistency; they do not independently prove
the interpretation of the source.
