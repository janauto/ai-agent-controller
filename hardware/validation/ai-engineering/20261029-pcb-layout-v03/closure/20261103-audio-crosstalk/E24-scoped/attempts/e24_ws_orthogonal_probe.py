import native_route_model as m,json,inspect
from shapely.geometry import box
rm={id:{'type':'LINE','net':'I2S_WS','reason':'remove projected USB parallel trunk'} for id in ['27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95']}
m.load('E24-resume-geometry',rm);a=m.a
# Offline routing objective: allow only a short horizontal crossing window, not relaxed native rules.
window=box(.9,74.85,3.2,75.2)
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508).difference(window)))
exec(inspect.getsource(a.route).replace('nc=cost+2.5','nc=cost+8'),a.__dict__)
a.route('I2S_WS',a.pad('U1',5),a.pad('U3',1),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-orthogonal-probe','E24-resume-geometry',rm)
