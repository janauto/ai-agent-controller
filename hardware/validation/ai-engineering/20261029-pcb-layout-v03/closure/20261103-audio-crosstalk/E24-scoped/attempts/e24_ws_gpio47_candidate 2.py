import native_route_model as m,json
C=m.C;b=json.loads((C/'E24-WS-ground-geometry.json').read_text());r=b['result']
assert next(p for p in r['pins']['U1']if p['padNumber']=='5')['net']=='I2S_WS';assert next(p for p in r['pins']['U1']if p['padNumber']=='24')['net']==''
for p in r['pins']['U1']:
 if p['padNumber']=='5':p['net']=''
 if p['padNumber']=='24':p['net']='I2S_WS'
r['offline_hypothesis']='Pin reassignment candidate only; NOT applied. Requires schematic/firmware interface decision.';(C/'E24-WS-GPIO47-simulated.json').write_text(json.dumps(b));m.load('E24-WS-GPIO47-simulated');ids=['27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95'];rm={h['id']:{'type':h['type'],'net':'I2S_WS','reason':'candidate free GPIO47 escape replaces GPIO5 trunk'}for h,b in m.rows if h.get('id')in ids};m.load('E24-WS-GPIO47-simulated',rm);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
a.route('I2S_WS',a.pad('U1',24),a.pad('U3',1),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-GPIO47-candidate','E24-WS-GPIO47-simulated',rm)
