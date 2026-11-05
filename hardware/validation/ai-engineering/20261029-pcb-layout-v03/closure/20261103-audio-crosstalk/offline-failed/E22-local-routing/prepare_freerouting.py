import json,re,math,hashlib
from pathlib import Path
from shapely.geometry import Point,Polygon,LineString
from shapely.ops import unary_union
C=Path('/tmp/pack-v03-e21-cache');s=(C/'E22-exported.dsn').read_text();tokens=re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|\x27[^\x27]*\x27|[^\s()]+',s);stack=[];root=None
for t in tokens:
 if t=='(':
  x=[]
  if stack:stack[-1].append(x)
  else:root=x
  stack.append(x)
 elif t==')':stack.pop()
 else:
  if t.startswith('"'):t=json.loads(t)
  elif t.startswith("'"):t=t[1:-1]
  stack[-1].append(t)
assert not stack
root[1]='E22-ISOLATED-NOT-FAB'
nets=set(json.loads((C/'E22-stage-plan.json').read_text())['nets']);geo=json.loads((C/'geometry.json').read_text())['result'];physical={n:[]for n in nets}
for ps in geo['pins'].values():
 for p in ps:
  if p['net']in nets:physical[p['net']].append((p['x'],p['y']))
structure=next(x for x in root if isinstance(x,list)and x[0]=='structure');lib=next(x for x in root if isinstance(x,list)and x[0]=='library');networks=next(x for x in root if isinstance(x,list)and x[0]=='network');wiring=next(x for x in root if isinstance(x,list)and x[0]=='wiring');image=next(x for x in lib if isinstance(x,list)and x[0]=='image');pins={x[2]:x for x in image if isinstance(x,list)and x[0]=='pin'};removedpins=set();keptcounts={}
for node in networks:
 if not isinstance(node,list)or node[0]!='net'or node[1]not in nets:continue
 n=node[1];pi=next(x for x in node if isinstance(x,list)and x[0]=='pins');good=[]
 for ref in pi[1:]:
  p=pins[ref.removeprefix('u1-')];xy=tuple(map(float,p[3:5]))
  if min(math.dist(xy,pt)for pt in physical[n])<.08:good.append(ref)
  else:removedpins.add(ref.removeprefix('u1-'))
 assert len(good)==len(physical[n]),(n,len(good),len(physical[n]))
 pi[:]=['pins']+good;keptcounts[n]=len(good)
allcoords=[(p['x'],p['y'])for ps in geo['pins'].values()for p in ps]
for id,p in pins.items():
 xy=tuple(map(float,p[3:5]))
 if min(math.dist(xy,pt)for pt in allcoords)>=.08:removedpins.add(id)
image[:]=[x for x in image if not(isinstance(x,list)and x[0]=='pin'and x[2]in removedpins)]
for node in networks:
 if isinstance(node,list)and node[0]=='net':
  for q in node:
   if isinstance(q,list)and q[0]=='pins':q[:]=['pins']+[ref for ref in q[1:]if ref.removeprefix('u1-')not in removedpins]
usedstacks={x[1]for x in image if isinstance(x,list)and x[0]=='pin'}|{'via0'}
lib[:]=[x for x in lib if not(isinstance(x,list)and x[0]=='padstack'and x[1]not in usedstacks)]
print('physical retained',sum(isinstance(x,list)and x[0]=='pin'for x in image),'expected',len(allcoords))

def netof(x):return next((q[1]for q in x if isinstance(q,list)and q[0]=='net'),None)
wiring[:]=[x for x in wiring if not(isinstance(x,list)and netof(x)in nets)]
# Separate small-via definition; never shrink preserved foreign-net via geometry.
via='via_audio_050_030';lib.append(['padstack',via,['shape',['circle','TopLayer',str(.5/.0254)]],['shape',['circle','BottomLayer',str(.5/.0254)]]])
next(x for x in structure if isinstance(x,list)and x[0]=='via')[:]=['via',via]
for node in networks:
 if isinstance(node,list)and node[0]=='class'and node[1]in nets:
  node[:]=['class',node[1],node[1],['circuit',['use_via',via]],['rule',['width',str(.16/.0254)],['clearance',str(.155/.0254)]]]
# DSN export omits original TRACK keepouts; restore them with source geometry, plus USB corridor.
raw=json.loads((C/'E22-open.json').read_text())['result']['source'];rows=[[json.loads(l)for l in row.split('||',1)]for row in raw.split('|\n')if row.strip()];regions=[]
for h,b in rows:
 if h['type']=='REGION'and 'TRACK'in b.get('prohibitType',[]):
  for p in b['path']:
   layers=['TopLayer','BottomLayer']if b['layerId']==12 else['TopLayer'if b['layerId']==1 else'BottomLayer']
   if p[0]=='CIRCLE':g=Point(float(p[1]),float(p[2])).buffer(float(p[3]),resolution=24)
   else:
    vals=[v for v in p if isinstance(v,(int,float))];g=Polygon(list(zip(vals[::2],vals[1::2])))
   regions.append((layers,g))
for x,y in [(12,72.5),(5,14.5),(19,14.5)]:regions.append((['TopLayer','BottomLayer'],Point(x/.0254,y/.0254).buffer(2.5/.0254,resolution=24)))
usb=[]
for h,b in rows:
 if not b.get('netName','').startswith('USB_D'):continue
 if h['type']=='LINE':usb.append(LineString([(b['startX'],b['startY']),(b['endX'],b['endY'])]).buffer(b['width']/2+.508/.0254))
 if h['type']=='VIA':usb.append(Point(b['centerX'],b['centerY']).buffer(b['viaDiameter']/2+.508/.0254))
g=unary_union(usb).simplify(.2);regions += [(['TopLayer','BottomLayer'],p)for p in (list(g.geoms)if hasattr(g,'geoms')else[g])]
for idx,(layers,g)in enumerate(regions):
 for layer in layers:structure.append(['keepout',f'E22_{idx}_{layer}',['polygon',layer,'0']+[str(round(v,5))for xy in list(g.exterior.coords)[:-1]for v in xy]])
for node in structure:
 if isinstance(node,list)and node[0]=='rule':
  for q in node:
   if isinstance(q,list)and q[0]in ['clear','clearance']:q[1]='5.9843'
for node in networks:
 if isinstance(node,list)and node[0]=='class'and node[1]not in nets:
  for q in node:
   if isinstance(q,list)and q[0]=='rule':
    for rule in q:
     if isinstance(rule,list)and rule[0]in ['clear','clearance']:rule[1]='5.9843'
def render(x):
 if isinstance(x,list):return '('+' '.join(render(q)for q in x)+')'
 x=str(x);return json.dumps(x,ensure_ascii=False)if not x or re.search(r'[\s()"\x27]',x)else x
out=render(root);(C/'E22-freerouting-input.dsn').write_text(out);(C/'freerouting-input-audit.json').write_text(json.dumps({'target_pad_counts':keptcounts,'removed_target_via_pins':len(removedpins),'restored_regions':len(regions),'physical_pin_count':sum(isinstance(x,list)and x[0]=='pin'for x in image),'source_sha256':hashlib.sha256(s.encode()).hexdigest(),'dsn_sha256':hashlib.sha256(out.encode()).hexdigest(),'native_rules_modified':False,'not_validated':True},indent=2));print('prepared',len(out),'regions',len(regions),'pads',keptcounts)
