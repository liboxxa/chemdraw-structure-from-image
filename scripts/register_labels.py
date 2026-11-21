"""Register condensed labels to measured source ink boxes after first export.

Only outer Fragment label positions change; backbone and nested chemical
graphs are retained. This is source measurement, not collision-driven relayout.
"""
import argparse
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET


def point(node):
    return tuple(map(float, node.get('p').split()))


def raster_frame(audit, path):
    from PIL import Image
    im=Image.open(path).convert('RGBA')
    im=Image.alpha_composite(Image.new('RGBA',im.size,'white'),im).convert('L')
    outer=audit.find('./page/fragment')
    if outer is None or not outer.get('BoundingBox'):
        raise ValueError('ChemDraw audit has no drawing bounds for PNG registration')
    x0,y0,x1,y1=map(float,outer.get('BoundingBox').split())
    # ChemDraw crops its PNG to drawing bounds plus an approximately 2 pt
    # border. Do not trust PNG DPI metadata (often 96 despite 600-DPI pixels).
    scale=None
    for candidate in (600/72,300/72,150/72,96/72,1200/72):
        px=(im.width/candidate-(x1-x0))/2
        py=(im.height/candidate-(y1-y0))/2
        if abs(px-2)<.15 and abs(py-2)<.15:
            scale=candidate;break
    if scale is None:
        if abs((x1-x0)-(y1-y0))<1:
            raise ValueError('Cannot establish PNG coordinate scale')
        scale=(im.width-im.height)/((x1-x0)-(y1-y0))
        if scale<=0:raise ValueError('Invalid PNG scale')
        px=(im.width/scale-(x1-x0))/2;py=(im.height/scale-(y1-y0))/2
        if not (0<=px<=10 and 0<=py<=10):raise ValueError('Unrecognized PNG crop')
    return im,scale,x0-px,y0-py


def actual_ink_box(frame, box):
    im,s,ox,oy=frame
    region=(max(0,math.floor((box[0]-ox)*s)),max(0,math.floor((box[1]-oy)*s)),
            min(im.width,math.ceil((box[2]-ox)*s)),min(im.height,math.ceil((box[3]-oy)*s)))
    crop=im.crop(region)
    ink=crop.point(lambda v:255 if v<220 else 0).getbbox()
    if ink is None:raise ValueError('Rendered label contains no visible ink')
    return [(region[0]+ink[0])/s+ox,(region[1]+ink[1])/s+oy,
            (region[0]+ink[2])/s+ox,(region[1]+ink[3])/s+oy]


def register_labels(xml, audit_xml, graph, presentation, png=None):
    tolerance = graph.get('source', {}).get('acceptance', {}).get('position_tolerance_px', 1)
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('source.acceptance.position_tolerance_px must be a finite nonnegative number')
    groups = [g for g in presentation.get('display_groups', []) if 'label_box' in g]
    if not groups:
        return xml, {'ok': True, 'changed': False, 'adjustments': []}
    root, audit = ET.fromstring(xml), ET.fromstring(audit_xml)
    frame=raster_frame(audit,png) if png else None
    nodes = {n.get('id'):n for n in root.iter('n')}
    source, rendered = [], []
    for i, atom in enumerate(graph['atoms']):
        n = nodes.get(str(i+2))
        if n is None:
            raise ValueError('Source atom node missing from initial CDXML')
        source.append((float(atom['x']),float(atom['y'])))
        rendered.append(point(n))
    mx, my = (sum(p[k] for p in source)/len(source) for k in (0,1))
    qx, qy = (sum(p[k] for p in rendered)/len(rendered) for k in (0,1))
    denom = sum((x-mx)**2+(y-my)**2 for x,y in source)
    scale = sum((p[0]-mx)*(q[0]-qx)+(p[1]-my)*(q[1]-qy) for p,q in zip(source,rendered))/denom
    if scale <= 0 or not math.isfinite(scale):
        raise ValueError('Invalid source coordinate transform')
    tx, ty = qx-scale*mx, qy-scale*my
    adjustments = []
    for group in groups:
        box = list(map(float,group['label_box']))
        if len(box)!=4 or not all(math.isfinite(v) for v in box) or box[2]<=box[0] or box[3]<=box[1]:
            raise ValueError('label_box must be [left,top,right,bottom] in ORIGINAL pixels')
        inner_id = str(group['anchor']+2)
        candidates = [n for n in root.iter('n') if n.get('NodeType')=='Fragment' and n.find('./fragment/n[@id="'+inner_id+'"]') is not None]
        if len(candidates)!=1:
            raise ValueError('Cannot identify a unique condensed source label')
        node = candidates[0]
        p = point(node)
        observed = [n for n in audit.iter('n') if n.get('NodeType')=='Fragment' and math.dist(point(n),p)<.06]
        if len(observed)!=1 or observed[0].find('t') is None:
            raise ValueError('Cannot match label to actual ChemDraw audit')
        actual = list(map(float,observed[0].find('t').get('BoundingBox').split()))
        if frame:actual=actual_ink_box(frame,actual)
        target = [box[0]*scale+tx,box[1]*scale+ty,box[2]*scale+tx,box[3]*scale+ty]
        dx = (target[0]+target[2]-actual[0]-actual[2])/2
        dy = (target[1]+target[3]-actual[1]-actual[3])/2
        proposed = [dx,dy]
        selected=set(group['atoms'])
        boundary=[b for b in graph['bonds'] if (b['begin'] in selected)!=(b['end'] in selected)]
        if len(boundary)!=1:raise ValueError('Label registration requires one source connection')
        other=next(i for i in (boundary[0]['begin'],boundary[0]['end']) if i not in selected)
        parent=point(nodes[str(other+2)])
        vx,vy=p[0]-parent[0],p[1]-parent[1]
        length2=vx*vx+vy*vy
        if length2<1e-8:raise ValueError('Zero-length source label connection')
        amount=(dx*vx+dy*vy)/length2
        dx,dy=amount*vx,amount*vy
        if amount<=-1:raise ValueError('Registration would reverse the source connection')
        node.set('p',f'{p[0]+dx:.4f} {p[1]+dy:.4f}')
        text = node.find('t')
        if text is not None:
            old = point(text)
            text.set('p',f'{old[0]+dx:.4f} {old[1]+dy:.4f}')
            text.attrib.pop('BoundingBox',None)
        ratios = [(actual[2]-actual[0])/(target[2]-target[0]),(actual[3]-actual[1])/(target[3]-target[1])]
        adjustments.append({'anchor':group['anchor'],'source_box':box,'delta_pt':[dx,dy],
                            'proposed_delta_pt':proposed,'perpendicular_residual_pt':[proposed[0]-dx,proposed[1]-dy],
                            'predicted_center_error_source_px':math.hypot(proposed[0]-dx,proposed[1]-dy)/scale,
                            'target_box_pt':target,'width_ratio':ratios[0],'height_ratio':ratios[1]})
    return '<?xml version="1.0" encoding="UTF-8"?>\n'+ET.tostring(root,encoding='unicode'), {
        'ok':True,'changed':True,'structural_nodes_moved':0,'adjustments':adjustments,
        'measurement':'rendered_png_ink' if frame else 'audit_text_bounds',
        'connection_directions_preserved':True,
        'position_tolerance_source_px':tolerance,
        'max_predicted_center_error_source_px':max(a['predicted_center_error_source_px'] for a in adjustments),
        'position_metrics_match':all(a['predicted_center_error_source_px']<=tolerance for a in adjustments),
        'font_metrics_match':all(abs(v-1)<=.15 for a in adjustments for v in (a['width_ratio'],a['height_ratio']))}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for arg in ('graph','groups','cdxml','audit','out','report'):
        ap.add_argument('--'+arg,required=True)
    ap.add_argument('--png')
    args=ap.parse_args()
    try:
        graph=json.loads(Path(args.graph).read_text(encoding='utf-8-sig'))
        presentation=json.loads(Path(args.groups).read_text(encoding='utf-8-sig'))
        xml,report=register_labels(Path(args.cdxml).read_text(encoding='utf-8-sig'),Path(args.audit).read_text(encoding='utf-8-sig'),graph,presentation,args.png)
        if report['changed']:
            out=Path(args.out)
            if out.exists(): raise ValueError('Registered output already exists')
            out.write_text(xml,encoding='utf-8')
        report['out']=args.out if report['changed'] else args.cdxml
        Path(args.report).write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report))
    except Exception as exc:
        print(json.dumps({'ok':False,'error':str(exc)}))
        raise SystemExit(1)


if __name__=='__main__':
    main()
