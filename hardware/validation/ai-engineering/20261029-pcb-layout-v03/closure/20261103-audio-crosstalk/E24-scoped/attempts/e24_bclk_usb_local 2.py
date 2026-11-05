import native_route_model as m
m.load('E24-WS-ground-geometry');ids=['411705eecd36163a','670e5b29d856f4f0','d55d6a072ff78878'];rm={h['id']:{'type':h['type'],'net':'I2S_BCLK','reason':'move clock via away from USB MCU segment'}for h,b in m.rows if h.get('id')in ids};assert len(rm)==3;m.load('E24-WS-ground-geometry',rm);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
qs=[{'type':'line','net':'I2S_BCLK','layers':[2],'points':[(5.6,76.15),(5.95,76.5),(5.95,78.4)],'width':.16},{'type':'via','net':'I2S_BCLK','layers':[1,2],'points':[(5.95,78.4)],'diameter':.5},{'type':'line','net':'I2S_BCLK','layers':[1],'points':[(5.95,78.4),(5.95,77.8),(5.85,77.7)],'width':.16}]
for q in qs:m.validate(q)
m.write_plan('E24-BCLK-USB-local','E24-WS-ground-geometry',rm)
