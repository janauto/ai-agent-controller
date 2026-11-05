import native_route_model as m,json
p=json.loads((m.C/'E24-MIC-local-plan.json').read_text());m.load('E24-MIC-reopened-geometry',p['remove']);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
qs=[{'type':'line','net':'MIC_DOUT','layers':[1],'points':[(2.63906,68.499),(2.9,68.499),(3.076,68.675),(3.25,68.675)],'width':.16},{'type':'via','net':'MIC_DOUT','layers':[1,2],'points':[(3.25,68.675)],'diameter':.5},{'type':'line','net':'MIC_DOUT','layers':[2],'points':[(3.25,68.675),(3.25,69.95),(2.85,70.35),(2.85,72.425)],'width':.16},{'type':'via','net':'MIC_DOUT','layers':[1,2],'points':[(2.85,72.425)],'diameter':.5},{'type':'line','net':'MIC_DOUT','layers':[1],'points':[(2.85,72.425),(3.075,72.425),(3.7,73.05),(4.75,73.05),(5.075,72.725),(5.075,72.325),(4.95,72.2),(4.95,71.75),(5.25,71.45),(5.85,71.45),(6.0,71.3),(6.65,71.3),(6.8,71.15),(7.025,71.15)],'width':.16}]
for q in qs:m.validate(q)
m.write_plan('E24-MIC-local-clean','E24-MIC-reopened-geometry',p['remove']);print('validated 45-degree local route with two vias')
