import native_route_model as m,json
m.load('E23-H19-readback');log=[]
for label,start,end,sl,el in [('U6-U2',(19.5,35.35),(19,42.42),1,2),('U5-U2',(6,60.6),(19,42.42),2,2),('R2-U5',(15.375,70.55),(6,60.6),2,2),('U1-R2',(8.5,74.5),(15.375,70.55),2,2)]:
 try:m.a.route('I2C_SCL',start,end,sl,el);log.append({'label':label,'ok':True})
 except RuntimeError as e:print(label,str(e),flush=True);log.append({'label':label,'ok':False,'error':str(e)})
 m.write_plan('E23-H20-scl-repair','E23-H19-readback',{})
(m.C/'E23-H20-scl-repair-outcomes.json').write_text(json.dumps(log,indent=2))
