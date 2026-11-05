import route_audio as a,json
base=json.loads((a.C/'audio-plan-base.json').read_text());a.new=[q for q in base if q.get('fixed')]
lineids={h['id']:b['netName']for h,b in a.rows if h['type']=='LINE'}
keep={'GND','3V3','VSYS','VBUS_FUSED','VBAT','SPK_DIN','SPK_OUT_P','SPK_OUT_N','SW','CHG_INT','AMP_EN','I2C_SCL'}
a.obs=[o for o in a.obs if not o[3].startswith('NEWPOWER')and (o[3]not in lineids or o[0]in keep or o[0].startswith('USB'))]
seen={o[3]for o in a.obs}
for h,b in a.rows:
 if h['type']=='LINE'and h['id']not in seen and b['netName']in keep:
  a.obs.append((b['netName'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
for n,u,v,al,bl in [('I2S_WS',(10.6,41.5),(4.2,67.15),1,2),('I2S_BCLK',(10.9,45.3),(3.4,70.6),1,2),('I2S_WS',(4.4,88.25),(4.2,67.15),2,2),('MIC_DOUT',(4.5,87.1),(7.1,69.2),2,1)]:a.route(n,u,v,al,bl)
(a.C/'audio-plan.json').write_text(json.dumps(a.new,indent=2,default=int))
