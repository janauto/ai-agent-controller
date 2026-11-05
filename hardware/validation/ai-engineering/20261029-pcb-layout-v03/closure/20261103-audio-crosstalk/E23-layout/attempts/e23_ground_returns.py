import native_route_model as m,json
m.load('E23-H19-readback',ground_pours=True);a=m.a
for q in json.loads((m.C/'E23-H20-ground-bridges-plan.json').read_text())['routes']:m.validate(q)
log=[]
for ref,pin,w in [('U4','17',.30),('C14','2',.30),('C20','2',.20),('R3','2',.16),('R18','2',.16),('U3','2',.20),('C22','2',.16),('U8','3',.20),('U8','7',.20),('U8','9',.20),('SW6','4',.20)]:
 p=next(p for p in m.r['pins'][ref]if p['padNumber']==pin);a.width=w
 try:a.route('GND',(p['x']*.0254,p['y']*.0254),(14.5009,40.8),p['layer'],2);log.append({'ref':ref,'pin':pin,'ok':True})
 except RuntimeError as ex:print(ref,pin,str(ex),flush=True);log.append({'ref':ref,'pin':pin,'ok':False,'error':str(ex)})
 m.write_plan('E23-H20-ground-returns','E23-H19-readback',{})
(m.C/'E23-H20-ground-returns-outcomes.json').write_text(json.dumps(log,indent=2))
