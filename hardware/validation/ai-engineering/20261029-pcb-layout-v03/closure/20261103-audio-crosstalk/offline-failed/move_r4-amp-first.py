from pathlib import Path
s=Path('/tmp/pack-v03-e21-cache/four_net-lanes.py').read_text();exec(s.split('tasks=[')[0])
a.NETS.add('CHG_INT')
a.obs=[o for o in a.obs if not(o[0]=='CHG_INT' and '.'not in o[3]) and not o[3].startswith('R4.')]
# Shift/rotate one backside pull-up, preserving package and net assignment.
for p in a.r['pins']['R4']:
 p['x']=(8.0-(p['x']*.0254-6.8))/.0254;p['y']=(73.5-(p['y']*.0254-74.7))/.0254;p['rotation']=(p['rotation']+180)%360
 w,h=p['pad'][1]*.0254,p['pad'][2]*.0254
 g=a.translate(a.rotate(a.box(-w/2,-h/2,w/2,h/2),p['rotation'],origin=(0,0)),p['x']*.0254,p['y']*.0254)
 a.obs.append((p['net'],{2},g,'R4.'+p['padNumber']))
a.new.append({'type':'line','net':'3V3','layers':[2],'width':.4,'points':[(7.2,75),(7.2,74.4),(7.248,73.5)],'fixed':True})
a.line('CHG_INT',1,[a.pad('U5','A1'),(5.45,61.25),(5.45,58.45),(6.55,57.35),(6.55,55.35),(6.25,55.05),(3.95,55.05),(2.7,56.3),(2.7,57.1)]);a.via('CHG_INT',(2.7,57.1))
a.new=[q for q in a.new if q['net']!='I2S_BCLK' and not(q['net']=='I2S_WS' and min(p[1]for p in q['points'])<60)]
tasks=[
 ('I2S_BCLK',a.pad('U4',16),(10.2,43.25),1,2,True),
 ('I2S_WS',a.pad('U4',14),(9.8,44.075),1,2,True),
 ('I2S_WS',(9.8,44.075),a.pad('U3',1),2,1,False),
 ('I2S_BCLK',(10.2,43.25),a.pad('U3',4),2,1,False),
 ('I2S_BCLK',a.pad('U1',4),(8.3,89.8),1,1,True),
 ('I2S_BCLK',(8.3,89.8),(8.3,88.1),1,1,True),
 ('I2S_BCLK',(8.3,88.1),(8.3,84.0),1,2,True),
 ('I2S_BCLK',(8.3,84.0),(8.3,82.8),2,2,True),
 ('I2S_BCLK',(8.3,82.8),(8.3,79),2,1,True),
 ('I2S_BCLK',(8.3,79),a.pad('U3',4),1,1,False),
 ('I2S_WS',a.pad('U1',5),a.pad('U3',1),1,1,False),
 ('MIC_DOUT',a.pad('U1',6),a.pad('U3',6),1,1,False),
 ('MIC_DOUT',a.pad('U3',6),a.pad('R3',1),1,1,False),

 ('SPK_DIN',a.pad('U1',7),a.pad('U4',1),1,1,False),
 ('CHG_INT',a.pad('U1',19),a.pad('R4',2),1,2,False),
 ('CHG_INT',a.pad('R4',2),(2.7,57.1),2,2,False),
]
for n,u,v,al,bl,point in tasks:
 print('start',n,u,v,flush=True);a.route(n,u,v,al,bl,point_mode=point)
(a.C/'move-r4-plan.json').write_text(json.dumps(a.new,indent=2,default=int))
