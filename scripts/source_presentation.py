"""Attach audited source notation to the atom-index-preserving traced MOL."""
def apply_source_presentation(mol, data):
    from rdkit import Chem
    from trace_graph import trace
    if data.get('uncertainties') or len(data['atoms']) != mol.GetNumAtoms():
        raise ValueError('Unresolved or mismatched source graph')
    if len(data['bonds']) != mol.GetNumBonds():
        raise ValueError('Source bond count mismatch')
    expected = trace(data)
    if Chem.MolToSmiles(expected) != Chem.MolToSmiles(mol):
        raise ValueError('Source chemistry differs from the input MOL')
    for i, item in enumerate(data['atoms']):
        atom = mol.GetAtomWithIdx(i)
        if atom.GetSymbol() != item.get('element', 'C'):
            raise ValueError('Source atom order mismatch')
        p = mol.GetConformer().GetAtomPosition(i)
        if abs(p.x - float(item['x'])) > .01 or abs(p.y + float(item['y'])) > .01:
            raise ValueError('MOL coordinates do not match the source trace; automatic relayout is not source reproduction')
        label = item.get('label')
        if label:
            valid = {('H', 0): 'H', ('C', 0): 'C', ('C', 1): 'CH', ('C', 2): 'CH2', ('C', 3): 'CH3'}
            expected = valid.get((atom.GetSymbol(), atom.GetTotalNumHs()))
            if label != expected:
                raise ValueError('Explicit atom label does not match chemistry')
            atom.SetProp('_SourceLabel', label)
    seen = set()
    for entry in data['bonds']:
        u, v = entry['begin'], entry['end']
        bond = mol.GetBondBetweenAtoms(u, v)
        key = tuple(sorted((u,v)))
        source_order = entry.get('order', 1)
        aromatic_kekule = bond is not None and bond.GetIsAromatic() and source_order in (1, 2)
        if key in seen or bond is None or (bond.GetBondTypeAsDouble() != source_order and not aromatic_kekule):
            raise ValueError('Source connectivity or bond order mismatch')
        seen.add(key)
        bond.SetProp('_SourceOrder', str(source_order))
        if entry.get('stereo'):
            if bond.GetBeginAtomIdx() != u or entry['stereo'] not in ('up', 'down'):
                raise ValueError('Source wedge endpoint mismatch')
            bond.SetProp('_SourceDisplay', 'WedgeBegin' if entry['stereo'] == 'up' else 'WedgedHashBegin')
    mol.SetBoolProp('_SourceGraph', True)
