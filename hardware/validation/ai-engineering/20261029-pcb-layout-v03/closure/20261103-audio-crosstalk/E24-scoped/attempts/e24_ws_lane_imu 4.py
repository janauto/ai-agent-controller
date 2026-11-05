import native_route_model as m,json
p=json.loads((m.C/'E24-clock-lane-plan.json').read_text());m.load('E24-WS-ground-geometry');ids=['27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95','60f25747e2d5d36d','6b15eef5e1c1e17f','a985f7c5045ca163'];rm={**p['remove'],**{h['id']:{'type':h['type'],'net':b['netName'],'reason':'reserve adjacent WS lane; relocate IMU escape via'}for h,b in m.rows if h.get('id')in ids}};m.load('E24-WS-ground-geometry',rm);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
for q in p['routes']:m.validate(q)
qs=[{'type':'line','net':'IMU_INT','layers':[1],'points':[a.pad('U1',18),(8.825,76.75),(9.1,77.025)],'width':.16},{'type':'via','net':'IMU_INT','layers':[1,2],'points':[(9.1,77.025)],'diameter':.5},{'type':'line','net':'IMU_INT','layers':[2],'points':[(9.1,77.025),(10.5,75.625),(10.5,75.45)],'width':.16}]
for q in qs:m.validate(q)
a.route('I2S_WS',a.pad('U1',5),a.pad('U3',1),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-MCU-clock-IMU','E24-WS-ground-geometry',rm)
