import native_route_model as m
ids={'44143c403b9e9ac0','448c4525ca3428d9','d92a2c110000086a'};m.load('E24-BCLK-local-geometry');rm={h['id']:{'type':h['type'],'net':'I2S_BCLK','reason':'increase clearance to R16 pad corner'}for h,b in m.rows if h.get('id')in ids};assert len(rm)==3
m.load('E24-BCLK-local-geometry',rm);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
q={'type':'line','net':'I2S_BCLK','layers':[2],'points':[(3.4,70.6),(3.4,73.45),(5.95,76.0),(5.95,78.4)],'width':.16};m.validate(q);m.write_plan('E24-BCLK-R16-gap','E24-BCLK-local-geometry',rm)
