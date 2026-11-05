import native_route_model as m,json
p=json.loads((m.C/'E24-neck-cut-diagnostic-plan.json').read_text());m.load('E24-BCLK-local-geometry');rm=p['remove']
for h,b in m.rows:
 if h['type']in ['LINE','VIA']and b.get('netName')=='MIC_DOUT':rm[h['id']]={'type':h['type'],'net':'MIC_DOUT','reason':'include local MIC loop that blocks clock escape'}
m.load('E24-BCLK-local-geometry',rm);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
for q in [{'type':'line','net':'I2S_WS','layers':[1],'points':[a.pad('U1',5),(4.65,88.6206)],'width':.16},{'type':'via','net':'I2S_WS','layers':[1,2],'points':[(4.65,88.6206)],'diameter':.5}]:m.validate(q)
for q in [{'type':'line','net':'MIC_DOUT','layers':[1],'points':[a.pad('U1',6),(4.65,87.3506)],'width':.16},{'type':'via','net':'MIC_DOUT','layers':[1,2],'points':[(4.65,87.3506)],'diameter':.5}]:m.validate(q)
for n,ref,pin,s,t in [('I2S_BCLK','U1',4,'U3',4),('I2S_BCLK','U1',4,'U4',16),('I2S_WS','U1',5,'U3',1),('MIC_DOUT','U1',6,'U3',6),('MIC_DOUT','U3',6,'R3',1)]:a.route(n,a.pad(ref,pin),a.pad(s,t),1,1)
b=next(b for h,b in m.rows if h.get('id')=='2956caa9b19cb0c7');a.route('CHG_INT',(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254),b['layerId'],b['layerId'])
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-dual-escape-joint','E24-BCLK-local-geometry',rm)
