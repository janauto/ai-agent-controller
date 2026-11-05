import native_route_model as m,json,copy
C=m.C;r=json.loads((C/'E23-H21-readback.json').read_text());rr=r['result'];comp=next(c for c in rr['components']if c['designator']=='R5');dx=11.5/.0254-comp['x'];dy=61.5/.0254-comp['y'];comp['x']+=dx;comp['y']+=dy
for p in rr['pins']['R5']:p['x']+=dx;p['y']+=dy
r['offline_layout_simulation']=True;(C/'E23-H22-R5-offline.json').write_text(json.dumps(r))
m.load('E23-H22-R5-offline');rm={h['id']:{'type':h['type'],'net':b['netName'],'reason':'R5 1.4mm right shift for direct USB sense stitch'}for h,b in m.rows if h['type']in('LINE','VIA')and(b['netName']=='PA_GAIN'or(h['id'].startswith('37558462')and 0x7ba<=int(h['id'][-8:],16)<=0x7d2))}
m.load('E23-H22-R5-offline',rm);a=m.a
conflicts=[]
for n,ll,g,id in m.pads:
 if not id.startswith('R5.'):continue
 for nn,ls,gg,jd in m.obs:
  if id!=jd and n!=nn and ll&ls and g.distance(gg)<.152:conflicts.append((id,jd,nn,g.distance(gg)))
print('pad conflicts',conflicts,flush=True);assert not conflicts
found=False
for x in [9.9+i*.025 for i in range(81)]:
 try:
  m.validate({'type':'via','net':'USB_VBUS_SENSE','layers':[1,2],'points':[(x,69.2)],'diameter':.5})
  m.validate({'type':'line','net':'USB_VBUS_SENSE','layers':[2],'points':[(9.9,69.2),(x,69.2)],'width':.16});print('USB via PASS',x,flush=True);found=True;break
 except RuntimeError:a.new=[]
assert found,'no via'
a.route('PA_GAIN',a.pad('R5',2),a.pad('U4',2),2,2)
a.width=.25;a.route('VSYS',a.pad('R5',1),a.pad('C14',1),2,2)
m.write_plan('E23-H22-R5-USB','E23-H22-R5-offline',rm)
