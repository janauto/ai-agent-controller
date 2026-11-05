import json,pathlib,native_route_model as m
C=pathlib.Path('/tmp/pack-v03-e21-cache');base=json.loads((C/'E24-restored-geometry.json').read_text());poses=json.loads((C/'E23-H21-readback.json').read_text())['result']
for ref in ['U3','R3']:base['result']['pins'][ref]=poses['pins'][ref]
base['result']['offline_hypothesis']='U3/R3 pin geometry from H21; native E24 unchanged'
(C/'E24-mic-rotate-simulated.json').write_text(json.dumps(base));m.load('E24-mic-rotate-simulated');a=m.a
rm={h['id']:{'type':h['type'],'net':'MIC_DOUT','reason':'MIC scoped layout hypothesis'}for h,b in m.rows if h['type']in ['LINE','VIA']and b.get('netName')=='MIC_DOUT'}
m.load('E24-mic-rotate-simulated',rm)
for n,ll,g,id in m.obs:
 if n in ['USB_D_PLUS','USB_D_MINUS']:a.special.append(({1,2},g.buffer(.508)))
a.route('MIC_DOUT',a.pad('U3',6),a.pad('R3',1),1,1)
a.route('MIC_DOUT',a.pad('U1',6),a.pad('R3',1),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-MIC-rotate-probe','E24-mic-rotate-simulated',rm)
