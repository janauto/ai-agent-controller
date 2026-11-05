"""Shorten grid proposals using exact obstacle checks; no native writes.
Retains via positions and net/layer/width. Trims collinear overlap with native lines
so EasyEDA cannot shorten a retained line while merging a new partial segment.
"""
import argparse,json,sys,math
from pathlib import Path
import shapely
from shapely.geometry import LineString,Polygon
from shapely.ops import unary_union
P=Path(__file__).resolve().parents[1];ap=argparse.ArgumentParser();ap.add_argument('--snapshot',required=True);ap.add_argument('--plan',required=True);ap.add_argument('--out',required=True);args=ap.parse_args();plan=json.loads((P/args.plan).read_text())
oldargv=sys.argv;sys.argv=['geometry','--snapshot',args.snapshot,'--plan',args.plan];ctx={'__name__':'geometry','__file__':str(P/'scripts/audit_u8_power_plan.py')};src=(P/'scripts/audit_u8_power_plan.py').read_text();exec(compile(src.split('def conflicts',1)[0],ctx['__file__'],'exec'),ctx);sys.argv=oldargv
obstacles=ctx['obstacles']+ctx['proposed'];regions=ctx['regions'];rules=ctx['rules'];cache={}
for r in ctx['fresh_skqg_keepouts'](ctx['D']):regions.append({'id':r['ref'],'shape':Polygon(r['polygon_mm']),'layers':{r['layer']},'prohibit':['TRACK']})
def blocked(net,layer,width):
 key=(net,layer,width)
 if key not in cache:
  shapes=[o[3].buffer(rules.get('line',o[4])+width/2+.002)for o in obstacles if o[1]!=net and layer in o[2]]
  shapes += [r['shape'].buffer(width/2+.002)for r in regions if layer in r['layers'] and 'TRACK'in r['prohibit']]
  q=unary_union(shapes);shapely.prepare(q);cache[key]=q
 return cache[key]
def shortcut(a,b,obs):
 dx,dy=b[0]-a[0],b[1]-a[1];m=min(abs(dx),abs(dy));sx=1 if dx>=0 else -1;sy=1 if dy>=0 else -1
 choices=[[a,[a[0]+sx*m,a[1]+sy*m],b],[a,[b[0]-sx*m,b[1]-sy*m],b]]
 for points in choices:
  points=[p for i,p in enumerate(points)if not i or math.dist(p,points[i-1])>1e-7]
  if len(points)>1 and not obs.intersects(LineString(points)):return points
 return None
runs=[]
for line in plan['lines']:
 if not runs or any(line[k]!=runs[-1][-1][k]for k in ('net','layer','width')) or math.dist(line['a'],runs[-1][-1]['b'])>1e-6:runs.append([])
 runs[-1].append(line)
new=[]
for run in runs:
 proto=run[0];points=[proto['a']]+[x['b']for x in run];base=blocked(proto['net'],proto['layer'],proto['width'])
 prior=[LineString([q['a'],q['b']]).buffer(q['width']/2+rules.get('line','line')+proto['width']/2+.002)for q in new if q['net']!=proto['net']and q['layer']==proto['layer']]
 obs=unary_union([base]+prior);shapely.prepare(obs);i=0
 while i<len(points)-1:
  for j in range(len(points)-1,i,-1):
   q=shortcut(points[i],points[j],obs)
   if q:break
  else:raise ValueError('Original route segment failed exact simplification check')
  new.extend(dict(proto,a=[round(x,6)for x in a],b=[round(x,6)for x in b])for a,b in zip(q,q[1:])if math.dist(a,b)>1e-6);i=j
# Native collinear overlaps must be removed from the addition, not from native copper.
for h,b in ctx['native_records'](ctx['D']):
 if h['type']!='LINE' or h['id']in plan.get('remove_primitive_ids',[]):continue
 a=[b['startX']*.0254,b['startY']*.0254];z=[b['endX']*.0254,b['endY']*.0254];length=math.dist(a,z)
 if length<1e-7:continue
 u=[(z[k]-a[k])/length for k in (0,1)];out=[]
 for line in new:
  if line['net']!=b['netName']or line['layer']!=b['layerId']:out.append(line);continue
  v=[[p[k]-a[k]for k in(0,1)]for p in (line['a'],line['b'])]
  if any(abs(q[0]*u[1]-q[1]*u[0])>1e-4 for q in v):out.append(line);continue
  lo,hi=sorted(sum(q[k]*u[k]for k in(0,1))for q in v)
  if min(hi,length)-max(lo,0)<=.001:out.append(line);continue
  for begin,end in [(lo,min(hi,0)),(max(lo,length),hi)]:
   if end-begin>.001:out.append(dict(line,a=[a[k]+u[k]*begin for k in(0,1)],b=[a[k]+u[k]*end for k in(0,1)]))
 new=out
result=dict(plan,lines=new,simplification={'before_lines':len(plan['lines']),'after_lines':len(new),'runs':len(runs),'retained_native_collinear_intervals_trimmed':True,'parent_plan':args.plan});(P/args.out).write_text(json.dumps(result,indent=2));print(result['simplification'])
