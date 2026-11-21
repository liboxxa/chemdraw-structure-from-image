"""Independent temporary-file contract tests; no ChemDraw UI is opened."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_agensi import build, MODULES


def execute_isolated(package,name,args,cwd=None):
    with tempfile.TemporaryDirectory(prefix='agensi-isolated-') as temporary:
        stage=Path(temporary)/name
        stage.write_bytes((package/name).read_bytes())
        assert len(list(Path(temporary).iterdir()))==1
        if name.endswith('.py'):
            command=[sys.executable,'-I','-B',str(stage),*map(str,args)]
        else:
            command=['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(stage),*map(str,args)]
        result=subprocess.run(command,cwd=cwd or temporary,capture_output=True,text=True,encoding='utf-8',errors='replace')
        lines=[line for line in result.stdout.splitlines() if line.strip().startswith('{')]
        data=json.loads(lines[-1]) if lines else None
        return result,data


class AgensiDistribution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory(prefix='agensi-contract-')
        cls.base=Path(cls.temporary.name)
        cls.package=cls.base/'package'
        cls.built=build(cls.package,'contract-test')

    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()

    def run_ok(self,name,args):
        proc,data=execute_isolated(self.package,name,args)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        self.assertTrue(data and data['ok'])
        return data

    def make_source(self,fixture='complex-source.graph.json',groups='complex-source.groups.json'):
        from PIL import Image
        job=self.base/('job-'+str(len(list(self.base.iterdir())))+"-结构'")
        src=self.base/('image-'+job.name+'.png')
        Image.new('RGB',(900,700),'white').save(src)
        prepared=self.run_ok('input.py',['prepare',src,'--outdir',job])
        graph=json.loads((ROOT/'tests'/fixture).read_text())
        scaffold=json.loads(Path(prepared['graph']).read_text())
        graph['source']=scaffold['source']
        Path(prepared['graph']).write_text(json.dumps(graph),encoding='utf-8')
        sidecar=job/'groups.json'
        sidecar.write_bytes((ROOT/'tests'/groups).read_bytes())
        traced=self.run_ok('input.py',['trace','--image',prepared['image'],'--graph',prepared['graph'],
            '--out',job/'source.mol','--report',job/'trace.json'])
        return job,prepared,sidecar,traced

    def test_single_skill_and_independent_reviewable_stages(self):
        with zipfile.ZipFile(self.built['zip']) as archive:
            self.assertEqual([p for p in archive.namelist() if p.endswith('SKILL.md')],['SKILL.md'])
            self.assertIsNone(archive.testzip())
            self.assertFalse(any(p.startswith(('scripts/','tests/')) or p.endswith(('.exe','.dll')) for p in archive.namelist()))
        for stage in self.package.glob('*.py'):
            self.assertLessEqual(stage.stat().st_size,20000)
            tree=ast.parse(stage.read_text())
            self.assertFalse(any(isinstance(n,ast.ImportFrom) and n.module in MODULES for n in ast.walk(tree)))

    def test_source_h_wedges_and_condensed_labels_equal_installed_core(self):
        job,prepared,sidecar,_=self.make_source()
        self.run_ok('generate.py',['--mol',job/'source.mol','--image',prepared['image'],'--graph',prepared['graph'],
            '--out',job/'raw.cdxml','--layout-mol',job/'layout.mol','--report',job/'generation.json'])
        self.run_ok('present.py',['--generation',job/'generation.json','--graph',prepared['graph'],'--groups',sidecar,
            '--out',job/'candidate.cdxml','--report',job/'presentation.json'])
        baseline=job/'baseline'
        baseline.mkdir()
        ascii_mol=self.base/'core-baseline.mol'
        ascii_mol.write_bytes((job/'source.mol').read_bytes())
        proc=subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts/chemdraw_cdxml.py'),'--mol',str(ascii_mol),
            '--preserve-coordinates','--source-graph',prepared['graph'],'--display-groups',str(sidecar),
            '--out',str(baseline/'raw.cdxml')],capture_output=True,text=True)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual((job/'candidate.cdxml').read_bytes(),(baseline/'raw.cdxml').read_bytes())
        self.assertFalse(list(job.rglob('*.py'))+list(job.rglob('*.ps1')))

    def test_smiles_condensed_acs_equals_installed_core(self):
        job=self.base/'smiles'
        job.mkdir()
        self.run_ok('generate.py',['--smiles','COCC(=O)O','--out',job/'raw.cdxml',
            '--layout-mol',job/'layout.mol','--report',job/'generation.json'])
        self.run_ok('present.py',['--generation',job/'generation.json','--groups',ROOT/'tests/condensed.groups.json',
            '--out',job/'candidate.cdxml','--report',job/'presentation.json'])
        baseline=job/'baseline'
        baseline.mkdir()
        proc=subprocess.run([sys.executable,str(ROOT/'scripts/chemdraw_cdxml.py'),'--smiles','COCC(=O)O',
            '--display-groups',str(ROOT/'tests/condensed.groups.json'),'--out',str(baseline/'raw.cdxml')],capture_output=True,text=True)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual((job/'candidate.cdxml').read_bytes(),(baseline/'raw.cdxml').read_bytes())

    def test_wrong_image_and_source_relayout_fail_before_generation(self):
        job,prepared,_,_=self.make_source()
        Path(prepared['image']).write_bytes(b'wrong source')
        proc,data=execute_isolated(self.package,'generate.py',['--mol',job/'source.mol','--image',prepared['image'],
            '--graph',prepared['graph'],'--out',job/'raw.cdxml','--layout-mol',job/'layout.mol','--report',job/'generation.json'])
        self.assertNotEqual(proc.returncode,0)
        self.assertIn('unbound',data['error'])
        self.assertFalse((job/'raw.cdxml').exists())
        proc,data=execute_isolated(self.package,'generate.py',['--mol',job/'source.mol','--image',prepared['image'],
            '--graph',prepared['graph'],'--coordgen','--out',job/'raw.cdxml','--layout-mol',job/'layout.mol','--report',job/'generation.json'])
        self.assertIn('preserved coordinates',data['error'])

    def test_changed_generation_data_is_rejected(self):
        job,prepared,sidecar,_=self.make_source()
        self.run_ok('generate.py',['--mol',job/'source.mol','--image',prepared['image'],'--graph',prepared['graph'],
            '--out',job/'raw.cdxml','--layout-mol',job/'layout.mol','--report',job/'generation.json'])
        with (job/'raw.cdxml').open('a') as stream:stream.write('modified')
        proc,data=execute_isolated(self.package,'present.py',['--generation',job/'generation.json','--graph',prepared['graph'],
            '--groups',sidecar,'--out',job/'candidate.cdxml','--report',job/'presentation.json'])
        self.assertNotEqual(proc.returncode,0)
        self.assertIn('changed',data['error'])
        self.assertFalse((job/'candidate.cdxml').exists())


if __name__=='__main__':unittest.main()
