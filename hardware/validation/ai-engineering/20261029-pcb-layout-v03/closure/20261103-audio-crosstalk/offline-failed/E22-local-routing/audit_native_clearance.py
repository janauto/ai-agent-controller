"""Independent copper screening. Does not replace native DRC or manufacturability checks."""
import sys,json,collections
import route_audio as a
from shapely.strtree import STRtree
C=a.C;name=sys.argv[1];r=json.loads((C/(name+'.json')).read_text())['result'];rows=[[json.loads(l)for l in row.split('||',1)]for row in r['source'].split('|\n')if row.strip()];nets=set(json.loads((C/'E22-stage-plan.json').read_text())['nets']);objects=[(i,n,ls,g,'PAD')for n,ls,g,i in a.obs if '.'in i]
for h,b in rows:
 if h['type']=='LINE':objects.append((h['id'],b['netName'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),'LINE'))
 elif h['type']=='VIA':objects.append((h['id'],b['netName'],{1,2},a.Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),'VIA'))
tree=STRtree([x[3]for x in objects]);conflicts=[];via_pads=[]
for i,(id,n,ls,g,t)in enumerate(objects):
 if n not in nets or t=='PAD':continue
 for j in tree.query(g.buffer(.152)):
  id2,n2,ls2,g2,t2=objects[j]
  if n==n2 or not ls&ls2 or(n2 in nets and t2!='PAD'and i>j):continue
  d=g.distance(g2)
  if d<.15199:conflicts.append({'ids':[id,id2],'nets':[n,n2],'types':[t,t2],'clearance_mm':round(d,6)})
 if t=='VIA':
  for j in tree.query(g.buffer(.1)):
   id2,n2,ls2,g2,t2=objects[j]
   if t2=='PAD'and g.distance(g2)<.0999:via_pads.append({'via':id,'net':n,'pad':id2,'copper_gap_mm':round(g.distance(g2),6)})
out={'scope':'selected routes versus all extracted pads and LINE/VIA copper; excludes pour connectivity and NPTH/solder mask checks','native_drc_substitute':False,'clearance_conflicts':conflicts,'via_near_solder_pad':via_pads};(C/(name+'-copper-screen.json')).write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps({'conflicts':len(conflicts),'via_near_pad':len(via_pads),'pair_counts':dict(collections.Counter(' / '.join(sorted(x['nets']))for x in conflicts))},indent=2))
