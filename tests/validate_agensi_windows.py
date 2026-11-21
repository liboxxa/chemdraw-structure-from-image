"""Real local COM check using one unchanged temporary stage at a time.

This simulates Agensi's documented delivery contract. It is not an Agensi
marketplace/MCP round-trip and must never be reported as one.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

from test_agensi_distribution import execute_isolated


def validate(package,outdir,image=None,graph=None,groups=None,smiles=None):
    package,out=Path(package),Path(outdir)
    if out.exists() and any(out.iterdir()):raise ValueError('Use a fresh output directory')
    out.mkdir(parents=True,exist_ok=True)
    stages=[]
    def run(name,args):
        proc,data=execute_isolated(package,name,args)
        number=len(stages)+1
        (out/f'{number:02d}-{name}.log').write_text(proc.stdout+'\n'+proc.stderr,encoding='utf-8')
        if proc.returncode or not data or not data.get('ok'):
            raise RuntimeError(name+' failed: '+proc.stdout+proc.stderr)
        stages.append({'script':name,'script_sha256':hashlib.sha256((package/name).read_bytes()).hexdigest(),
                       'isolated_temporary_execution':True,'temporary_copy_removed':True})
        return data
    env=run('setup.ps1',['-Check'])
    if Path(env['python']).resolve()!=Path(sys.executable).resolve():
        raise ValueError('Run validation using setup-reported venv Python: '+env['python'])
    source_mode=bool(image)
    graph_path=groups_path=None
    if source_mode:
        prepared=run('input.py',['prepare',image,'--outdir',out/'job'])
        graph_path=Path(prepared['graph'])
        graph_path.write_bytes(Path(graph).read_bytes())
        image=prepared['image']
        groups_path=out/'groups.json'
        groups_path.write_bytes(Path(groups or graph).read_bytes())
        run('input.py',['trace','--image',image,'--graph',graph_path,'--out',out/'source.mol','--report',out/'trace.json'])
        generate_args=['--mol',out/'source.mol','--image',image,'--graph',graph_path]
    else:generate_args=['--smiles',smiles]
    run('generate.py',generate_args+['--out',out/'raw.cdxml','--layout-mol',out/'layout.mol','--report',out/'generation.json'])
    present_args=['--generation',out/'generation.json','--out',out/'candidate.cdxml','--report',out/'presentation.json']
    if source_mode:present_args+=['--graph',graph_path,'--groups',groups_path]
    present=run('present.py',present_args)
    rendered=run('render.ps1',['-Cdxml',out/'candidate.cdxml','-OutDir',out/'export','-PresentationReport',out/'presentation.json'])
    (out/'initial-render.json').write_text(json.dumps(rendered,indent=2),encoding='utf-8')
    final_xml=out/'candidate.cdxml'
    registration=None
    if present['has_label_boxes']:
        run('register.py',['--graph',graph_path,'--groups',groups_path,'--cdxml',final_xml,
            '--audit',rendered['audit_cdxml'],'--png',rendered['png'],'--out',out/'registered.cdxml','--report',out/'registration.json'])
        registration=out/'registration.json'
        registered=json.loads(registration.read_text())
        if registered['changed']:
            final_xml=Path(registered['out'])
            rendered=run('render.ps1',['-Cdxml',final_xml,'-OutDir',out/'export','-PresentationReport',out/'presentation.json'])
    (out/'final-render.json').write_text(json.dumps(rendered,indent=2),encoding='utf-8')
    args=['--generation',out/'generation.json','--presentation',out/'presentation.json','--render',out/'final-render.json',
          '--cdxml',final_xml,'--outdir',out/'final-review']
    if source_mode:args+=['--image',image,'--graph',graph_path,'--groups',groups_path]
    if registration:args+=['--registration',registration]
    result=run('finalize.py',args)
    code_leaks=[str(p) for p in out.rglob('*') if p.suffix.lower() in ('.py','.ps1','.pyc')]
    report={'ok':result['ok'],'verification_scope':'local simulation of Agensi temporary-file contract, not marketplace delivery',
            'stages':stages,'package_code_in_job':code_leaks,'result':result}
    if code_leaks:raise ValueError('Package code persisted in job output')
    (out/'delivery-validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package',required=True)
    parser.add_argument('--outdir',required=True)
    parser.add_argument('--image')
    parser.add_argument('--graph')
    parser.add_argument('--groups')
    parser.add_argument('--smiles')
    args=parser.parse_args()
    if bool(args.image)==bool(args.smiles):parser.error('Choose image+graph or SMILES')
    if args.image and not args.graph:parser.error('Image requires graph')
    result=validate(args.package,args.outdir,args.image,args.graph,args.groups,args.smiles)
    print(json.dumps({'ok':result['ok'],'stages':len(result['stages']),'package_code_in_job':result['package_code_in_job'],
                      'cdx':result['result']['cdx'],'png':result['result']['png']}))


if __name__=='__main__':main()
