import native_route_model as m,json
p=json.loads((m.C/'E24-neck-cut-diagnostic-plan.json').read_text());m.load('E24-BCLK-local-geometry',p['remove']);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
# Route clock first to avoid stranding the U3 clock exit.
lookup={h.get('id'):b for h,b in m.rows}
# Protect the shortest clock corridor first; reconnect every removed net.
for n,ref,pin,s,t in [('I2S_BCLK','U1',4,'U3',4),('I2S_BCLK','U1',4,'U4',16),('I2S_WS','U1',5,'U3',1),('MIC_DOUT','U1',6,'U3',6)]:a.route(n,a.pad(ref,pin),a.pad(s,t),1,1)
b=lookup['2956caa9b19cb0c7'];a.route('CHG_INT',(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254),b['layerId'],b['layerId'])
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-neck-clock-first','E24-BCLK-local-geometry',p['remove'])
