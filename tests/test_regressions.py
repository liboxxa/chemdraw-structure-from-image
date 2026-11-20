"""Local chemistry invariants; run with the skill RDKit venv."""
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from chemdraw_cdxml import build_cdxml, layout
from trace_graph import trace
from display_groups import collapse_groups


class Regressions(unittest.TestCase):
    def test_condensed_labels_keep_hidden_chemistry(self):
        mol = layout(Chem.MolFromSmiles('COCC(=O)O'), False)
        original = Chem.Mol(mol)
        xml, _ = build_cdxml(mol, 'groups')
        groups = json.loads((ROOT / 'tests/condensed.groups.json').read_text())['display_groups']
        root = ET.fromstring(collapse_groups(xml, original, groups))
        page = root.find('page')
        self.assertEqual([s.text for s in root.iter('s')], ['COOH', 'OCH3'])
        self.assertEqual(len(page.findall('b')), 2)
        self.assertEqual(len(list(root.iter('b'))), original.GetNumBonds() + 2)
        ids = [e.get('id') for e in page.iter() if e.get('id')]
        self.assertEqual(len(ids), len(set(ids)))

    def test_wrong_condensed_label_rejected(self):
        mol = layout(Chem.MolFromSmiles('COCC(=O)O'), False)
        original = Chem.Mol(mol)
        xml, _ = build_cdxml(mol, 'invalid')
        with self.assertRaises(ValueError):
            collapse_groups(xml, original, [{'anchor':3,'atoms':[3,4,5],'label':'OCH3'}])

    def test_external_stereo_bond_survives_condensing(self):
        mol = layout(Chem.MolFromSmiles('COCC(=O)O'), False)
        original = Chem.Mol(mol)
        xml, _ = build_cdxml(mol, 'stereo-display')
        root = ET.fromstring(xml)
        bond = next(b for b in root.find('page').findall('b') if {b.get('B'), b.get('E')} == {'3', '4'})
        bond.set('Display', 'WedgedHashBegin')
        bond_id = bond.get('id')
        result = ET.fromstring(collapse_groups(ET.tostring(root, encoding='unicode'), original,
            [{'anchor':1, 'atoms':[0,1], 'label':'OCH3'}]))
        displayed = next(b for b in result.find('page').findall('b') if b.get('id') == bond_id)
        self.assertEqual(displayed.get('Display'), 'WedgedHashBegin')
        self.assertEqual(displayed.get('E'), '4')
        self.assertNotEqual(displayed.get('B'), '3')

    def test_alkene_directions_are_not_wedges(self):
        for smiles in ('C/C=C/C', 'C/C=C\\C'):
            mol = layout(Chem.MolFromSmiles(smiles), False)
            xml, _ = build_cdxml(mol, 'alkene')
            self.assertFalse([b for b in ET.fromstring(xml).iter('b') if b.get('Display')])

    def test_macrocycle_graph(self):
        data = json.loads((ROOT / 'tests/macrocycle.graph.json').read_text())
        mol = trace(data)
        self.assertEqual(rdMolDescriptors.CalcMolFormula(mol), 'C19H22O7')
        self.assertEqual((mol.GetNumAtoms(), mol.GetNumBonds()), (26, 27))
        self.assertEqual(len(Chem.FindMolChiralCenters(mol)), 3)
        stereo = [b.GetStereo() for b in mol.GetBonds()]
        self.assertIn(Chem.BondStereo.STEREOE, stereo)
        self.assertIn(Chem.BondStereo.STEREOZ, stereo)
        restored = Chem.MolFromMolBlock(Chem.MolToMolBlock(mol))
        self.assertEqual(Chem.MolToSmiles(mol), Chem.MolToSmiles(restored))

    def test_unresolved_trace_blocks_export(self):
        with self.assertRaises(ValueError):
            trace({'uncertainties': ['unreadable bond']})


if __name__ == '__main__':
    unittest.main()
