import native_route_model as m,json,inspect,numpy as np
from shapely.geometry import Point,LineString
m.load('E24-WS-GPIO47-simulated');a=m.a;original=m.obs[:]
ids=['27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95']
rm={h['id']:{'type':h['type'],'net':'I2S_WS','reason':'amp WS lower loop'}for h,b in m.rows if h.get('id')in ids}
def fullusb():
 for n,ll,g,id in m.obs:
  if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
m.load('E24-WS-GPIO47-simulated',rm);fullusb();fixed_block,fixed_vias=a.masks('I2S_WS')
barrier={h['id']:{'type':h['type'],'net':b['netName'],'reason':'SOFT crossing diagnostic, NOT READY FOR APPLY'}for h,b in m.rows if h['type']=='LINE'and b.get('netName')not in ['I2S_WS']and not b.get('netName','').startswith('USB_D')and max(b['startY'],b['endY'])*.0254>66 and min(b['startY'],b['endY'])*.0254<91}
m.load('E24-WS-GPIO47-simulated',{**rm,**barrier});fullusb();softmask=a.masks
def masks(net):
 bl,vi=softmask(net);return bl,vi|fixed_vias
a.masks=masks;a.cross_pen=fixed_block.astype(float)*1000
src=inspect.getsource(a.route).replace("*(1 if l==0 else 1.025)","*(1 if l==0 else 1.025)*(1+cross_pen[l,yy,xx])")
exec(src,a.__dict__)
a.route('I2S_WS',a.pad('U1',24),a.pad('U3',1),1,1)
hits={}
for q in a.new:
 g=LineString(q['points']).buffer(.08)if q['type']=='line'else Point(q['points'][0]).buffer(.25)
 for n,ll,gg,id in original:
  if id in barrier and set(q['layers'])&ll and g.distance(gg)<.152:hits[id]=barrier[id]
print('crossings',json.dumps(hits),flush=True)
m.write_plan('E24-WS-GPIO47-soft-diagnostic','E24-WS-GPIO47-simulated',{**rm,**hits})
