"""Compare additive plan copper with saved geometry, allowing native splits."""
import argparse,collections,json,pathlib
from shapely.geometry import LineString
from shapely.ops import unary_union
from audit_copper_connectivity import native_records
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--plan',required=True);ap.add_argument('--after',required=True);ap.add_argument('--report',required=True);a=ap.parse_args()
plan=json.loads((P/a.plan).read_text());before=json.loads((P/'snapshots'/plan['source_snapshot']).read_text())['result'];after=json.loads((P/a.after).read_text())['result']
old={h['id']for h,v in native_records(before)if h['type']in ['LINE','VIA']}
actual=collections.defaultdict(list);expected=collections.defaultdict(list)
for h,v in native_records(after):
    if h['type']=='LINE'and h['id']not in old:actual[v['netName'],v['layerId']].append(LineString([(v['startX']*.0254,v['startY']*.0254),(v['endX']*.0254,v['endY']*.0254)]).buffer(v['width']*.0254/2,32))
for v in plan['lines']:expected[v['net'],v['layer']].append(LineString([v['a'],v['b']]).buffer(v['width']/2,32))
r={'plan':a.plan,'after':a.after,'planned_segments':len(plan['lines']),'actual_added_segments':sum(map(len,actual.values())),'groups':[]}
for k in expected:
    aa=unary_union(actual[k]);ee=unary_union(expected[k]);r['groups'].append({'net':k[0],'layer':k[1],'hausdorff_mm':aa.hausdorff_distance(ee),'symmetric_difference_mm2':aa.symmetric_difference(ee).area})
r['pass']=set(actual)==set(expected)and all(x['hausdorff_mm']<.001 for x in r['groups'])
(P/a.report).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if not r['pass']:raise SystemExit(1)
