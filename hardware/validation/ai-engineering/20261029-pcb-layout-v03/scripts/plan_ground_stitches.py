"""Propose GND stitches joining separate saved copper islands, never write CAD.

Only sites with complete 0.6 mm lands on both existing copper regions are used.
The separate native rebuild and full geometry audit remain mandatory.
"""
import argparse,json,sys,math
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Point,Polygon
from shapely.ops import unary_union
from audit_copper_connectivity import build_nodes

P=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--snapshot',required=True);ap.add_argument('--connectivity',required=True);ap.add_argument('--out',required=True)
args=ap.parse_args()
data=json.loads((P/args.snapshot).read_text())['result'];report=json.loads((P/args.connectivity).read_text())
assert report['snapshot_sha256']==__import__('hashlib').sha256((P/args.snapshot).read_bytes()).hexdigest()
plan=dict(source_snapshot=Path(args.snapshot).name,lines=[],vias=[],scope='OFFLINE GND stitch proposal; native rebuild and full validation required')
out=P/args.out;assert not out.exists();out.write_text(json.dumps(plan,indent=2))
argv=sys.argv;sys.argv=['geom','--snapshot',args.snapshot,'--plan',str(out)]
ctx={'__name__':'stitch_geom','__file__':str(P/'scripts/audit_u8_power_plan.py')}
exec(compile((P/'scripts/audit_u8_power_plan.py').read_text().split('proposed=[',1)[0],ctx['__file__'],'exec'),ctx);sys.argv=argv
nodes,_=build_nodes(data);byname={n[0]:n for n in nodes['GND']};groups=[]
for names in report['nets']['GND']['all_copper_groups']:
 groups.append(dict(names=names,shapes={l:unary_union([byname[n][2]for n in names if l in byname[n][1]])for l in (1,2)}))
obs=ctx['obstacles'];rules=ctx['rules'];regions=ctx['regions']
for r in ctx['fresh_skqg_keepouts'](data):regions.append({'shape':Polygon(r['polygon_mm']),'prohibit':['TRACK','VIA']})
bad=[o[3].buffer(rules.get('via',o[4])+.303) for o in obs if o[1]!='GND']
bad += [o[3].buffer(.303)for o in obs if o[4]in('pad','th_pad','via')]
bad += [r['shape'].buffer(.303)for r in regions if any(k in r['prohibit']for k in('TRACK','VIA'))]
# Mounting holes and physical slots are already included by the shared parser.
bad=unary_union(bad);legal=ctx['g'].OUTLINE.buffer(-rules.get('via','edge')-.303).difference(bad)
events=[]
while len(groups)>1:
 candidates=[]
 for i,a in enumerate(groups):
  for j,b in enumerate(groups[:i]):
   for la,lb in ((1,2),(2,1)):
    area=a['shapes'][la].buffer(-.31).intersection(b['shapes'][lb].buffer(-.31)).intersection(legal)
    if area.is_empty:continue
    # Prefer the pole of a broad region, with small islands processed first.
    for part in area.geoms if hasattr(area,'geoms')else[area]:
     if part.area<.0001:continue
     try:
      from shapely.ops import polylabel
      pt=polylabel(part,tolerance=.05)
     except (ValueError,AttributeError):pt=part.representative_point()
     candidates.append((min(len(a['names']),len(b['names'])),-part.area,i,j,pt))
 if not candidates:break
 _,_,i,j,pt=min(candidates,key=lambda x:x[:4]);xy=[round(pt.x,5),round(pt.y,5)]
 if not legal.covers(Point(*xy)):break
 plan['vias'].append(dict(net='GND',xy=xy,diameter=.6,drill=.3))
 events.append(dict(xy=xy,joined=[groups[i]['names'],groups[j]['names']]))
 groups[j]={'names':groups[j]['names']+groups[i]['names'],'shapes':{l:groups[j]['shapes'][l].union(groups[i]['shapes'][l])for l in (1,2)}};groups.pop(i)
 legal=legal.difference(Point(*xy).buffer(.605))
plan['events']=events;plan['remaining_groups']=[g['names']for g in groups]
out.write_text(json.dumps(plan,indent=2));print('Stitches',len(plan['vias']),'remaining groups',len(groups))
