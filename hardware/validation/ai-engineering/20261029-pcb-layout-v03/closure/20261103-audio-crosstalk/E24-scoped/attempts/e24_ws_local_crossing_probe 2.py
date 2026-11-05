import native_route_model as m,json
name='E24-R16-gap-geometry';m.load(name);a=m.a
ids={'27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9'};rm={h['id']:{'type':h['type'],'net':'I2S_WS','reason':'offline comparison: eliminate long broadside coupling, one perpendicular transition region'}for h,b in m.rows if h.get('id')in ids};assert len(rm)==3
m.load(name,rm)
qs=[{'type':'line','net':'I2S_WS','layers':[1],'points':[(1.45,87.15),(1.45,75.15),(2.3,75.15),(2.3,70.55)],'width':.16},{'type':'via','net':'I2S_WS','layers':[1,2],'points':[(2.3,70.55)],'diameter':.5},{'type':'line','net':'I2S_WS','layers':[2],'points':[(2.3,70.55),(2.65,70.2),(2.65,67.1),(3.1,66.65),(3.1,66.05)],'width':.16}]
for q in qs:m.validate(q)
m.write_plan('E24-WS-local-crossing-probe',name,rm)
print('Native clearance model passed; USB return/crossing review NOT PASSED, NOT APPLIED')
