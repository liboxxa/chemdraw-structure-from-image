#!/usr/bin/env python3
"""Verify that ChemDraw interpreted a drawing exactly as requested.

ChemDraw writes the document back out as a MOL file; this script compares that
round-trip with the intended structure:

* ordinary molecules: canonical SMILES must be identical (catches lost
  aromaticity, wrong charges, missing hydrogens, changed bond orders);
* structures with R-groups / dummy atoms: SMILES comparison is meaningless, so
  the generic labels are checked against the atom symbols in the molfile.

Usage:
    python verify.py --expected "CC(=O)Oc1ccccc1C(=O)O" --mol drawing.mol

Prints JSON: {"ok": true, "match": true|false|null, ...}
"""

import argparse
import json
import sys


def canon(smiles):
    from rdkit import Chem
    m = Chem.MolFromSmiles(smiles)
    return Chem.MolToSmiles(m) if m else None


def mol_symbols(path):
    """Atom symbols from a V2000 molfile, in order."""
    symbols = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    try:
        counts = lines[3]
        natoms = int(counts[0:3])
    except Exception:
        return symbols
    for line in lines[4:4 + natoms]:
        symbols.append(line[31:34].strip())
    return symbols


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--expected", required=True)
    ap.add_argument("--mol", required=True)
    ap.add_argument("--labels", help="comma separated R-group labels in atom order")
    args = ap.parse_args()

    from rdkit import Chem
    from rdkit.Chem import rdMolDescriptors

    expected = Chem.MolFromSmiles(args.expected)
    if expected is None:
        print(json.dumps({"ok": False, "error": "expected SMILES is invalid",
                          "expected": args.expected}, ensure_ascii=False))
        return 1

    dummies = [a for a in expected.GetAtoms() if a.GetAtomicNum() == 0]
    if dummies:
        wanted = []
        supplied = [l.strip() for l in (args.labels or "").split(",") if l.strip()]
        for i, a in enumerate(dummies):
            if i < len(supplied):
                wanted.append(supplied[i])
                continue
            try:
                wanted.append(a.GetProp("atomLabel") or "R")
            except Exception:
                wanted.append("R")
        written = mol_symbols(args.mol)
        missing = [w for w in wanted if w not in written]
        print(json.dumps({
            "ok": True,
            "match": False,
            "error": "Label presence alone cannot verify R-group connectivity; graph verification required",
            "skipped_smiles": "structure contains R-group / dummy atoms",
            "expected_labels": wanted,
            "chemdraw_labels": written,
            "missing": missing,
        }, ensure_ascii=False))
        return 2

    exp = Chem.MolToSmiles(expected)
    mol = Chem.MolFromMolFile(args.mol, sanitize=True, removeHs=True)
    if mol is None:
        print(json.dumps({"ok": False, "error": "ChemDraw's MOL could not be parsed",
                          "expected": exp}, ensure_ascii=False))
        return 1

    got = Chem.MolToSmiles(mol)
    result = {"ok": True, "match": bool(got == exp), "expected": exp, "chemdraw": got}
    if not result["match"]:
        result["expected_formula"] = rdMolDescriptors.CalcMolFormula(expected)
        result["chemdraw_formula"] = rdMolDescriptors.CalcMolFormula(mol)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["match"] else 2


if __name__ == "__main__":
    sys.exit(main())
