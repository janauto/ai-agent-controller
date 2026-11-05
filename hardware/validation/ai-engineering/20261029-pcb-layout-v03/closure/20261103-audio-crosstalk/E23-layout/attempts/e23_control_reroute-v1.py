import native_route_model as m,json
r=m.load('E23-H19-readback');remove={h['id']:{'type':h['type'],'net':b['netName'],'reason':'reroute trapped control net after placement'}for h,b in m.rows if h['type']in('LINE','VIA')and b['netName']=='CHG_INT'}
# Preserve existing pad escapes; remove only non-escape CHG routes (later regenerate as existing presets).
p=json.loads((m.C/'E23-H-route-v18-plan.json').read_text());print('remove',len(remove),flush=True)
m.load('E23-H19-readback',remove);a=m.a;log=[]
for label,n,s,e,sl,el in [('SCL-U6-U2','I2C_SCL',(19.5,35.35),(19,42.42),1,2),('SCL-U5-U2','I2C_SCL',(6,60.6),(19,42.42),2,2),('SCL-R2-U5','I2C_SCL',(15.375,70.55),(6,60.6),2,2),('SCL-U1-R2','I2C_SCL',(8.5,74.5),(15.375,70.55),2,2)]:
 try:a.route(n,s,e,sl,el);log.append({'label':label,'ok':True})
 except RuntimeError as ex:print(label,str(ex),flush=True);log.append({'label':label,'ok':False,'error':str(ex)})
 m.write_plan('E23-H20-control-trial','E23-H19-readback',remove)
(m.C/'E23-H20-control-trial-outcomes.json').write_text(json.dumps(log,indent=2))
