import native_route_model as m,json
from shapely.geometry import LineString
name='E24-BCLK-local-geometry';m.load(name);a=m.a
r=json.loads((m.C/(name+'.json')).read_text());dx=-.8/.0254
for p in r['result']['pins']['R16']:p['x']+=dx
# Hypothetical only: source COMPONENT updated alongside two real pad samples.
rs=[]
for h,b in m.rows:
 if h.get('id')=='694b308eeb920565':b['x']+=dx
 rs.append(json.dumps(h)+'||'+json.dumps(b))
r['result']['source']='|\n'.join(rs)+'|\n';(m.C/'E24-R16-shift-simulated.json').write_text(json.dumps(r))
ws={'27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95'}
usb={'cfcb88aad0c74559','50a145ba095b7b6a','528932e5215f507f','c1f575b8c6a685a8'};rm={}
for h,b in m.rows:
 if h['type']not in ['LINE','VIA']:continue
 n=b['netName'];pts=[(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]if h['type']=='LINE'else[(b['centerX']*.0254,b['centerY']*.0254)]
 if h['id']in ws|usb or(n in ['I2S_BCLK','MIC_DOUT']and max(x for x,y in pts)<10.9 and max(y for x,y in pts)>73.1):rm[h['id']]={'type':h['type'],'net':n,'reason':'joint neck with R16 -0.8mm X hypothesis'}
m.load('E24-R16-shift-simulated',rm)
# USB only shortened local resistor access; keep original widths.
for n,pts in [('USB_D_PLUS',[(2.30000048,76.2999998),a.pad('R16',1)]),('USB_D_PLUS_MCU',[a.pad('R16',2),(4.85,77.39628),(4.85,77.59082018)])]:
 q={'type':'line','net':n,'layers':[2],'points':pts,'width':.30 if n=='USB_D_PLUS' else .20};m.validate(q)
# Add actual and replacement USB projection exclusions for audio.
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
for q in a.new:a.special.append(({1,2},LineString(q['points']).buffer(q['width']/2+.508)))
print('R16 shifted geometry and USB local connections validated',flush=True)
for n,ref,p,s,t in [('I2S_WS','U1',5,'U3',1),('I2S_BCLK','U1',4,'U3',4),('I2S_BCLK','U1',4,'U4',16),('MIC_DOUT','U1',6,'U3',6)]:a.route(n,a.pad(ref,p),a.pad(s,t),1,1)
a.route('USB_VBUS_PRESENT',(3.7,79.05),(3.7,75.1),2,2)
m.write_plan('E24-R16-shift-joint','E24-R16-shift-simulated',rm)
