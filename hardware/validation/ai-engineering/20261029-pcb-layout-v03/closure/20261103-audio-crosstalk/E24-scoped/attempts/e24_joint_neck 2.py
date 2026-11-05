import native_route_model as m,json,sys
name='E24-BCLK-local-geometry';m.load(name);a=m.a
ws={'27499cede0af9f67','f115b075a8c0401b','f2fbc9719caf7cc9','a52ceb0fd1fdea95'}
rm={}
for h,b in m.rows:
 if h['type']not in ['LINE','VIA']:continue
 n=b['netName'];pts=[(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]if h['type']=='LINE'else[(b['centerX']*.0254,b['centerY']*.0254)]
 if h['id']in ws or (n in ['I2S_BCLK','MIC_DOUT']and max(x for x,y in pts)<10.9 and max(y for x,y in pts)>73.1):rm[h['id']]={'type':h['type'],'net':n,'reason':'repack all three audio neck routes jointly; offline'}
m.load(name,rm)
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
order=[('I2S_WS','U1',5,'U3',1),('I2S_BCLK','U1',4,'U3',4),('I2S_BCLK','U1',4,'U4',16),('MIC_DOUT','U1',6,'U3',6)]
for n,r,p,s,t in order:a.route(n,a.pad(r,p),a.pad(s,t),1,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-joint-neck','E24-BCLK-local-geometry',rm)
