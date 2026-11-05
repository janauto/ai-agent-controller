#!/usr/bin/env python3
"""Same-side body and solder-envelope spacing; a manual-assembly screen, not IPC certification."""
import argparse, hashlib, itertools, json, pathlib
from concurrent.futures import ThreadPoolExecutor
from shapely.ops import unary_union
import check_geometry as g
from audit_copper_connectivity import pad_shape

def inspect(snapshot):
    devs=snapshot['result']['devices']
    unique={d['component']['footprint']['uuid']:d['component'] for d in devs}
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(g.load_footprint, unique.values()))
    items=[]; missing=[]
    for d in devs:
        c=d['component']; bodies=[];pads=[]
        for h,p in g.load_footprint(c)['records']:
            if h['type']=='POLY' and p.get('layerId')==48:
                bodies.append(g.transform(g.pathshape(p['path']),c))
            if h['type']=='PAD':
                pads.append(g.transform(pad_shape(p),c))
        if not bodies: missing.append(c['designator'])
        body=unary_union(bodies); envelope=unary_union(bodies+pads)
        items.append((c,body,envelope))
    pairs=[]
    for (a,ba,ea),(b,bb,eb) in itertools.combinations(items,2):
        if a['layer']!=b['layer']:continue
        dist=ea.distance(eb)
        if dist<2:
            pairs.append({'a':a['designator'],'b':b['designator'],'side':'A' if a['layer']==1 else 'B',
                          'body_gap_mm':None if ba.is_empty or bb.is_empty else round(ba.distance(bb),4),
                          'body_and_pad_envelope_gap_mm':round(dist,4)})
    pairs.sort(key=lambda p:p['body_and_pad_envelope_gap_mm'])
    return {'scope':__doc__,'threshold_note':'1 mm is a project screening target, not a universal standard; decoupling and other justified exceptions require individual review.',
            'component_count':len(items),'missing_native_body_outline':missing,
            'pairs_below_1mm':sum(p['body_and_pad_envelope_gap_mm']<1 for p in pairs),
            'pairs_below_2mm':pairs}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('snapshot',type=pathlib.Path);ap.add_argument('report',type=pathlib.Path);a=ap.parse_args()
    raw=a.snapshot.read_bytes();r=inspect(json.loads(raw));r['snapshot_sha256']=hashlib.sha256(raw).hexdigest()
    a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in r.items() if k!='pairs_below_2mm'},ensure_ascii=False));print(json.dumps(r['pairs_below_2mm'][:12],ensure_ascii=False))
if __name__=='__main__':main()
