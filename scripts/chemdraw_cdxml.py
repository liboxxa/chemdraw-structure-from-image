#!/usr/bin/env python3
"""Convert a SMILES string or MDL molfile into a ChemDraw CDXML drawing
pre-configured with ACS Document 1996 document settings.

ChemDraw 22 opens the result natively (double-click, or see run-chemdraw.ps1).
Coordinates come from RDKit; the layout is centred on a US-Letter drawing area
(540 x 720 pt) with 0.5 in margins, i.e. the ACS 1996 page geometry.

Usage:
    python chemdraw_cdxml.py --smiles "CC(=O)Oc1ccccc1C(=O)O" --out aspirin.cdxml
    python chemdraw_cdxml.py --mol structure.mol --out structure.cdxml --title "3a"

Prints a JSON summary on stdout (ok, out, smiles, formula, mw, atoms, bonds, warnings).
"""

import argparse
import json
import math
import sys

# ACS Document 1996 preset values (ChemDraw "ACS Document 1996.cds").
ACS = {
    "BondLength": 14.4,   # pt
    "BoldWidth": 2.0,
    "LineWidth": 0.6,
    "MarginWidth": 1.6,
    "HashSpacing": 2.5,
    "ChainAngle": 120,
    "BondSpacing": 18.5,  # % of bond length (ChemDraw writes 18.5 for this sheet)
    "LabelSize": 10,
    "CaptionSize": 10,
}

PAGE_W, PAGE_H = 540.0, 720.0   # ACS 1996 drawing area (US Letter minus 0.5 in margins)
MARGIN = 36.0

HEADER = """<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE CDXML SYSTEM "http://www.cambridgesoft.com/xml/cdxml.dtd" >
<CDXML
 CreationProgram="ChemDraw 22.0.0.22"
 Name="{name}"
 BoundingBox="0 0 0 0"
 FractionalWidths="yes"
 InterpretChemically="yes"
 ShowAtomQuery="yes"
 ShowAtomStereo="no"
 ShowAtomEnhancedStereo="yes"
 ShowAtomNumber="no"
 ShowResidueID="no"
 ShowBondQuery="yes"
 ShowBondRxn="yes"
 ShowBondStereo="no"
 ShowTerminalCarbonLabels="no"
 ShowNonTerminalCarbonLabels="no"
 HideImplicitHydrogens="no"
 LabelFont="3"
 LabelSize="{LabelSize}"
 LabelFace="96"
 CaptionFont="3"
 CaptionSize="{CaptionSize}"
 HashSpacing="{HashSpacing}"
 MarginWidth="{MarginWidth}"
 LineWidth="{LineWidth}"
 BoldWidth="{BoldWidth}"
 BondLength="{BondLength}"
 BondSpacing="{BondSpacing}"
 ChainAngle="{ChainAngle}"
 LabelJustification="Auto"
 CaptionJustification="Left"
 PrintMargins="36 36 36 36"
 color="0"
 bgcolor="1"
><colortable>
<color r="1" g="1" b="1"/>
<color r="0" g="0" b="0"/>
<color r="1" g="0" b="0"/>
<color r="1" g="1" b="0"/>
<color r="0" g="1" b="0"/>
<color r="0" g="1" b="1"/>
<color r="0" g="0" b="1"/>
<color r="1" g="0" b="1"/>
</colortable><fonttable>
<font id="3" charset="iso-8859-1" name="Arial"/>
</fonttable><page
 id="1"
 BoundingBox="0 0 {pw} {ph}"
 HeaderPosition="36"
 FooterPosition="36"
 PrintTrimMarks="yes"
 HeightPages="1"
 WidthPages="1"
>"""

FOOTER = """</page>
</CDXML>
"""


def xml_escape(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def load_molecule(args):
    from rdkit import Chem
    if args.smiles:
        mol = Chem.MolFromSmiles(args.smiles)
        if mol is None:
            raise SystemExit("ERROR: RDKit could not parse the SMILES string")
    elif args.mol:
        suppl = Chem.SDMolSupplier(args.mol, removeHs=False, sanitize=True)
        mols = [m for m in suppl if m is not None]
        if not mols:
            mol = Chem.MolFromMolFile(args.mol, removeHs=False, sanitize=True)
            if mol is None:
                raise SystemExit("ERROR: RDKit could not read the molfile")
        else:
            mol = mols[0]
    else:
        raise SystemExit("ERROR: pass --smiles or --mol")
    return mol


def layout(mol, use_coordgen, preserve=False):
    from rdkit.Chem import AllChem
    # A molfile may contain deliberately chosen coordinates and stereo bond
    # directions. Preserve them unless the caller explicitly requests relayout.
    if preserve and mol.GetNumConformers() > 0 and not use_coordgen:
        return mol
    mol = AllChem.AddHs(mol, addCoords=False)
    ok = False
    if use_coordgen:
        try:
            from rdkit.Chem import rdCoordGen
            rdCoordGen.AddCoords(mol)
            ok = True
        except Exception:
            ok = False
    if not ok:
        AllChem.Compute2DCoords(mol)
    return AllChem.RemoveHs(mol)


def median_bond_length(mol):
    conf = mol.GetConformer()
    lens = []
    for b in mol.GetBonds():
        p1, p2 = conf.GetAtomPosition(b.GetBeginAtomIdx()), conf.GetAtomPosition(b.GetEndAtomIdx())
        d = math.hypot(p1.x - p2.x, p1.y - p2.y)
        if d > 1e-6:
            lens.append(d)
    lens.sort()
    return lens[len(lens) // 2] if lens else 1.5


def build_cdxml(mol, name, title=None, bond_length=ACS["BondLength"], fit=True, labels=None, preserve_wedges=False):
    from rdkit import Chem
    conf = mol.GetConformer()
    labels = [l.strip() for l in (labels or []) if l and l.strip()]
    label_i = 0
    source_wedges = {}
    if preserve_wedges:
        for b in mol.GetBonds():
            if b.HasProp('_MolFileBondStereo'):
                code = b.GetIntProp('_MolFileBondStereo')
                if code in (1, 6):
                    source_wedges[b.GetIdx()] = 'WedgeBegin' if code == 1 else 'WedgedHashBegin'

    xs = [conf.GetAtomPosition(i).x for i in range(mol.GetNumAtoms())]
    ys = [conf.GetAtomPosition(i).y for i in range(mol.GetNumAtoms())]
    cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0

    original_bond = median_bond_length(mol)
    scale = bond_length / original_bond
    avail_w = PAGE_W - 2 * MARGIN - 30
    avail_h = PAGE_H - 2 * MARGIN - 60
    span_x = (max(xs) - min(xs)) or 1e-6
    span_y = (max(ys) - min(ys)) or 1e-6
    if fit:
        scale = min(scale, avail_w / span_x, avail_h / span_y)

    tx, ty = PAGE_W / 2.0, PAGE_H / 2.0

    def pt(i):
        p = conf.GetAtomPosition(i)
        # CDXML y axis grows downwards, RDKit's grows upwards -> flip.
        return (round((p.x - cx) * scale + tx, 3), round(ty - (p.y - cy) * scale, 3))

    coords = [pt(i) for i in range(mol.GetNumAtoms())]
    xmin = min(c[0] for c in coords) if coords else tx
    xmax = max(c[0] for c in coords) if coords else tx
    ymax = max(c[1] for c in coords) if coords else ty

    # ChemDraw draws aromatic rings in ACS style as alternating single/double
    # bonds, so emit a Kekule structure instead of "1.5" aromatic bonds.
    try:
        Chem.Kekulize(mol, clearAromaticFlags=True)
    except Exception:
        pass

    # WedgeMolBonds must see the *screen* coordinates. Running it on RDKit's
    # y-up coordinates and then reflecting the drawing reverses R/S visually.
    # Put the transformed (y-down) coordinates in a temporary conformer first.
    Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
    screen_conf = mol.GetConformer()
    for i, (x, y) in enumerate(coords):
        screen_conf.SetAtomPosition(i, (x, y, 0.0))
    if not (preserve_wedges and source_wedges):
        Chem.WedgeMolBonds(mol, screen_conf)
    wedge = {}
    for b in mol.GetBonds():
        d = b.GetBondDir()
        # CDXML's wedge semantics are opposite after the y-axis reflection.
        if d == Chem.BondDir.BEGINWEDGE:
            wedge[b.GetIdx()] = "WedgedHashBegin"
        elif d == Chem.BondDir.BEGINDASH:
            wedge[b.GetIdx()] = "WedgeBegin"
    if preserve_wedges and source_wedges:
        wedge = source_wedges
    if mol.HasProp('_SourceGraph'):
        # MOL may omit a redundant wedge when the same centre also has a
        # wedged explicit H. The audited source graph remains authoritative.
        wedge = {b.GetIdx(): b.GetProp('_SourceDisplay') for b in mol.GetBonds() if b.HasProp('_SourceDisplay')}

    parts = [HEADER.format(name=xml_escape(name), pw=int(PAGE_W), ph=int(PAGE_H), **ACS)]

    # Object IDs must be unique across atoms, bonds, and captions. Allocate the
    # caption only after atoms/bonds so it can never collide with atom id=2.
    next_id = 2
    caption_id = None

    atom_ids = []
    for i, atom in enumerate(mol.GetAtoms()):
        x, y = coords[i]
        attrs = [f'p="{x} {y}"']
        sym = atom.GetSymbol()
        if sym == "*":
            label = "R"
            try:
                label = atom.GetProp("atomLabel") or "R"
            except Exception:
                pass
            if label_i < len(labels):
                label = labels[label_i]
            label_i += 1
            atom_ids.append(next_id)
            # ChemDraw renders generic labels (R groups, Ar, ...) as
            # "GenericNickname" nodes that carry their own text object.
            parts.append(
                f'<n id="{next_id}" p="{x} {y}" NodeType="GenericNickname" '
                f'NumHydrogens="0" NeedsClean="yes" AS="N" GenericNickname="{xml_escape(label)}">'
                f'<t p="{x} {y}" LineHeight="auto" LabelJustification="Left">'
                f'<s font="3" size="10" color="0" face="96">{xml_escape(label)}</s></t></n>\n'
            )
            next_id += 1
            continue
        elif sym != "C":
            # CDXML stores the atomic number, not the element symbol
            attrs.append(f'Element="{atom.GetAtomicNum()}"')
        chg = atom.GetFormalCharge()
        if chg:
            attrs.append(f'Charge="{chg}"')
        iso = atom.GetIsotope()
        if iso:
            attrs.append(f'Isotope="{iso}"')
        hs = atom.GetNumExplicitHs()
        if hs:
            attrs.append(f'NumHydrogens="{hs}"')
        # isolated ions / bare heteroatoms need their hydrogens spelled out
        if atom.GetDegree() == 0 and sym != "C":
            total_h = atom.GetTotalNumHs()
            if total_h and not hs:
                attrs.append(f'NumHydrogens="{total_h}"')
        if atom.GetAtomMapNum():
            attrs.append(f'AtomMap="{atom.GetAtomMapNum()}"')
        atom_ids.append(next_id)
        if atom.HasProp('_SourceLabel'):
            text = xml_escape(atom.GetProp('_SourceLabel'))
            parts.append(f'<n id="{next_id}" ' + ' '.join(attrs) + f'><t p="{x} {y}"><s font="3" size="10" face="96">{text}</s></t></n>\n')
        else:
            parts.append(f'<n id="{next_id}" ' + " ".join(attrs) + "/>\n")
        next_id += 1

    order_txt = {1.0: "1", 2.0: "2", 3.0: "3"}
    for b in mol.GetBonds():
        begin = atom_ids[b.GetBeginAtomIdx()]
        end = atom_ids[b.GetEndAtomIdx()]
        order = order_txt.get(b.GetBondTypeAsDouble(), "1.5")
        if b.HasProp('_SourceOrder'):
            order = b.GetProp('_SourceOrder')
        attrs = [f'B="{begin}"', f'E="{end}"']
        if order != "1":
            attrs.append(f'Order="{order}"')
        display = wedge.get(b.GetIdx())
        if display:
            attrs.append(f'Display="{display}"')
        parts.append(f'<b id="{next_id}" ' + " ".join(attrs) + "/>\n")
        next_id += 1

    if title:
        caption_id = next_id
        next_id += 1
        ty_caption = min(ymax + 30.0, PAGE_H - MARGIN - 12)
        parts.append(
            f'<t id="{caption_id}" p="{(xmin + xmax) / 2.0:.1f} {ty_caption:.1f}" '
            f'Justification="Center" LineHeight="auto" LabelJustification="Center">'
            f'<s font="3" size="10" face="96">{xml_escape(title)}</s></t>\n'
        )

    parts.append(FOOTER)
    used_bond = round(scale * original_bond, 2)
    return "".join(parts), used_bond


def formula(mol):
    try:
        from rdkit.Chem import rdMolDescriptors
        return rdMolDescriptors.CalcMolFormula(mol)
    except Exception:
        return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--smiles")
    ap.add_argument("--mol")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", help="optional caption printed under the structure")
    ap.add_argument("--bond-length", type=float, default=ACS["BondLength"])
    ap.add_argument("--coordgen", action="store_true",
                    help="use RDKit's CoordGen layout (nicer for fused rings)")
    ap.add_argument("--labels", help="comma separated labels for dummy atoms (e.g. R1,R2)")
    ap.add_argument("--display-groups", help="JSON file of explicit condensed source labels")
    ap.add_argument("--source-graph", help="audited graph for exact source wedge placement and explicit atom labels")
    ap.add_argument("--preserve-coordinates", action="store_true",
                    help="keep coordinates from --mol instead of computing a new layout")
    args = ap.parse_args()

    from rdkit import Chem
    from rdkit.Chem import Descriptors

    mol = load_molecule(args)
    mol = layout(mol, args.coordgen, preserve=bool(args.mol and args.preserve_coordinates))
    smiles = Chem.MolToSmiles(mol)
    chemistry = Chem.Mol(mol)
    source_data = None
    source_unit_bond = median_bond_length(mol)
    if args.source_graph:
        if not args.mol or not args.preserve_coordinates or args.coordgen:
            raise ValueError('--source-graph requires preserved MOL coordinates')
        from source_presentation import apply_source_presentation
        with open(args.source_graph, encoding='utf-8-sig') as fh:
            source_data = json.load(fh)
            apply_source_presentation(mol, source_data)

    label_values = args.labels.split(",") if args.labels else None
    dummy_count = sum(1 for a in mol.GetAtoms() if a.GetAtomicNum() == 0)
    if label_values is not None and len([x for x in label_values if x.strip()]) != dummy_count:
        raise SystemExit(f"ERROR: --labels count must equal dummy atom count ({dummy_count})")
    xml, used_bond = build_cdxml(mol, name=args.out.split("\\")[-1].split("/")[-1],
                                 title=args.title, bond_length=args.bond_length,
                                 labels=label_values,
                                 preserve_wedges=bool(args.mol and args.preserve_coordinates and not args.coordgen))
    if args.display_groups:
        from display_groups import collapse_groups
        with open(args.display_groups, encoding='utf-8-sig') as fh:
            xml = collapse_groups(xml, chemistry, json.load(fh).get('display_groups', []))
    source_style = None
    if source_data:
        from source_style import apply_source_style
        xml, source_style = apply_source_style(xml, source_data.get('source', {}), used_bond / source_unit_bond)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(xml)

    print(json.dumps({
        "ok": True,
        "out": args.out,
        "smiles": smiles,
        "formula": formula(mol),
        "mw": round(Descriptors.MolWt(mol), 2),
        "atoms": mol.GetNumAtoms(),
        "bonds": mol.GetNumBonds(),
        "stereocentres": len(Chem.FindMolChiralCenters(mol, includeUnassigned=True)),
        "bond_length": used_bond,
        "net_charge": sum(a.GetFormalCharge() for a in mol.GetAtoms()),
        "fragments": len(Chem.GetMolFrags(mol)),
        "source_style": source_style,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
