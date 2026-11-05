import native_route_model as m
m.load('E24-restored-geometry');a=m.a
ids=['47e6fe7b74be8296','d7361bcdc9715c7e','62282c89ef99dd02','ea12d5b3bc3a994c']
rm={h['id']:{'type':h['type'],'net':'MIC_DOUT','reason':'remove USB-overlapping MIC MCU trunk; preserve microphone/R3 branch'}for h,b in m.rows if h.get('id')in ids};assert len(rm)==len(ids)
m.load('E24-restored-geometry',rm)
for n,ll,g,id in m.obs:
 if n in ['USB_D_PLUS','USB_D_MINUS']:a.special.append(({1,2},g.buffer(.508)))
a.route('MIC_DOUT',a.pad('U1',6),a.pad('R3',1),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-MIC-trial','E24-restored-geometry',rm)
