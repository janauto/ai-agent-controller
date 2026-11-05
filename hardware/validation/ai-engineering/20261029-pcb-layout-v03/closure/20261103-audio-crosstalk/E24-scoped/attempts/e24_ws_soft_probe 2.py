import native_route_model as m,json,inspect,numpy as np
from shapely.geometry import Point,LineString
m.load('E24-MIC-local-geometry');a=m.a;original=m.obs[:]
ids=['40e4b88db66b5111','f874e04e0b15cfa2','bc02df31d2099dfa','e1e48a48e8dc69ec','a8121a2c99a6b22e','8b61ed8c95942593','5fdbe5671387516e','b8adeca88a7470c0','15b9e31fbc06fac2']
rm={h['id']:{'type':h['type'],'net':'I2S_WS','reason':'amp WS lower loop'}for h,b in m.rows if h.get('id')in ids}
def fullusb():
 for n,ll,g,id in m.obs:
  if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
m.load('E24-MIC-local-geometry',rm);fullusb();fixed_block,fixed_vias=a.masks('I2S_WS')
barrier={h['id']:{'type':h['type'],'net':b['netName'],'reason':'SOFT crossing diagnostic, NOT READY FOR APPLY'}for h,b in m.rows if h['type']=='LINE'and b.get('netName')not in ['I2S_WS']and not b.get('netName','').startswith('USB_D')and max(b['startY'],b['endY'])*.0254>38 and min(b['startY'],b['endY'])*.0254<68}
m.load('E24-MIC-local-geometry',{**rm,**barrier});fullusb();softmask=a.masks
def masks(net):
 bl,vi=softmask(net);return bl,vi|fixed_vias
a.masks=masks;a.cross_pen=fixed_block.astype(float)*1000
src=inspect.getsource(a.route).replace("*(1 if l==0 else 1.025)","*(1 if l==0 else 1.025)*(1+cross_pen[l,yy,xx])")
exec(src,a.__dict__)
a.route('I2S_WS',(4.2,67.15),(10.6,41.5),2,1)
hits={}
for q in a.new:
 g=LineString(q['points']).buffer(.08)if q['type']=='line'else Point(q['points'][0]).buffer(.25)
 for n,ll,gg,id in original:
  if id in barrier and set(q['layers'])&ll and g.distance(gg)<.152:hits[id]=barrier[id]
print('crossings',json.dumps(hits),flush=True)
m.write_plan('E24-WS-soft-diagnostic','E24-MIC-local-geometry',{**rm,**hits})
