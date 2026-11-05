from pathlib import Path
s=Path('/tmp/pack-v03-e21-cache/move_r4.py').read_text();exec(s.rsplit('\ntasks=[',1)[0])
extra={'SPK_OUT_P','SPK_OUT_N','PA_GAIN','AMP_SD'};a.NETS|=extra
remove_power={'2f0a8d9136359411','636f707b53a45743'}
a.obs=[o for o in a.obs if not(o[0]in extra and '.'not in o[3]) and not o[3].startswith(('U4.','R5.')) and o[3]not in remove_power]
for ref in ['U4','R5']:
 for p in a.r['pins'][ref]:
  p['y']+=2/.0254;w,h=p['pad'][1]*.0254,p['pad'][2]*.0254
  g=a.translate(a.rotate(a.box(-w/2,-h/2,w/2,h/2),p['rotation'],origin=(0,0)),p['x']*.0254,p['y']*.0254)
  a.obs.append((p['net'],{p['layer']},g,ref+'.'+p['padNumber']))
a.new=[q for q in a.new if q['net']!='I2S_BCLK' and not(q['net']=='I2S_WS' and min(p[1]for p in q['points'])<60)]
a.new += [{'type':'line','net':'VSYS','layers':[1],'width':.3,'points':[(6.4,41.25),(6.6,41.45),(6.6,42.775),a.pad('U4',8),a.pad('U4',7)],'fixed':True},{'type':'line','net':'VSYS','layers':[1],'width':.4,'points':[(7.4,46.2),(7.4,48.5),a.pad('R5',1)],'fixed':True}]
a.special=[]
for h,b in a.rows:
 if h['type']=='REGION'and 'TRACK'in b.get('prohibitType',[]):
  for p in b['path']:a.special.append(({1,2}if b['layerId']==12 else {b['layerId']},a.pathpoly(p)))
for xy in [(12,72.5),(5,14.5),(19,14.5)]:a.special.append(({1,2},a.Point(*xy).buffer(2.5)))
for n,ls,g,i in a.obs:
 if n.startswith('USB_D'):a.special.append(({1,2},g.buffer(.508)))
 if n=='SW':a.special.append(({1,2},g.buffer(.4)))
# Separate power-output routing and input fanout, keeping all hardware nets.
a.line('PA_GAIN',1,[a.pad('U4',2),(8.7503,47.5),(9.253,48.0027),a.pad('R5',2)])
a.route('AMP_SD',a.pad('U4',4),a.pad('R20',2))
for n,pad,lo,hi in [('SPK_OUT_P',9,(7.55,41.6),(9.5,46.9)),('SPK_OUT_N',10,(8.5,41.7),(10.2,47.1))]:
 a.width=.16;a.route(n,a.pad('U4',pad),lo,1,2,point_mode=True)
 a.width=.3;a.route(n,lo,hi,2,1,point_mode=True)
 a.route(n,hi,a.pad('J3',1 if pad==9 else 2),1,1)
a.width=.16
for q in a.new:
 if q['net']in ['SPK_OUT_P','SPK_OUT_N']:
  g=a.LineString(q['points']).buffer(q.get('width',.3)/2)if q['type']=='line'else a.Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
  a.special.append(({1,2},g.buffer(.4).difference(a.Point(8.5,44).buffer(4))))
for n,pad,via in [('I2S_WS',14,(10.6,44)),('I2S_BCLK',16,(10.6,45)),('SPK_DIN',1,(10.3,46))]:a.route(n,a.pad('U4',pad),via,1,2,point_mode=True)
tasks=[
 ('I2S_WS',(10.6,44),a.pad('U3',1),2,1,False),
 ('I2S_BCLK',(10.6,45),a.pad('U3',4),2,1,False),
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
(a.C/'layout-trial-plan.json').write_text(json.dumps(a.new,indent=2,default=int))
