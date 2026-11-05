import sys,json,collections
import route_audio as a
from shapely.strtree import STRtree
C=a.C;name=sys.argv[1];r=json.loads((C/(name+'.json')).read_text())['result'];rows=[list(map(json.loads,l.split('||',1)))for l in r['source'].split('|\n')if l.strip()]
nets=json.loads((C/'E22-stage-plan.json').read_text())['nets'];result={}
for net in nets:
 nodes=[]
 for h,b in rows:
  if b.get('netName')!=net:continue
  if h['type']=='LINE':nodes.append((h['id'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),False))
  if h['type']=='VIA':nodes.append((h['id'],{1,2},a.Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),False))
 for n,ls,g,i in a.obs:
  if n==net and '.'in i:nodes.append((i,ls,g,True))
 parent=list(range(len(nodes)))
 def root(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 tree=STRtree([n[2]for n in nodes])
 for i,(_,ls,g,_)in enumerate(nodes):
  for j in tree.query(g.buffer(.005)):
   if i!=j and ls&nodes[j][1] and g.distance(nodes[j][2])<.005:parent[root(i)]=root(j)
 groups=collections.defaultdict(list);floats=0
 for i,(id,ls,g,pad)in enumerate(nodes):groups[root(i)].append((id,pad))
 pads=[]
 for vs in groups.values():
  ps=[id for id,p in vs if p]
  if ps:pads.append(ps)
  else:floats+=1
 result[net]={'pad_groups':pads,'floating_copper_groups':floats,'connected':len(pads)==1 and floats==0}
(C/(name+'-connectivity.json')).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
