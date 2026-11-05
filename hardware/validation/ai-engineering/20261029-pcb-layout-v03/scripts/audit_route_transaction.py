"""Validate total copper geometry after native same-net splitting/merging.

The expected geometry is the saved baseline minus explicit removals plus the plan.
Native IDs may change at T junctions. Component poses/nets and via drill/mask
properties are checked separately; continuity and DRC are separate reports.
"""
import argparse,collections,json,math,pathlib,copy
from shapely.geometry import LineString,Point
from shapely.ops import unary_union
from audit_copper_connectivity import native_records
from pcb_validation_rules import apply_planned_moves
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--plan',required=True);ap.add_argument('--after',required=True);ap.add_argument('--report',required=True);args=ap.parse_args()
plan=json.loads((P/args.plan).read_text());removals=set(plan.get('remove_primitive_ids',[]))
before=json.loads((P/'snapshots'/plan['source_snapshot']).read_text())['result'];after=json.loads((P/args.after).read_text())['result']
def geometries(data,skip=()):
    shapes=collections.defaultdict(list);vias=[];records={}
    for h,b in native_records(data):
        if h.get('id') in skip:continue
        if h['type']=='LINE':
            shapes[b['netName'],b['layerId']].append(LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2,32));records[h['id']]=b
        elif h['type']=='VIA':
            v={'net':b['netName'],'xy':[b['centerX']*.0254,b['centerY']*.0254],'drill':b['holeDiameter']*.0254,'diameter':b['viaDiameter']*.0254,'top':b.get('topSolderExpansion'),'bottom':b.get('bottomSolderExpansion')};vias.append(v);records[h['id']]=b
            for layer in [1,2]:shapes[v['net'],layer].append(Point(*v['xy']).buffer(v['diameter']/2,32))
    return shapes,vias,records
assert removals.issubset({h['id'] for h,b in native_records(before) if h['type'] in ['LINE','VIA']}), 'Invalid removal ID'
expected,oldvias,oldrecords=geometries(before,removals);actual,actualvias,actualrecords=geometries(after)
for v in plan['lines']:expected[v['net'],v['layer']].append(LineString([v['a'],v['b']]).buffer(v['width']/2,32))
for v in plan['vias']:
    for layer in [1,2]:expected[v['net'],layer].append(Point(*v['xy']).buffer(v['diameter']/2,32))
expectedvias=oldvias+[{**v,'top':-1000,'bottom':-1000}for v in plan['vias']]
unmatched=list(actualvias)
for v in expectedvias:
    match=next((w for w in unmatched if w['net']==v['net']and math.dist(w['xy'],v['xy'])<.001 and abs(w['drill']-v['drill'])<.001 and abs(w['diameter']-v['diameter'])<.001 and w['top']==v['top']and w['bottom']==v['bottom']),None)
    if match is None:break
    unmatched.remove(match)
viaspass=len(actualvias)==len(expectedvias)and not unmatched
def poses(data):return{v['component']['designator']:{k:v['component'].get(k)for k in ['primitiveId','x','y','rotation','layer','footprint','pads']}for v in data['devices']}
groups=[]
for k in set(expected)|set(actual):
    e=unary_union(expected[k]);a=unary_union(actual[k]);groups.append({'net':k[0],'layer':k[1],'hausdorff_mm':a.hausdorff_distance(e),'symmetric_difference_mm2':a.symmetric_difference(e).area,'nonempty':not a.is_empty and not e.is_empty})
expected_components=copy.deepcopy(before);apply_planned_moves(expected_components,plan.get('component_moves',[]))
ep=poses(expected_components);actualp=poses(after)
component_differences=[]
for ref in set(ep)|set(actualp):
 a=actualp.get(ref,{});e=ep.get(ref,{})
 for key in set(a)|set(e):
  equal=abs(a[key]-e[key])*.0254<1e-5 if key in ['x','y']and key in a and key in e else (a.get(key,0)%360==e.get(key,0)%360 if key=='rotation'else a.get(key)==e.get(key))
  if not equal:component_differences.append([ref,key])
r={'plan':args.plan,'after':args.after,'scope':__doc__,'groups':groups,'components_identical':poses(before)==poses(after),'components_match_explicit_plan':not component_differences,'component_differences':component_differences,'planned_component_moves':plan.get('component_moves',[]),'via_drill_and_mask_parity':viaspass,'changed_or_split_old_record_ids':[i for i in oldrecords if actualrecords.get(i)!=oldrecords[i]],'native_drc':{x['name']:x['count']for x in after['drc']}}
r['planned_removed_ids']=sorted(removals);r['removed_ids_absent']=not removals.intersection(actualrecords)
r['pass']=r['components_match_explicit_plan']and viaspass and r['removed_ids_absent']and all(x['nonempty']and x['hausdorff_mm']<.001 and x['symmetric_difference_mm2']<.01 for x in groups)
(P/args.report).write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in r.items()if k not in ['groups','scope']},ensure_ascii=False))
if not r['pass']:raise SystemExit(1)
