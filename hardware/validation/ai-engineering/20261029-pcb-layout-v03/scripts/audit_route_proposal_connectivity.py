"""Independent robust-contact check of an offline route transaction, without pours.

This creates an in-memory synthetic source, not an EDA document or native DRC.
"""
import argparse,json,hashlib
from pathlib import Path
from audit_copper_connectivity import build_nodes,native_records,robust_contact
P=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--snapshot',required=True);ap.add_argument('--plan',required=True);ap.add_argument('--output',required=True);args=ap.parse_args()
d=json.loads((P/args.snapshot).read_text())['result'];plan=json.loads((P/args.plan).read_text());removed=set(plan.get('remove_primitive_ids',[]));records=[(h,b)for h,b in native_records(d)if h.get('id')not in removed and h['type']!='POURED']
for i,v in enumerate(plan['lines']):records.append(({'id':'proposed.line.'+str(i),'type':'LINE'},dict(netName=v['net'],layerId=v['layer'],startX=v['a'][0]/.0254,startY=v['a'][1]/.0254,endX=v['b'][0]/.0254,endY=v['b'][1]/.0254,width=v['width']/.0254)))
for i,v in enumerate(plan['vias']):records.append(({'id':'proposed.via.'+str(i),'type':'VIA'},dict(netName=v['net'],centerX=v['xy'][0]/.0254,centerY=v['xy'][1]/.0254,viaDiameter=v['diameter']/.0254,holeDiameter=v['drill']/.0254)))
d['source']='\n'.join(json.dumps(h)+'||'+json.dumps(b)+'|'for h,b in records)
nodes,_=build_nodes(d);result={}
for net,ns in nodes.items():
 if net=='GND':continue
 parent=list(range(len(ns)))
 def root(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 for i,(_,ls,s,_)in enumerate(ns):
  for j,(_,ls2,s2,_)in enumerate(ns[:i]):
   if ls&ls2 and s.distance(s2)<=.0001 and robust_contact(s,s2):parent[root(i)]=root(j)
 groups={}
 for i,n in enumerate(ns):groups.setdefault(root(i),[]).append(n[0])
 result[net]=list(groups.values())
r=dict(scope=__doc__,snapshot=args.snapshot,plan=args.plan,plan_sha256=hashlib.sha256((P/args.plan).read_bytes()).hexdigest(),groups=result,open_nets={n:g for n,g in result.items()if len(g)!=1},ground_excluded_because_pours_must_be_rebuilt=True)
r['all_non_ground_copper_connected']=not r['open_nets'];(P/args.output).write_text(json.dumps(r,indent=2));print({n:len(g)for n,g in r['open_nets'].items()});print('Non-ground connectivity',r['all_non_ground_copper_connected'])
if not r['all_non_ground_copper_connected']:raise SystemExit(1)
