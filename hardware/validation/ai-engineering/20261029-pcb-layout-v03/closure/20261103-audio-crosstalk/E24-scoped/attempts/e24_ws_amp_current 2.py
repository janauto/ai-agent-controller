import native_route_model as m
m.load('E24-MIC-reopened-geometry');a=m.a
ids=['40e4b88db66b5111','f874e04e0b15cfa2','bc02df31d2099dfa','e1e48a48e8dc69ec','a8121a2c99a6b22e','8b61ed8c95942593','5fdbe5671387516e','b8adeca88a7470c0','15b9e31fbc06fac2']
rm={h['id']:{'type':h['type'],'reason':'remove amplifier WS long lower loop','net':'I2S_WS'} for h,b in m.rows if h.get('id')in ids};assert len(rm)==len(ids)
m.load('E24-MIC-reopened-geometry',rm)
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
a.route('I2S_WS',(4.2,67.15),(10.6,41.5),2,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-amp-current','E24-MIC-reopened-geometry',rm)
