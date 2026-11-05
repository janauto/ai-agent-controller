import native_route_model as m,json,inspect
from shapely.geometry import box
rm={id:{'type':'LINE','net':'I2S_WS','reason':'remove projected USB parallel trunk'} for id in ['27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95']}
rm.update({i:{'type':t,'net':'MIC_DOUT','reason':'shift MIC via upward 1.375 mm to open WS route'} for i,t in [('3111b844000007bb','VIA'),('3111b844000007ba','LINE'),('3111b844000007bc','LINE')]})
rm.update({i:{'type':'LINE','net':'CHG_INT','reason':'reconnect local charge interrupt around WS corridor'} for i in ['b455f6c0382fd7ff','59e7cf048da5416a','2956caa9b19cb0c7']})
m.load('E24-resume-geometry',rm);a=m.a
for q in [dict(type='via',net='MIC_DOUT',layers=[1,2],points=[(2.95,73.8)],diameter=.5),dict(type='line',net='MIC_DOUT',layers=[2],points=[(2.85,70.35),(2.85,73.7),(2.95,73.8)],width=.16),dict(type='line',net='MIC_DOUT',layers=[1],points=[(2.95,73.8),(2.95,72.55),(3.075,72.425)],width=.16)]:m.validate(q)
# Offline routing objective: allow only a short horizontal crossing window, not relaxed native rules.
native_special=a.special[:]
window=box(.9,75.6,5.5,79.0)
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508).difference(window)))
exec(inspect.getsource(a.route).replace('nc=cost+2.5','nc=cost+8').replace("else:raise RuntimeError((net,'no route',count))","else:\n  np.savez_compressed(C/'E24-WS-reachability.npz',reachable=np.isfinite(dist).reshape(2,H,W),block=block,vm=vm,targets=targets,sources=sources);raise RuntimeError((net,'no route',count))"),a.__dict__)
a.route('I2S_WS',a.pad('U1',5),a.pad('U3',1),1,1)
a.special=native_special
# Native clearance unchanged; USB buffer is specific audio screening, not applied to control terminal.
b1=next(b for h,b in m.rows if h['id']=='b455f6c0382fd7ff');b2=next(b for h,b in m.rows if h['id']=='2956caa9b19cb0c7')
print('CHG terminals',b1,b2,flush=True)
a.route('CHG_INT',(2.55,57.25),(3.95,72.75),2,2)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-CHG-corridor','E24-resume-geometry',rm)
