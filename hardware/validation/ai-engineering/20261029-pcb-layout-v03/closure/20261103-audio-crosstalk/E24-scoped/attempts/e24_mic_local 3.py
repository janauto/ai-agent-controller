import native_route_model as m
m.load('E24-MIC-reopened-geometry');a=m.a
ids=['585ba17559541486','e470aa17f156697f','940bc2c74c73bbc0','8814945a680a6bda','c9b6bde03c0865ff','9f33436ad68ca719','f58dd89660577a52']
rm={h['id']:{'type':h['type'],'net':'MIC_DOUT','reason':'replace short USB-adjacent mic local loop'} for h,b in m.rows if h.get('id')in ids};assert len(rm)==len(ids)
m.load('E24-MIC-reopened-geometry',rm)
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
a.route('MIC_DOUT',a.pad('U3',6),a.pad('R3',1),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-MIC-local','E24-MIC-reopened-geometry',rm)
