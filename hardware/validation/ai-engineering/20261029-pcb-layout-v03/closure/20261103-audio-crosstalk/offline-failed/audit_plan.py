import route_audio as a,json,collections
q=json.loads((a.C/'audio-plan.json').read_text());viol=[]
def geo(q):return a.LineString(q['points']).buffer(.08)if q['type']=='line'else a.Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
# Existing source tracks are audited independently, including deliberately freed control candidates.
for h,b in a.rows:
 if h['type']not in ['LINE','VIA']or b.get('netName')in a.NETS:continue
 if h['type']=='LINE':g=a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2);ls={b['layerId']}
 else:g=a.Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2);ls={1,2}
 for i,x in enumerate(q):
  if x['net']==b.get('netName')or not ls.intersection(x['layers']):continue
  d=geo(x).distance(g)
  if d<.152-1e-5:viol.append({'id':h['id'],'net':b['netName'],'kind':h['type'],'plan_index':i,'distance':d})
pair=[]
for i,x in enumerate(q):
 for j,y in enumerate(q[:i]):
  if x['net']!=y['net']and set(x['layers']).intersection(y['layers']):
   d=geo(x).distance(geo(y))
   if d<.152-1e-5:pair.append((i,j,d,x['net'],y['net']))
(a.C/'audio-collision.json').write_text(json.dumps({'existing':viol,'pair':pair},indent=2))
print('existing',collections.Counter((v['net'],v['kind'])for v in viol));print('unique existing',len({v['id']for v in viol}));print('pair',pair)
