import native_route_model as m,json
C=m.C;p=json.loads((C/'E24-WS-soft-diagnostic-plan.json').read_text());m.load('E24-MIC-local-geometry',p['remove']);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
for q in p['routes']:m.validate(q)
lookup={h.get('id'):(h,b)for h,b in m.rows}
for id in ['7e713d8146d9baf6','6321b73fdfd27bc5','19b474cdfd6172eb']:
 h,b=lookup[id];s=(b['startX']*.0254,b['startY']*.0254);t=(b['endX']*.0254,b['endY']*.0254);print(id,b['netName'],flush=True);a.route(b['netName'],s,t,b['layerId'],b['layerId'])
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-amp-joint','E24-MIC-local-geometry',p['remove'])
