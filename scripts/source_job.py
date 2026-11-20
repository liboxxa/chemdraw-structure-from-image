"""Bind a reproduction job to an exact source image, not a named molecule."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def skill_fingerprint():
    root = Path(__file__).resolve().parents[1]
    files = [root/'SKILL.md'] + sorted((root/'scripts').glob('*.py')) + sorted((root/'scripts').glob('*.ps1'))
    hashes = {p.relative_to(root).as_posix():sha256(p) for p in files}
    digest = hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    return {'skill_fingerprint':digest, 'skill_files':hashes}


def validate_source(image, graph):
    data = json.loads(Path(graph).read_text(encoding='utf-8-sig'))
    if data.get('source', {}).get('sha256') != sha256(image):
        raise ValueError('Graph is not bound to this source image. Use source_job.py prepare, then trace THIS image; do not reuse another image fixture.')
    if not data.get('atoms') or not data.get('bonds') or data.get('uncertainties'):
        raise ValueError('Source trace is empty or has unresolved features')
    return {'ok': True, 'image_sha256': sha256(image), 'graph_sha256': sha256(graph),
            'source_image': str(Path(image).resolve()), 'source_graph': str(Path(graph).resolve()),
            **skill_fingerprint()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='command', required=True)
    prepare = sub.add_parser('prepare')
    prepare.add_argument('image')
    prepare.add_argument('--outdir', required=True)
    check = sub.add_parser('check')
    check.add_argument('image')
    check.add_argument('graph')
    args = ap.parse_args()
    if args.command == 'check':
        print(json.dumps(validate_source(args.image, args.graph)))
        return
    from PIL import Image
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    source = out / ('source' + Path(args.image).suffix.lower())
    graph = out / 'source.graph.json'
    if graph.exists() or source.exists():
        raise ValueError('Use a fresh output directory; existing evidence is never overwritten')
    shutil.copy2(args.image, source)
    im = Image.open(source)
    if 'A' in im.getbands() or 'transparency' in im.info:
        rgba = im.convert('RGBA')
        bg = Image.new('RGBA', rgba.size, 'white')
        im = Image.alpha_composite(bg, rgba).convert('RGB')
    im.resize((im.width * 3, im.height * 3)).save(out / 'source-3x.png')
    data = {'source': {'sha256': sha256(source), 'width': im.width, 'height': im.height,
                       'coordinate_frame': 'original pixels, x right/y down',
                       'style': {'label_font_size_px': None}},
            'atoms': [], 'bonds': [], 'display_groups': [],
            'uncertainties': ['Trace every source atom and bond before export']}
    graph.write_text(json.dumps(data, indent=2), encoding='utf-8')
    print(json.dumps({'ok': True, 'image': str(source.resolve()), 'graph': str(graph.resolve()),
                      'enlarged_preview': str((out / 'source-3x.png').resolve())}))


if __name__ == '__main__':
    main()
