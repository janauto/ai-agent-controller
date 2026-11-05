import native_route_model as m,json
from shapely.geometry import Point,LineString
m.load('E24-restored-geometry');a=m.a;original=m.obs[:]
ids=['47e6fe7b74be8296','d7361bcdc9715c7e','62282c89ef99dd02','ea12d5b3bc3a994c']
rm={h['id']:{'type':h['type'],'net':b['netName'],'reason':'MIC USB trunk replace'}for h,b in m.rows if h.get('id')in ids}
ground={h['id']:{'type':h['type'],'net':'I2S_BCLK','reason':'temporary OFFLINE obstacle probe'}for h,b in m.rows if h['type']=='LINE'and b.get('netName')=='I2S_BCLK'and max(b['startY'],b['endY'])*.0254>70}
m.load('E24-restored-geometry',{**rm,**ground})
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
a.route('MIC_DOUT',a.pad('U1',6),a.pad('R3',1),1,1)
hits={}
for q in a.new:
 g=LineString(q['points']).buffer(.08)if q['type']=='line'else Point(q['points'][0]).buffer(.25)
 for n,ll,gg,id in original:
  if id in ground and set(q['layers'])&ll and g.distance(gg)<.152: hits[id]=ground[id]
print('BCLK conflicts',list(hits),flush=True)
new=a.new[:];m.load('E24-restored-geometry',{**rm,**hits})
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
for q in new:m.validate(q)
m.write_plan('E24-MIC-fullUSB-bclk-probe','E24-restored-geometry',{**rm,**hits})
