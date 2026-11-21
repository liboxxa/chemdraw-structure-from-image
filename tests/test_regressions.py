"""Local chemistry invariants; run with the skill RDKit venv."""
import json
import sys
import unittest
import tempfile
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from chemdraw_cdxml import build_cdxml, layout
from trace_graph import trace
from display_groups import collapse_groups
from source_presentation import apply_source_presentation
from source_job import sha256, validate_source
from source_style import apply_source_style
from register_labels import register_labels, raster_frame, actual_ink_box
from review_source import source_transform, measure_labels


class Regressions(unittest.TestCase):
    def test_raster_ink_measurement_does_not_use_padded_font_box(self):
        from PIL import Image,ImageDraw
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'render.png'
            im=Image.new('L',(450,200),255)
            ImageDraw.Draw(im).rectangle((50,60,100,80),fill=0)
            im.save(path)
            audit=ET.fromstring('<CDXML><page><fragment BoundingBox="10 20 60 40"/></page></CDXML>')
            frame=raster_frame(audit,path)
            measured=actual_ink_box(frame,[12,23,23,30])
            self.assertAlmostEqual(measured[0],14,places=2)
            self.assertAlmostEqual(measured[1],25.2,places=2)
            self.assertLess(measured[2],23)
            # Final-export review converts real ink, not the padded audit box,
            # into the original source frame using all original atom nodes.
            graph={'atoms':[{'x':0,'y':0},{'x':50,'y':0},{'x':0,'y':20}]}
            root=ET.fromstring('<CDXML><page><n id="2" p="10 20"/><n id="4" p="10 40"/><n id="10" NodeType="Fragment" p="60 20"><fragment><n id="3" p="60 20"/></fragment></n></page></CDXML>')
            node=ET.SubElement(audit.find('page/fragment'),'n',{'NodeType':'Fragment','p':'60 20'})
            ET.SubElement(node,'t',{'BoundingBox':'12 23 23 30'})
            groups={'display_groups':[{'anchor':1,'label':'CH3','label_box':[4,5,10,8]}]}
            rows,transform=measure_labels(graph,groups,root,audit,frame)
            self.assertEqual(transform,(1,10,20))
            self.assertAlmostEqual(rows[0]['actual_source_box'][0],4,places=2)
            self.assertAlmostEqual(rows[0]['actual_source_box'][1],5.2,places=2)
            self.assertLess(rows[0]['max_edge_error_source_px'],1.1)
            root.find('./page/n[@id="4"]').set('p','10 45')
            with self.assertRaises(ValueError):
                source_transform(graph,root)

    def test_source_label_registration_moves_only_the_outer_label(self):
        mol=layout(Chem.MolFromSmiles('COCC(=O)O'),False)
        original=Chem.Mol(mol)
        conf=original.GetConformer()
        graph={'atoms':[{'x':conf.GetAtomPosition(i).x,'y':-conf.GetAtomPosition(i).y} for i in range(6)],
               'bonds':[{'begin':b.GetBeginAtomIdx(),'end':b.GetEndAtomIdx()} for b in original.GetBonds()]}
        x,y=graph['atoms'][1]['x'],graph['atoms'][1]['y']
        group={'anchor':1,'atoms':[0,1],'label':'OCH3','display_text':'OCH3','label_box':[x-1,y-1,x+1,y+1]}
        xml,_=build_cdxml(mol,'register')
        xml=collapse_groups(xml,original,[group])
        root=ET.fromstring(xml)
        atom_nodes={int(n.get('id'))-2:n for n in root.iter('n') if int(n.get('id'))<8}
        src0,src1=graph['atoms'][:2]
        p0=tuple(map(float,atom_nodes[0].get('p').split()));p1=tuple(map(float,atom_nodes[1].get('p').split()))
        scale=(p1[0]-p0[0])/(src1['x']-src0['x'])
        tx,ty=p0[0]-scale*src0['x'],p0[1]-scale*src0['y']
        target=[(x-1)*scale+tx,(y-1)*scale+ty,(x+1)*scale+tx,(y+1)*scale+ty]
        fragment=next(n for n in root.iter('n') if n.get('NodeType')=='Fragment')
        old=tuple(map(float,fragment.get('p').split()))
        fragment.find('t').set('BoundingBox',' '.join(str(v+(2 if i%2==0 else -3)) for i,v in enumerate(target)))
        audit=ET.tostring(root,encoding='unicode')
        registered,report=register_labels(xml,audit,graph,{'display_groups':[group]})
        updated=ET.fromstring(registered)
        moved=next(n for n in updated.iter('n') if n.get('NodeType')=='Fragment')
        new=tuple(map(float,moved.get('p').split()))
        parent=tuple(map(float,atom_nodes[2].get('p').split()))
        vx,vy=old[0]-parent[0],old[1]-parent[1]
        amount=(-2*vx+3*vy)/(vx*vx+vy*vy)
        self.assertAlmostEqual(new[0],old[0]+amount*vx,places=3)
        self.assertAlmostEqual(new[1],old[1]+amount*vy,places=3)
        self.assertTrue(report['connection_directions_preserved'])
        self.assertTrue(report['font_metrics_match'])
        residual=report['max_predicted_center_error_source_px']
        self.assertGreater(residual,0)
        for threshold, expected in ((residual-.001,False),(residual,True),(residual+.001,True)):
            graph['source']={'acceptance':{'position_tolerance_px':threshold}}
            same_xml,metrics=register_labels(xml,audit,graph,{'display_groups':[group]})
            self.assertEqual(same_xml,registered)
            self.assertEqual(metrics['position_metrics_match'],expected)
        for invalid in (-1,True,float('nan'),float('inf'),'5'):
            graph['source']['acceptance']['position_tolerance_px']=invalid
            with self.assertRaises(ValueError):
                register_labels(xml,audit,graph,{'display_groups':[group]})
        original_positions={n.get('id'):n.get('p') for n in ET.fromstring(xml).iter('n') if n.get('NodeType')!='Fragment'}
        updated_positions={n.get('id'):n.get('p') for n in updated.iter('n') if n.get('NodeType')!='Fragment'}
        self.assertEqual(original_positions,updated_positions)

    def test_source_aromatic_kekule_bonds_preserve_drawn_positions(self):
        data = {'atoms':[{'element':'C','x':30*math.cos(i*math.pi/3),'y':30*math.sin(i*math.pi/3)} for i in range(6)],
                'bonds':[{'begin':i,'end':(i+1)%6,'order':2 if i%2==0 else 1} for i in range(6)],'uncertainties':[]}
        mol = trace(data)
        apply_source_presentation(mol, data)
        xml,_ = build_cdxml(mol,'aromatic-source',preserve_wedges=True)
        actual = {(int(b.get('B'))-2,int(b.get('E'))-2):int(b.get('Order','1')) for b in ET.fromstring(xml).iter('b')}
        self.assertEqual(actual, {(b['begin'],b['end']):b['order'] for b in data['bonds']})

    def test_source_font_proportions_are_opt_in(self):
        xml = '<CDXML LabelSize="10"><page><n><t><s size="10">O</s></t></n></page></CDXML>'
        unchanged, info = apply_source_style(xml, {}, .5)
        self.assertEqual(unchanged, xml)
        self.assertIsNone(info)
        result, info = apply_source_style(xml, {'style':{'label_font_size_px':16}}, .5)
        root = ET.fromstring(result)
        self.assertEqual(float(root.get('LabelSize')),8)
        self.assertEqual(float(next(root.iter('s')).get('size')),8)
        with self.assertRaises(ValueError):
            apply_source_style(xml, {'style':{'label_font_size_px':-2}}, .5)

    def test_source_condensed_font_is_explicit(self):
        xml='<CDXML><fonttable><font id="3" name="Arial"/></fonttable><page/></CDXML>'
        result, info=apply_source_style(xml,{'style':{'label_font_size_px':20,'font_family':'Arial Narrow'}},.5)
        self.assertEqual(ET.fromstring(result).find('./fonttable/font').get('name'),'Arial Narrow')
        self.assertEqual(info['font_family'],'Arial Narrow')

    def test_source_label_margin_is_optional_and_scaled(self):
        xml='<CDXML MarginWidth="1.6"><page/></CDXML>'
        result,_=apply_source_style(xml,{'style':{'label_font_size_px':20}},.5)
        self.assertEqual(ET.fromstring(result).get('MarginWidth'),'1.6')
        for margin in (0,1.5):
            result,_=apply_source_style(xml,{'style':{'label_font_size_px':20,'margin_width_px':margin}},.5)
            self.assertEqual(float(ET.fromstring(result).get('MarginWidth')),margin*.5)
        for invalid in (-1,True,float('nan'),float('inf'),'1'):
            with self.assertRaises(ValueError):
                apply_source_style(xml,{'style':{'label_font_size_px':20,'margin_width_px':invalid}},.5)

    def test_source_job_rejects_wrong_image_and_empty_trace(self):
        with tempfile.TemporaryDirectory() as td:
            image = Path(td) / 'source.png'
            graph = Path(td) / 'graph.json'
            image.write_bytes(b'one exact source image')
            data = {'source': {'sha256': sha256(image)},
                    'atoms':[{'element':'C','x':0,'y':0},{'element':'C','x':1,'y':1}],
                    'bonds':[{'begin':0,'end':1}], 'uncertainties':[]}
            graph.write_text(json.dumps(data), encoding='utf-8')
            self.assertTrue(validate_source(image, graph)['ok'])
            image.write_bytes(b'a different image')
            with self.assertRaises(ValueError):
                validate_source(image, graph)
            data['source']['sha256'] = sha256(image)
            data['uncertainties'] = ['unreadable side chain']
            graph.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError):
                validate_source(image, graph)

    def test_complex_source_keeps_visible_h_wedges_and_layout(self):
        data = json.loads((ROOT / 'tests/complex-source.graph.json').read_text())
        mol = trace(data)
        self.assertEqual(sum(a.GetAtomicNum() == 1 for a in mol.GetAtoms()), 2)
        self.assertEqual(rdMolDescriptors.CalcMolFormula(mol), 'C44H69NO12')
        self.assertEqual(len(Chem.FindMolChiralCenters(mol, includeUnassigned=True)), 14)
        apply_source_presentation(mol, data)
        original = Chem.Mol(mol)
        xml, _ = build_cdxml(mol, 'source', preserve_wedges=True)
        root = ET.fromstring(xml)
        nodes = root.find('page').findall('n')
        self.assertEqual(len(nodes), 59)
        # Coordinate differences retain a uniform positive scale and y-down
        # orientation; translations are immaterial to visual reproduction.
        p = [tuple(map(float,n.get('p').split())) for n in nodes]
        scale = (p[1][0]-p[0][0])/(data['atoms'][1]['x']-data['atoms'][0]['x'])
        self.assertGreater(scale, 0)
        for i, atom in enumerate(data['atoms']):
            self.assertAlmostEqual(p[i][0]-p[0][0], scale*(atom['x']-data['atoms'][0]['x']), delta=.02)
            self.assertAlmostEqual(p[i][1]-p[0][1], scale*(atom['y']-data['atoms'][0]['y']), delta=.02)
        actual = {(int(b.get('B'))-2,int(b.get('E'))-2):b.get('Display') for b in root.iter('b') if b.get('Display')}
        expected = {(b['begin'],b['end']):'WedgeBegin' if b['stereo']=='up' else 'WedgedHashBegin' for b in data['bonds'] if b.get('stereo')}
        self.assertEqual(actual, expected)
        self.assertIn('CH2', [s.text for s in root.iter('s')])
        groups = json.loads((ROOT / 'tests/complex-source.groups.json').read_text())['display_groups']
        folded = ET.fromstring(collapse_groups(xml, original, groups))
        self.assertEqual(sum(n.get('Element')=='1' for n in folded.iter('n')), 2)
        self.assertTrue(any(n.get('LabelDisplay')=='Left' for n in folded.iter('n')))

    def test_source_presentation_rejects_wrong_graph(self):
        data = json.loads((ROOT / 'tests/complex-source.graph.json').read_text())
        mol = trace(data)
        data['atoms'][0]['element'] = 'N'
        with self.assertRaises(ValueError):
            apply_source_presentation(mol, data)

    def test_auto_layout_cannot_masquerade_as_source_trace(self):
        data = json.loads((ROOT / 'tests/complex-source.graph.json').read_text())
        mol = trace(data)
        from rdkit.Chem import AllChem
        AllChem.Compute2DCoords(mol)
        with self.assertRaises(ValueError):
            apply_source_presentation(mol, data)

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

    def test_explicit_centered_literal_label_preserves_chemistry(self):
        mol=layout(Chem.MolFromSmiles('CC'),False)
        xml,_=build_cdxml(mol,'centered')
        group={'anchor':0,'atoms':[0],'label':'CH3','display_text':'CH3','justification':'Center'}
        root=ET.fromstring(collapse_groups(xml,mol,[group]))
        node=next(n for n in root.iter('n') if n.get('NodeType')=='Fragment')
        self.assertEqual(node.get('LabelDisplay'),'Center')
        self.assertEqual(node.find('t').get('LabelAlignment'),'Center')
        self.assertEqual(''.join(s.text for s in node.find('t').findall('s')),'CH3')
        self.assertEqual(len(node.findall('./fragment/n')),2)
        self.assertEqual(len(root.find('page').findall('b')),1)
        group['justification']='invalid'
        with self.assertRaises(ValueError):
            collapse_groups(xml,mol,[group])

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
