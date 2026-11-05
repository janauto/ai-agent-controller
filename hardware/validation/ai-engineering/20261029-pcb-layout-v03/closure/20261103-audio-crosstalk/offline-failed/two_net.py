import route_audio as a,json
base=json.loads((a.C/'audio-plan-base.json').read_text());a.new=[q for q in base if q.get('fixed') and q['net']!='I2S_BCLK']
a.NETS={'I2S_WS','MIC_DOUT'}
a.obs=[o for o in a.obs if not o[3].startswith('NEWPOWER')]
seen={o[3]for o in a.obs}
for h,b in a.rows:
 if h['type']=='LINE'and h['id']not in seen and b.get('netName')not in a.NETS:
  a.obs.append((b['netName'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
 if h['type']=='VIA'and h['id']not in seen and b.get('netName')not in a.NETS:
  a.obs.append((b['netName'],{1,2},a.Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),h['id']))
# This is an offline screening target, not a native design-rule change.
a.special=[(ls,g.buffer(-.258)) if g.area>0 else (ls,g)for ls,g in []] if False else a.special
for n,u,v,al,bl in [('I2S_WS',(10.6,41.5),(4.2,67.15),1,2),('I2S_WS',(4.4,88.25),(4.2,67.15),2,2),('MIC_DOUT',(4.5,87.1),(7.1,69.2),2,1)]:a.route(n,u,v,al,bl)
(a.C/'two-net-plan.json').write_text(json.dumps(a.new,indent=2,default=int))
