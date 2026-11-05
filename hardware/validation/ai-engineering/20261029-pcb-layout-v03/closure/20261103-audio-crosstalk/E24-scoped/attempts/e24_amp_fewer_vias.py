import native_route_model as m,json,inspect
p=json.loads((m.C/'E24-WS-soft-diagnostic-plan.json').read_text());m.load('E24-MIC-local-geometry',p['remove']);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
src=inspect.getsource(a.route).replace('nc=cost+2.5','nc=cost+8.0');exec(src,a.__dict__)
a.route('I2S_WS',a.pad('U3',1),a.pad('U4',14),1,1)
lookup={h.get('id'):b for h,b in m.rows}
for id in ['7e713d8146d9baf6','6321b73fdfd27bc5','19b474cdfd6172eb']:
 b=lookup[id];a.route(b['netName'],(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254),b['layerId'],b['layerId'])
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-amp-fewer-vias','E24-MIC-local-geometry',p['remove'])
