import native_route_model as m,json,inspect
from shapely.geometry import box
rm={id:{'type':'LINE','net':'I2S_WS','reason':'remove projected USB parallel trunk'} for id in ['27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95']}
rm.update({i:{'type':t,'net':'MIC_DOUT','reason':'shift MIC via upward 1.375 mm to open WS route'} for i,t in [('3111b844000007bb','VIA'),('3111b844000007ba','LINE'),('3111b844000007bc','LINE')]})
rm.update({i:{'type':'LINE','net':'CHG_INT','reason':'reconnect local charge interrupt around WS corridor'} for i in ['b455f6c0382fd7ff','59e7cf048da5416a','2956caa9b19cb0c7']})
m.load('E24-resume-geometry',rm);a=m.a
for q in [dict(type='via',net='MIC_DOUT',layers=[1,2],points=[(2.95,73.8)],diameter=.5),dict(type='line',net='MIC_DOUT',layers=[2],points=[(2.85,70.35),(2.85,73.7),(2.95,73.8)],width=.16),dict(type='line',net='MIC_DOUT',layers=[1],points=[(2.95,73.8),(2.95,72.55),(3.075,72.425)],width=.16)]:m.validate(q)
# Offline routing objective: allow only a short horizontal crossing window, not relaxed native rules.
native_special=a.special[:]
window=box(.9,75.6,5.5,79.0)
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508).difference(window)))
exec(inspect.getsource(a.route).replace('nc=cost+2.5','nc=cost+8'),a.__dict__)

for pt,l in [((2.425,73),2),((2.425,74),2),((2.65,74.5),2),((2.65,75),1),((1.85,76.5),1),((1.85,77.3),1),((2.5,77.3),1),((3.8,77.3),1)]:
 g=m.Point(pt);bad=[]
 for n,ll,gg,id in m.obs:
  if n!='I2S_WS' and l in ll and gg.distance(g)<.2341:bad.append((id,n,round(gg.distance(g),4)))
 for i,q in enumerate(a.new):
  gg=m.LineString(q['points']).buffer(q['width']/2) if q['type']=='line' else m.Point(q['points'][0]).buffer(.25)
  if l in q['layers'] and gg.distance(g)<.245:bad.append(('new'+str(i),q['net'],round(gg.distance(g),4)))
 for i,(ll,gg)in enumerate(a.special):
  if l in ll and gg.distance(g)<.092:bad.append(('special'+str(i),'',round(gg.distance(g),4)))
 print(pt,l,bad)
