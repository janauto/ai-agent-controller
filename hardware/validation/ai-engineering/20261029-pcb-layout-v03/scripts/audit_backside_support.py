"""Nominal B-face component/wire-pad projection versus existing R2 supports.

Dimensions come from mechanical-r2/build_assembly.py; this does not prove
three-dimensional fit, solder-joint height, wire bend radius or tolerance closure.
"""
import argparse
import hashlib
import json
import pathlib

from shapely.geometry import box
from shapely.ops import unary_union
import check_geometry as g
from audit_copper_connectivity import pad_shape
from pcb_validation_rules import apply_planned_moves

def inspect(data):
    # Local PCB coordinates: global_x+12, global_y-2.5.
    supports = [('band_'+str(y), box(0,y-1.2,24,y+1.2)) for y in [14.5,44.5,72.5]]
    supports += [('left_rail',box(0,11.5,1.3,75.5).difference(box(-1,64.5,3,72.5))),
                 ('right_rail',box(22.7,11.5,24,75.5))]
    results=[]
    for d in data['devices']:
        c=d['component']
        if c['layer']!=2:continue
        bodies=[];pads=[]
        for h,p in g.load_footprint(c)['records']:
            if h['type']=='POLY' and p.get('layerId')==48:
                bodies.append(g.transform(g.pathshape(p['path']),c))
            if h['type']=='PAD':pads.append(g.transform(pad_shape(p),c))
        wire=c['designator'] in ['J5','J6','J7','J8']
        shape=unary_union(pads if wire else bodies)
        if shape.is_empty:raise ValueError('Missing body '+c['designator'])
        for name,support in supports:
            gap=shape.distance(support)
            if gap<1:
                results.append(dict(ref=c['designator'],support=name,gap_mm=round(gap,6),
                    overlap_mm2=round(shape.intersection(support).area,6),
                    evaluated_shape='wire solder-pad projection' if wire else 'native body outline'))
    return dict(scope=__doc__,screen_target_mm=.5,
        target_note='Project nominal-clearance screen, not a published standard or tolerance proof',
        below_target=[r for r in results if r['gap_mm']<.5-1e-5],nearby=results,
        physical_acceptance=False,wire_joint_height_and_bend_radius_verified=False)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('snapshot',type=pathlib.Path)
    ap.add_argument('report',type=pathlib.Path);ap.add_argument('--plan',type=pathlib.Path)
    args=ap.parse_args();raw=args.snapshot.read_bytes();data=json.loads(raw)['result']
    if args.plan:apply_planned_moves(data,json.loads(args.plan.read_text()).get('component_moves',[]))
    result=inspect(data);result['snapshot_sha256']=hashlib.sha256(raw).hexdigest()
    args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False))
