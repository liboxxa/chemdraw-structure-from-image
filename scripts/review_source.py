"""Compare an actual ChemDraw export in ORIGINAL source-image coordinates.

Reports observed whole-word ink boxes and saves an aligned comparison. This
checks presentation against supplied measurements, not chemical correctness or
whether the trace/measurements themselves correctly describe the source.
"""
import argparse
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

from register_labels import actual_ink_box, point, raster_frame
from source_job import validate_source


def source_transform(graph, root):
    nodes = {n.get('id'): n for n in root.iter('n')}
    src = [(float(a['x']), float(a['y'])) for a in graph['atoms']]
    dst = [point(nodes[str(i + 2)]) for i in range(len(src))]
    mx, my = (sum(p[k] for p in src) / len(src) for k in (0, 1))
    qx, qy = (sum(p[k] for p in dst) / len(dst) for k in (0, 1))
    denom = sum((x-mx)**2 + (y-my)**2 for x, y in src)
    if denom <= 0:
        raise ValueError('Source coordinates have no extent')
    scale = sum((p[0]-mx)*(q[0]-qx) + (p[1]-my)*(q[1]-qy) for p, q in zip(src, dst)) / denom
    tx, ty = qx-scale*mx, qy-scale*my
    if scale <= 0 or not math.isfinite(scale) or max(math.dist((scale*x+tx, scale*y+ty), q) for (x, y), q in zip(src, dst)) > .02:
        raise ValueError('Export does not retain a uniform source coordinate transform')
    return scale, tx, ty


def measure_labels(graph, presentation, root, audit, frame):
    scale, tx, ty = source_transform(graph, root)
    rows = []
    for group in presentation.get('display_groups', []):
        if 'label_box' not in group:
            continue
        target = list(map(float, group['label_box']))
        if len(target) != 4 or not all(math.isfinite(v) for v in target) or target[2] <= target[0] or target[3] <= target[1]:
            raise ValueError('Invalid source label_box')
        inner_id = str(group['anchor'] + 2)
        nodes = [n for n in root.iter('n') if n.get('NodeType') == 'Fragment' and n.find('./fragment/n[@id="'+inner_id+'"]') is not None]
        if len(nodes) != 1:
            raise ValueError('Cannot identify source condensed label')
        observed = [n for n in audit.iter('n') if n.get('NodeType') == 'Fragment' and math.dist(point(n), point(nodes[0])) < .06]
        if len(observed) != 1 or observed[0].find('t') is None:
            raise ValueError('Cannot match final label to actual audit')
        box = actual_ink_box(frame, list(map(float, observed[0].find('t').get('BoundingBox').split())))
        actual = [(v-(tx if i % 2 == 0 else ty))/scale for i, v in enumerate(box)]
        errors = [v-t for v, t in zip(actual, target)]
        rows.append({'anchor': group['anchor'], 'display_text': group.get('display_text', group['label']),
                     'source_box': target, 'actual_source_box': actual, 'edge_errors_source_px': errors,
                     'max_edge_error_source_px': max(map(abs, errors)),
                     'center_error_source_px': math.hypot((errors[0]+errors[2])/2, (errors[1]+errors[3])/2)})
    return rows, (scale, tx, ty)


def review_export(source, graph_path, groups_path, cdxml, audit_path, png, outdir):
    from PIL import Image
    validate_source(source, graph_path)
    graph = json.loads(Path(graph_path).read_text(encoding='utf-8-sig'))
    groups = json.loads(Path(groups_path or graph_path).read_text(encoding='utf-8-sig'))
    root = ET.parse(cdxml).getroot()
    audit = ET.parse(audit_path).getroot()
    frame = raster_frame(audit, png)
    rows, (scale, tx, ty) = measure_labels(graph, groups, root, audit, frame)
    tolerance = graph.get('source', {}).get('acceptance', {}).get('position_tolerance_px', 1)
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('Invalid source position tolerance')
    out = Path(outdir)
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use a fresh review directory; existing evidence is retained')
    out.mkdir(parents=True, exist_ok=True)
    original = Image.open(source).convert('RGBA')
    original = Image.alpha_composite(Image.new('RGBA', original.size, 'white'), original).convert('RGB')
    im, pixels_per_pt, ox, oy = frame
    aligned = im.convert('RGB').transform(original.size, Image.Transform.AFFINE,
        (pixels_per_pt*scale, 0, pixels_per_pt*(tx-ox), 0, pixels_per_pt*scale, pixels_per_pt*(ty-oy)),
        Image.Resampling.BICUBIC, fillcolor='white')
    aligned_path = out/'aligned-result.png'
    aligned.save(aligned_path)
    panel = Image.new('RGB', (original.width*2, original.height), 'white')
    panel.paste(original, (0, 0))
    panel.paste(aligned, (original.width, 0))
    comparison = out/'source-left-result-right.png'
    panel.resize((panel.width*2, panel.height*2)).save(comparison)
    report = {'ok': True, 'measurement': 'actual_final_png_ink_in_original_source_pixels',
              'position_tolerance_source_px': tolerance, 'labels': rows,
              'max_label_edge_error_source_px': max((r['max_edge_error_source_px'] for r in rows), default=None),
              'measured_labels_within_tolerance': all(r['max_edge_error_source_px'] <= tolerance for r in rows) if rows else None,
              'source_verified': None, 'full_source_review_required': True,
              'scope': 'Measured supplied condensed-label boxes only; recheck source boxes, all backbone vertices, carbonyl directions, visible line ends and other labels in aligned comparison.',
              'aligned_png': str(aligned_path.resolve()), 'comparison_png': str(comparison.resolve())}
    (out/'review.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'graph', 'cdxml', 'audit', 'png', 'outdir'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--groups')
    args = parser.parse_args()
    try:
        print(json.dumps(review_export(args.source, args.graph, args.groups, args.cdxml, args.audit, args.png, args.outdir)))
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
