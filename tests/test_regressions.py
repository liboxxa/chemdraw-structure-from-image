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


class Regressions(unittest.TestCase):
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
