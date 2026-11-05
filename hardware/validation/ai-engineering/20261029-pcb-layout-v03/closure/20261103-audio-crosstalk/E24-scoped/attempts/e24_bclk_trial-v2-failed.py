import native_route_model as m,json
m.load('E24-baseline-readback');a=m.a;assert m.r['drc']==[]
rm={h['id']:{'type':h['type'],'net':'I2S_BCLK','reason':'single-net clock/USB separation experiment'}for h,b in m.rows if h['type']in('LINE','VIA')and b['netName']=='I2S_BCLK'}
m.load('E24-baseline-readback',rm)
# Across-face projection buffer; an engineering target, native rules unchanged.
for n,ll,g,id in m.obs:
 if n in ['USB_D_PLUS','USB_D_MINUS']:a.special.append(({1,2},g.buffer(.508)))
for q in [
 {'type':'line','net':'I2S_BCLK','layers':[1],'points':[a.pad('U1',4),(5.3,89.8906),(5.6,89.5906),(5.6,78.8)],'width':.16},
 {'type':'via','net':'I2S_BCLK','layers':[1,2],'points':[(5.6,78.8)],'diameter':.5},
 {'type':'line','net':'I2S_BCLK','layers':[2],'points':[(5.6,78.8),(8.5,75.9),(8.5,74.0)],'width':.16},
 {'type':'via','net':'I2S_BCLK','layers':[1,2],'points':[(8.5,74.0)],'diameter':.5},
 {'type':'line','net':'I2S_BCLK','layers':[1],'points':[a.pad('U3',4),(3.4,70.6)],'width':.16},
 {'type':'via','net':'I2S_BCLK','layers':[1,2],'points':[(3.4,70.6)],'diameter':.5}]:
 print('preset',q,flush=True);m.validate(q)
print('presets valid; only BCLK old copper removed',len(rm),flush=True)
for label,start,end,sl,el in [('main-to-mic',(8.5,74),(3.4,70.6),1,2),('mic-to-amp',(3.4,70.6),a.pad('U4',16),2,1)]:
 try:a.route('I2S_BCLK',start,end,sl,el)
 except RuntimeError as ex:print(label,str(ex),flush=True)
m.write_plan('E24-BCLK-trial','E24-baseline-readback',rm)
