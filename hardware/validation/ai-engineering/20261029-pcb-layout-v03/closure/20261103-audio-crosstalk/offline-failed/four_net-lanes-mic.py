import route_audio as a,json
# Keep original power and controls; remove four audio networks only.
a.NETS={'I2S_WS','I2S_BCLK','MIC_DOUT','SPK_DIN'}
a.obs=[o for o in a.obs if not o[3].startswith('NEWPOWER') and not (o[0]=='SPK_DIN' and '.' not in o[3])]
seen={o[3]for o in a.obs}
for h,b in a.rows:
 if h['type']=='LINE' and h['id']not in seen and b.get('netName')not in a.NETS:a.obs.append((b['netName'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
a.new=[]
# Preserve only amp fanout, reroute all microphone fanout to avoid illegal presets.
a.line('I2S_BCLK',1,[a.pad('U4',16),(10.2,43.025),(10.2,44)]);a.via('I2S_BCLK',(10.2,44))
a.line('I2S_BCLK',2,[(10.2,44),(10.9,44.7),(10.9,45.3)]);a.via('I2S_BCLK',(10.9,45.3))
a.line('I2S_WS',1,[a.pad('U4',14),(10.25,41.65),(10.45,41.65),(10.6,41.5)])
a.line('I2S_WS',1,[a.pad('U3',1),(2.85,67.35),(2.85,67.3),(3.1,67.05),(4.1,67.05),(4.2,67.15)]);a.via('I2S_WS',(4.2,67.15))
tasks=[
 ('MIC_DOUT',a.pad('U3',6),(2.9,74.0),1,2,True),
 ('I2S_BCLK',a.pad('U1',4),(8.3,89.8),1,1,True),
 ('I2S_BCLK',(8.3,89.8),(8.3,88.1),1,1,True),
 ('I2S_BCLK',(8.3,88.1),(8.3,84.0),1,2,True),
 ('I2S_BCLK',(8.3,84.0),(8.3,82.8),2,2,True),
 ('I2S_BCLK',(8.3,82.8),(8.3,79),2,1,True),
 ('I2S_BCLK',(8.3,79),a.pad('U3',4),1,1,False),
 ('I2S_WS',a.pad('U1',5),a.pad('U3',1),1,1,False),
 ('MIC_DOUT',a.pad('U1',6),a.pad('U3',6),1,1,False),
 ('MIC_DOUT',a.pad('U3',6),a.pad('R3',1),1,1,False),
 ('I2S_WS',(10.6,41.5),a.pad('U3',1),1,1,False),
 ('I2S_BCLK',(10.9,45.3),a.pad('U3',4),1,1,False),
 ('SPK_DIN',a.pad('U1',7),a.pad('U4',1),1,1,False)
]
for n,u,v,al,bl,point in tasks:
 print('start',n,u,v,flush=True);a.route(n,u,v,al,bl,point_mode=point)
(a.C/'four-net-plan.json').write_text(json.dumps(a.new,indent=2,default=int))
