import native_route_model as m
m.load('E24-BCLK-local-geometry');a=m.a
ids=['27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95']
rm={h['id']:{'type':h['type'],'net':'I2S_WS','reason':'replace WS USB-overlapping MCU trunk'}for h,b in m.rows if h.get('id')in ids};assert len(rm)==len(ids)
m.load('E24-BCLK-local-geometry',rm)
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
a.route('I2S_WS',a.pad('U1',5),a.pad('U3',1),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-MCU-after-clock-via','E24-BCLK-local-geometry',rm)
