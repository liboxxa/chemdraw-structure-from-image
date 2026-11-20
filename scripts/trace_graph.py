"""Convert a visually audited pixel-coordinate graph to MOL (no OCR guesses).

JSON: atoms [{element,x,y}], bonds [{begin,end,order,stereo?}]. Indices are
zero based; stereo up/down has its narrow end at begin. Coordinates are y-down.
Uncertain features belong in uncertainties; nonempty uncertainties block export.
"""
import argparse
import json
from pathlib import Path
from rdkit import Chem


def trace(data):
    if data.get('uncertainties'):
        raise ValueError('Unresolved image features: ' + str(data['uncertainties']))
    rw = Chem.RWMol()
    for item in data['atoms']:
        a = Chem.Atom(item.get('element', 'C'))
        a.SetFormalCharge(item.get('charge', 0))
        a.SetIsotope(item.get('isotope', 0))
        rw.AddAtom(a)
    types = {1: Chem.BondType.SINGLE, 2: Chem.BondType.DOUBLE, 3: Chem.BondType.TRIPLE}
    for b in data['bonds']:
        rw.AddBond(b['begin'], b['end'], types[b.get('order', 1)])
        if b.get('stereo'):
            if b.get('order', 1) != 1 or b['stereo'] not in ('up', 'down'):
                raise ValueError('Stereo must be up/down on a single bond')
            rw.GetBondBetweenAtoms(b['begin'], b['end']).SetBondDir(
                Chem.BondDir.BEGINWEDGE if b['stereo'] == 'up' else Chem.BondDir.BEGINDASH)
    mol = rw.GetMol()
    Chem.SanitizeMol(mol)
    conf = Chem.Conformer(len(data['atoms']))
    conf.Set3D(False)
    for i, a in enumerate(data['atoms']):
        conf.SetAtomPosition(i, (float(a['x']), -float(a['y']), 0))
    mol.AddConformer(conf)
    Chem.AssignChiralTypesFromBondDirs(mol)
    Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
    Chem.SetBondStereoFromDirections(mol)
    for bond in mol.GetBonds():
        if bond.GetBondType() != Chem.BondType.DOUBLE:
            continue
        u, v = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        left = [a.GetIdx() for a in mol.GetAtomWithIdx(u).GetNeighbors() if a.GetIdx() != v]
        right = [a.GetIdx() for a in mol.GetAtomWithIdx(v).GetNeighbors() if a.GetIdx() != u]
        if not left or not right:
            continue
        p, q = conf.GetAtomPosition(u), conf.GetAtomPosition(v)
        a, b = conf.GetAtomPosition(left[0]), conf.GetAtomPosition(right[0])
        cross_a = (q.x-p.x)*(a.y-p.y)-(q.y-p.y)*(a.x-p.x)
        cross_b = (q.x-p.x)*(b.y-q.y)-(q.y-p.y)*(b.x-q.x)
        if abs(cross_a * cross_b) < 1e-8:
            raise ValueError('Ambiguous collinear double bond geometry')
        bond.SetStereoAtoms(left[0], right[0])
        bond.SetStereo(Chem.BondStereo.STEREOZ if cross_a * cross_b > 0 else Chem.BondStereo.STEREOE)
    # Infer alkene stereo from the traced geometry rather than a guessed name.
    block = Chem.MolToMolBlock(mol)
    # Visible H atoms are drawing objects, including wedges to H. Removing
    # them preserves chemical identity but destroys the source presentation.
    result = Chem.MolFromMolBlock(block, removeHs=False)
    if result is None:
        raise ValueError('Traced graph failed MOL round-trip')
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('graph')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    mol = trace(json.loads(Path(args.graph).read_text(encoding='utf-8-sig')))
    Chem.MolToMolFile(mol, args.out)
    print(json.dumps({'ok': True, 'mol': args.out, 'smiles': Chem.MolToSmiles(mol)}))


if __name__ == '__main__':
    main()
