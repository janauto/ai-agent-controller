import route_audio as a,json
# Keep original power and controls; remove four audio networks only.
a.NETS={'I2S_WS','I2S_BCLK','MIC_DOUT','SPK_DIN','USB_VBUS_PRESENT','I2C_SDA'}
a.obs=[o for o in a.obs if not o[3].startswith('NEWPOWER') and not (o[0] in {'SPK_DIN','USB_VBUS_PRESENT','I2C_SDA'} and '.' not in o[3])]
seen={o[3]for o in a.obs}
for h,b in a.rows:
 if h['type']=='LINE' and h['id']not in seen and b.get('netName')not in a.NETS:a.obs.append((b['netName'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
a.new=[]
# Preserve only amp fanout, reroute all microphone fanout to avoid illegal presets.
a.line('I2S_BCLK',1,[a.pad('U4',16),(10.2,43.025),(10.2,44)]);a.via('I2S_BCLK',(10.2,44))
a.line('I2S_BCLK',2,[(10.2,44),(10.9,44.7),(10.9,45.3)]);a.via('I2S_BCLK',(10.9,45.3))
a.line('I2S_WS',1,[a.pad('U4',14),(10.25,41.65),(10.45,41.65),(10.6,41.5)])
a.line('I2S_WS',1,[a.pad('U3',1),(2.85,67.35),(2.85,67.3),(3.1,67.05),(4.1,67.05),(4.2,67.15)]);a.via('I2S_WS',(4.2,67.15))
a.line('I2C_SDA',1,[a.pad('U5','C1'),(6.2,61.2),(6.9,60.5),(7.1,60.5)]);a.via('I2C_SDA',(7.1,60.5))
for n,u,v,al,bl in [
 ('I2S_BCLK',a.pad('U3',4),(8.0,74.0),1,1),
 ('MIC_DOUT',a.pad('U1',6),(8.3,86.5),1,1),
 ('MIC_DOUT',(8.3,86.5),(8.3,79),1,1),
 ('MIC_DOUT',(8.3,79),a.pad('R3',1),1,1),
 ('MIC_DOUT',a.pad('U3',6),a.pad('R3',1),1,1),
 ('I2S_WS',a.pad('U1',5),a.pad('U3',1),1,1),
 ('I2S_BCLK',a.pad('U1',4),a.pad('U3',4),1,1),
 ('I2S_WS',(10.6,41.5),a.pad('U3',1),1,1),
 ('I2S_BCLK',(10.9,45.3),a.pad('U3',4),1,1),
 ('SPK_DIN',a.pad('U1',7),a.pad('U4',1),1,1),
 ('USB_VBUS_PRESENT',a.pad('U1',8),a.pad('U10',1),1,1),
 ('USB_VBUS_PRESENT',a.pad('R19',2),a.pad('U10',1),2,1),
 ('I2C_SDA',a.pad('U1',12),a.pad('R1',2),1,2),
 ('I2C_SDA',a.pad('R1',2),(7.1,60.5),2,2),
 ('I2C_SDA',(7.1,60.5),a.pad('U2',14),2,2),
 ('I2C_SDA',a.pad('U2',14),a.pad('U6',3),2,1)
 ]:
 print('start',n,u,v,flush=True);a.route(n,u,v,al,bl)
(a.C/'six-net-plan.json').write_text(json.dumps(a.new,indent=2,default=int))
