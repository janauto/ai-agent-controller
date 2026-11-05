import route_audio as a,json,collections,sys
from shapely.strtree import STRtree
from shapely.ops import nearest_points
C=a.C; source=json.loads((C/'E22-completion-progress1.json').read_text())['result']['source'];rows=[[json.loads(l)for l in row.split('||',1)]for row in source.split('|\n')if row.strip()];nets=json.loads((C/'E22-stage-plan.json').read_text())['nets'];rs={h.get('id'):(h,b)for h,b in rows};removed=set()
pads=[o for o in a.obs if '.'in o[3]];allobs=[]
for h,b in rows:
 if h['type']=='LINE':allobs.append((b['netName'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
 if h['type']=='VIA':allobs.append((b['netName'],{1,2},a.Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),h['id']))
# Unchanged rules + margin; all pads block via placement including own-net solder pads.
original_masks=a.masks
def solder_masks(net):
 block,vm=original_masks(net);g=a.unary_union([g.buffer(.35)for n,ls,g,i in pads]);a.prepare(g);vm|=a.contains_xy(g,a.X,a.Y);return block,vm
a.masks=solder_masks
# Remove an adjacent segment too to expose a usable landing away from collision.
for iteration in range(int(sys.argv[1])if len(sys.argv)>1 else 1):
 remobs=[x for x in allobs if x[3]in removed];tree=STRtree([x[2]for x in remobs]);extra=set()
 for n,ls,g,i in allobs:
  if n not in nets or i in removed:continue
  if any(n==remobs[j][0]and ls&remobs[j][1]and g.distance(remobs[j][2])<.005 for j in tree.query(g.buffer(.005))):extra.add(i)
 removed|=extra
print('remove',len(removed),flush=True)
removed|=a.POWER_REMOVE
a.obs=pads+[o for o in allobs if o[3]not in removed]
a.new=[]
end1=next(b for h,b in rows if h.get('id')=='2a940ea8905e2c25');end2=next(b for h,b in rows if h.get('id')=='d24b29a0e2c947a8');start=(end1['startX']*.0254,end1['startY']*.0254);end=(end2['endX']*.0254,end2['endY']*.0254)
for pts in [[start,(.65,start[1]+start[0]-.65),(.65,end[1]),end],[(.65,84.3),(1.6,84.3)]]:
 g=a.LineString(pts).buffer(.3)
 bad=[(i,n)for n,ls,gg,i in a.obs if n!='3V3'and 2 in ls and g.distance(gg)<.152]
 assert not bad,bad
 a.new.append({'type':'line','net':'3V3','layers':[2],'points':pts,'width':.6})

for net,pin in [('I2S_BCLK',4),('MIC_DOUT',6),('SPK_DIN',7),('AMP_EN',9),('I2C_SDA',12)]:
 x,y=a.pad('U1',pin);p=(1.95,y if pin!=12 else y-.55);pts=[(x,y),p]if pin!=12 else[(x,y),(x-.55,y-.55),p]
 linegeom=a.LineString(pts).buffer(.08);viageom=a.Point(*p).buffer(.25)
 bad=[(i,n)for n,ls,g,i in a.obs if n!=net and((1 in ls and linegeom.distance(g)<.152)or viageom.distance(g)<.152)]
 assert not bad,(net,bad)
 a.new.extend([{'type':'line','net':net,'layers':[1],'points':pts,'width':.16},{'type':'via','net':net,'layers':[1,2],'points':[p],'diameter':.5}])
for net,ref,pin,p in [('SPK_DIN','U4',1,(9.6,44.25)),('I2S_BCLK','U3',4,(3.4,70.6)),('MIC_DOUT','U3',6,(3.35,68.5)),('I2S_WS','U3',1,(2.65,66.75))]:
 start=a.pad(ref,pin);lg=a.LineString([start,p]).buffer(.08);vg=a.Point(*p).buffer(.25)
 bad=[(i,n)for n,ls,g,i in a.obs if n!=net and((1 in ls and lg.distance(g)<.152)or vg.distance(g)<.152)]
 for q in a.new:
  if q['net']==net:continue
  g=a.LineString(q['points']).buffer(q.get('width',.16)/2)if q['type']=='line'else a.Point(q['points'][0]).buffer(.25)
  if (1 in q['layers']and lg.distance(g)<.152)or vg.distance(g)<.152:bad.append(('new',q['net']))
 assert not bad,(net,ref,pin,bad)
 a.new.extend([{'type':'line','net':net,'layers':[1],'points':[start,p],'width':.16},{'type':'via','net':net,'layers':[1,2],'points':[p],'diameter':.5}])
def groups(net):
 nodes=[x for x in a.obs if x[0]==net]+[(q['net'],set(q['layers']),a.LineString(q['points']).buffer(q.get('width',.16)/2)if q['type']=='line'else a.Point(q['points'][0]).buffer(q.get('diameter',.5)/2),'NEW'+str(i))for i,q in enumerate(a.new)if q['net']==net]
 parent=list(range(len(nodes)))
 def root(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 tree=STRtree([x[2]for x in nodes])
 for i,(n,ls,g,id)in enumerate(nodes):
  for j in tree.query(g.buffer(.005)):
   if ls&nodes[j][1]and g.distance(nodes[j][2])<.005:parent[root(i)]=root(j)
 grouped=collections.defaultdict(list)
 for i,n in enumerate(nodes):grouped[root(i)].append(n)
 return [v for v in grouped.values()if any('.'in x[3]for x in v)]
order=sys.argv[2].split(',')if len(sys.argv)>2 else ['MIC_DOUT','I2S_WS','SPK_DIN','I2S_BCLK','AMP_EN','CHG_INT','USB_VBUS_PRESENT','I2C_SDA']
failed=[]
for net in order:
 while True:
  gs=groups(net)
  if len(gs)==1:break
  choices=[]
  for i,g1 in enumerate(gs):
   for j,g2 in enumerate(gs[:i]):
    for _,l1,p1,id1 in g1:
     for _,l2,p2,id2 in g2:
      choices.append((p1.distance(p2),i,j,l1,l2,p1,p2))
  choices.sort(key=lambda x:x[0]);done=False;tried=set()
  for _,i,j,l1,l2,g1,g2 in choices:
   if(i,j)in tried:continue
   tried.add((i,j));p1,p2=nearest_points(g1.buffer(-.015),g2.buffer(-.015))
   try:a.route(net,(p1.x,p1.y),(p2.x,p2.y),min(l1),min(l2));done=True;break
   except RuntimeError as e:print('FAIL',e,flush=True)
  if not done:failed.append(net);break
 print('net',net,'groups',len(groups(net)),flush=True)
 (C/'E22-terminal-escapes-plan.json').write_text(json.dumps({'remove':sorted(removed),'add':a.new,'failed':failed,'remaining':{n:len(groups(n))for n in nets}},indent=2,default=int))
print('RESULT',failed,flush=True)
