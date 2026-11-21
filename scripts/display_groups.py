"""Collapse explicitly selected terminal groups without discarding chemistry."""
import xml.etree.ElementTree as ET
from rdkit import Chem


def collapse_groups(xml, mol, groups):
    root = ET.fromstring(xml)
    page = root.find('page')
    nodes = page.findall('n')
    if len(nodes) != mol.GetNumAtoms():
        raise ValueError('Display groups require ordinary atom nodes')
    next_id = max(int(e.get('id', '0')) for e in root.iter()) + 1
    occupied = set()
    allowed = {'HOOC': 'O=CO', 'COOH': 'O=CO', 'OCH3': 'CO', 'CH3': 'C'}
    for group in groups:
        selected = set(group['atoms'])
        anchor = group['anchor']
        label = group['label']
        if label not in allowed or anchor not in selected or not selected or selected & occupied:
            raise ValueError('Unsupported, overlapping or invalid display group')
        if any(not isinstance(i, int) or i < 0 or i >= len(nodes) for i in selected):
            raise ValueError('Invalid atom index in display group')
        fragment = Chem.MolFromSmiles(Chem.MolFragmentToSmiles(mol, atomsToUse=sorted(selected)))
        expected = Chem.MolFromSmiles(allowed[label])
        if fragment is None or Chem.MolToSmiles(fragment) != Chem.MolToSmiles(expected):
            raise ValueError('Display label does not match selected chemistry')
        anchor_element = 8 if label == 'OCH3' else 6
        if mol.GetAtomWithIdx(anchor).GetAtomicNum() != anchor_element:
            raise ValueError('Wrong attachment atom for display label')
        boundary = [b for b in mol.GetBonds() if (b.GetBeginAtomIdx() in selected) != (b.GetEndAtomIdx() in selected)]
        if len(boundary) != 1 or anchor not in (boundary[0].GetBeginAtomIdx(), boundary[0].GetEndAtomIdx()):
            raise ValueError('Display group must have one external bond at anchor')
        if any(mol.GetAtomWithIdx(i).GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED for i in selected):
            raise ValueError('Cannot collapse a stereocentre')
        occupied |= selected
        ids = {nodes[i].get('id') for i in selected}
        outer = ET.Element('n', {'id': str(next_id), 'p': nodes[anchor].get('p'), 'NodeType': 'Fragment'})
        next_id += 1
        text_attrs = {'p': nodes[anchor].get('p'), 'LabelJustification': 'Right' if label == 'HOOC' else 'Left'}
        justification = group.get('justification')
        if justification is None and 'display_text' in group:
            other = next(i for i in (boundary[0].GetBeginAtomIdx(), boundary[0].GetEndAtomIdx()) if i not in selected)
            conf = mol.GetConformer()
            justification = 'Right' if conf.GetAtomPosition(other).x > conf.GetAtomPosition(anchor).x + 1e-6 else 'Left'
        if justification is not None:
            if justification not in ('Left', 'Right', 'Center'):
                raise ValueError('Invalid label justification')
            text_attrs.update(LabelJustification=justification, Justification=justification, LabelAlignment=justification)
            outer.set('LabelDisplay', justification)
        text = ET.SubElement(outer, 't', text_attrs)
        # Formula text is stored in attachment-first order. ChemDraw reverses
        # its display for right-aligned labels (COOH -> visible HOOC).
        if 'display_text' in group:
            import re
            variants = {'CH3': ('CH3', 'H3C'), 'OCH3': ('OCH3', 'H3CO', 'CH3O'), 'HOOC': ('HOOC',), 'COOH': ('COOH',)}
            literal = group['display_text']
            if literal not in variants[label]:
                raise ValueError('Display text must describe the same condensed group')
            # Literal text + explicit subscript runs prevents ChemDraw's
            # formula mode from reversing CH3/H3C based on bond direction.
            for run in re.findall(r'\d+|\D+', literal):
                ET.SubElement(text, 's', {'font': '3', 'size': '10', 'face': '32' if run.isdigit() else '0'}).text = run
        else:
            ET.SubElement(text, 's', {'font': '3', 'size': '10', 'face': '96'}).text = 'COOH' if label == 'HOOC' else label
        nested = ET.SubElement(outer, 'fragment', {'id': str(next_id)})
        next_id += 1
        for i in sorted(selected):
            page.remove(nodes[i])
            nested.append(nodes[i])
        for bond in list(page.findall('b')):
            begin, end = bond.get('B'), bond.get('E')
            if begin in ids and end in ids:
                page.remove(bond)
                nested.append(bond)
            elif begin in ids or end in ids:
                key = 'B' if begin in ids else 'E'
                bond.set(key, outer.get('id'))
        connection = str(next_id)
        next_id += 1
        ET.SubElement(nested, 'n', {'id': connection, 'NodeType': 'ExternalConnectionPoint', 'p': nodes[anchor].get('p')})
        ET.SubElement(nested, 'b', {'id': str(next_id), 'B': connection, 'E': nodes[anchor].get('id')})
        next_id += 1
        page.append(outer)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode')
