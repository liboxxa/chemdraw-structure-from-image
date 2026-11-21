"""Build an Agensi edition: readable, independent temporary execution stages.

Original computational functions are copied with AST-preserving composition;
there is no encrypted payload, network code loader or persistent skill install.
Generated Python stages cannot import any other file in the skill package.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = {p.stem for p in (ROOT/'scripts').glob('*.py')}


class InlineImports(ast.NodeTransformer):
    def visit_ImportFrom(self, node):
        return None if node.module in MODULES else node

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
            node.body = node.body[1:] or [ast.Pass()]
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='Chem' and node.args:
            # Windows RDKit C++ filename APIs can reject non-ASCII paths.
            # Python handles the path; RDKit receives the unchanged data.
            value=ast.unparse(node.args[0])
            if node.func.attr=='MolFromMolFile':
                node.func.attr='MolFromMolBlock'
                node.args[0]=ast.parse(f'Path({value}).read_text(encoding="utf-8-sig")',mode='eval').body
            elif node.func.attr=='SDMolSupplier':
                node.func.attr='ForwardSDMolSupplier'
                node.args[0]=ast.parse(f'io.BytesIO(Path({value}).read_bytes())',mode='eval').body
        return node


def functions(filename, names=None, renamed=None):
    tree = ast.parse((ROOT/'scripts'/filename).read_text(encoding='utf-8-sig'))
    result = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            result.append(node)
        elif isinstance(node, ast.FunctionDef):
            if names is not None and node.name not in names:
                continue
            if names is None and node.name in ('main', 'skill_fingerprint'):
                continue
            if renamed and node.name in renamed:
                node.name = renamed[node.name]
            result.append(node)
        elif names is None and isinstance(node, (ast.Assign, ast.AnnAssign)):
            result.append(node)
    return ast.unparse(InlineImports().visit(ast.Module(body=result, type_ignores=[])))+'\n'


def build(outdir, revision):
    out = Path(outdir)
    if out.exists() and any(out.iterdir()):
        raise ValueError('Choose an empty build directory; existing packages are preserved')
    out.mkdir(parents=True, exist_ok=True)
    sources = sorted({
        'chemdraw_cdxml.py', 'trace_graph.py', 'source_presentation.py',
        'display_groups.py', 'source_style.py', 'source_job.py',
        'register_labels.py', 'review_source.py', 'verify.py',
        'run-chemdraw.ps1', 'setup.ps1', 'recognize.py'})
    hashes = {name:hashlib.sha256((ROOT/'scripts'/name).read_bytes()).hexdigest() for name in sources}
    adapter_files=[Path(__file__)]+sorted((ROOT/'distribution').glob('*'))
    adapter_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in adapter_files if p.is_file()}
    metadata = {'source_revision':revision, 'core_source_sha256':hashes,
                'adapter_fingerprint':hashlib.sha256(json.dumps(adapter_hashes,sort_keys=True).encode()).hexdigest(),
                'delivery_mode':'agensi_independent_temporary_stages'}
    metadata['bundle_fingerprint'] = hashlib.sha256(json.dumps(metadata,sort_keys=True).encode()).hexdigest()
    template = ROOT/'distribution'
    common = (template/'agensi-common.py.txt').read_text(encoding='utf-8')
    preamble = '"""Agensi standalone execution stage. Generated from reviewed core functions."""\nBUILD = '+repr(metadata)+'\n'+common+'\n'
    jobs = {
        'input.py': [functions('source_job.py', ['sha256','validate_source','main'], {'main':'source_job_main'}), functions('trace_graph.py',['trace']), (template/'agensi-input.py.txt').read_text()],
        'generate.py': [functions('chemdraw_cdxml.py'), functions('trace_graph.py',['trace']), functions('source_presentation.py'), (template/'agensi-generate.py.txt').read_text()],
        'present.py': [functions('display_groups.py'), functions('source_style.py'), (template/'agensi-present.py.txt').read_text()],
        'register.py': [functions('register_labels.py', renamed=None), (template/'agensi-register.py.txt').read_text()],
        'finalize.py': [functions('source_job.py',['sha256','validate_source']), functions('register_labels.py',['point','raster_frame','actual_ink_box']), functions('review_source.py'), functions('verify.py',['canon','mol_symbols','main'],{'main':'verify_main'}), (template/'agensi-finalize.py.txt').read_text()],
        'ocr.py': [functions('recognize.py', renamed=None), functions('recognize.py',['main'],{'main':'ocr_main'}), 'def main():\n    return ocr_main()\n']}
    tail = '\nif __name__ == "__main__":\n    import sys\n    try:\n        code = main()\n    except Exception as exc:\n        print(json.dumps({"ok": False, "error": str(exc)}))\n        code = 1\n    raise SystemExit(code or 0)\n'
    sizes = {}
    for name, parts in jobs.items():
        code = preamble+'\n'.join(parts)+tail
        ast.parse(code)
        illegal = [n.module for n in ast.walk(ast.parse(code)) if isinstance(n,ast.ImportFrom) and n.module in MODULES]
        if illegal:
            raise ValueError('Cross-package import in '+name+': '+repr(illegal))
        size = len(code.encode('utf-8'))
        if size > 20000:
            raise ValueError(f'{name} exceeds 20 KB guideline: {size}')
        (out/name).write_text(code,encoding='utf-8',newline='\n')
        sizes[name] = size
    setup = (ROOT/'scripts/setup.ps1').read_text(encoding='utf-8-sig').replace('pip install rdkit --quiet','pip install rdkit pillow --quiet')
    utf8 = "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)\n$OutputEncoding = [Console]::OutputEncoding\n"
    setup = setup.replace("$ErrorActionPreference = 'Stop'",utf8+"$ErrorActionPreference = 'Stop'",1)
    (out/'setup.ps1').write_text(setup,encoding='utf-8',newline='\n')
    render = (ROOT/'scripts/run-chemdraw.ps1').read_text(encoding='utf-8-sig')
    render = render.replace("$ErrorActionPreference = 'Stop'",utf8+"$ErrorActionPreference = 'Stop'",1)
    render = render.replace('[switch]$KeepOpen\n)', '[switch]$KeepOpen,\n    [string]$PresentationReport\n)')
    render = render.replace("$Close = -not $KeepOpen", "$Close = -not $KeepOpen\nif ($PresentationReport) {\n    $styleReport = Get-Content -LiteralPath $PresentationReport -Raw -Encoding UTF8 | ConvertFrom-Json\n    if ($styleReport.source_style) { $NoAcs = $true }\n}")
    guard = '''foreach ($suffix in @('.cdx','.png','_roundtrip.mol','_audit.cdxml')) {
    if (Test-Path -LiteralPath (Join-Path $OutDir ($base + $suffix))) { throw 'Output exists; choose a fresh name or directory.' }
}
'''
    staging_start=(template/'agensi-render-staging-start.ps1.txt').read_text(encoding='utf-8')
    staging_finish=(template/'agensi-render-staging-finish.ps1.txt').read_text(encoding='utf-8')
    render = render.replace('$app = New-Object -ComObject ChemDraw.Application',guard+staging_start+'\ntry {\n$app = New-Object -ComObject ChemDraw.Application')
    render = render.replace('$result.document_closed = $documentClosed',"} catch { $result = [ordered]@{ ok = $false; error = $_.Exception.Message } }\n"+staging_finish+'\n$result.document_closed = $documentClosed')
    render = render.replace('$result.document_closed = $documentClosed',"$result.input_cdxml = $src\n$inputHasher = [Security.Cryptography.SHA256]::Create()\ntry { $result.input_cdxml_sha256 = [BitConverter]::ToString($inputHasher.ComputeHash([IO.File]::ReadAllBytes($src))).Replace('-','').ToLowerInvariant() } finally { $inputHasher.Dispose() }\n$result.document_closed = $documentClosed")
    if '[string]$PresentationReport' not in render:
        raise ValueError('Render template did not match current core')
    (out/'render.ps1').write_text(render,encoding='utf-8',newline='\n')
    (out/'SKILL.md').write_text((template/'agensi-skill.md').read_text(encoding='utf-8'),encoding='utf-8')
    refs = out/'references'
    refs.mkdir()
    for source in (ROOT/'references').glob('*.md'):
        text = source.read_text(encoding='utf-8')
        # Local CLI examples cannot be used in temporary-file delivery.
        import re
        text = re.sub(r'```(?:powershell|bash|shell)\n.*?```',
                      '> Execute the independent stages listed in the root SKILL.md; installed-folder commands do not apply to Agensi.',text,flags=re.S)
        (refs/source.name).write_text(text,encoding='utf-8')
    manifest = dict(metadata, python_stage_sizes=sizes, adapter_source_sha256=adapter_hashes)
    manifest['package_files_sha256'] = {p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file()}
    (out/'build-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    package = out.parent/(out.name+'.zip')
    if package.exists():
        raise ValueError('ZIP already exists')
    with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(out.rglob('*')):
            if path.is_file():archive.write(path,path.relative_to(out).as_posix())
    return {'ok':True,'directory':str(out.resolve()),'zip':str(package.resolve()),'python_stage_sizes':sizes,'manifest':manifest}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--outdir',required=True)
    parser.add_argument('--revision',required=True)
    args=parser.parse_args()
    print(json.dumps(build(args.outdir,args.revision)))


if __name__=='__main__':main()
