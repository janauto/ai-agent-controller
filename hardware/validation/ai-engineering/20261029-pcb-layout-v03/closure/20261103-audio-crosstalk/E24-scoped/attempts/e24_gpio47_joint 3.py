import native_route_model as m,json
p=json.loads((m.C/'E24-WS-GPIO47-soft-diagnostic-plan.json').read_text());m.load('E24-WS-GPIO47-simulated',p['remove']);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
for q in p['routes']:m.validate(q)
h,b=next((h,b)for h,b in m.rows if h.get('id')=='97a544b8e3904d0a');a.route(b['netName'],(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254),b['layerId'],b['layerId'])
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-GPIO47-joint-candidate','E24-WS-GPIO47-simulated',p['remove']);print('OFFLINE ONLY. Schematic and firmware interface decision required.')
