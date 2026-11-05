import native_route_model as m
m.load('E24-WS-ground-geometry');a=m.a
rm={h['id']:{'type':h['type'],'net':'I2S_BCLK','reason':'move clock crossbar north to reserve WS crossing'}for h,b in m.rows if h['type']=='LINE'and b.get('netName')=='I2S_BCLK'and b['layerId']==2 and min(b['startX'],b['endX'])*.0254>7.8 and max(b['startX'],b['endX'])*.0254<10.2 and min(b['startY'],b['endY'])*.0254>77.70 and max(b['startY'],b['endY'])*.0254<78.66}
print('remove',len(rm),flush=True);m.load('E24-WS-ground-geometry',rm)
q={'type':'line','net':'I2S_BCLK','layers':[2],'points':[(7.775,79.55),(8.1,79.875),(10.2,79.875),(10.65,79.425),(10.65,77.25)],'width':.16};m.validate(q);m.write_plan('E24-clock-lane','E24-WS-ground-geometry',rm);print('manual lane valid')
