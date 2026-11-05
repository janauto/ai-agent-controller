import native_route_model as m,json
m.load('E24-R16-gap-geometry');a=m.a
regions=[((8.7,9.6),(68.0,68.9)),((10.1,10.8),(67.9,68.5)),((17.5,17.6),(46.0,46.6))];rm={};new=[]
for h,b in m.rows:
 if h['type']!='LINE' or b.get('netName')!='GND':continue
 pts=[(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]
 if any(all(xx[0]<=x<=xx[1]and yy[0]<=y<=yy[1]for x,y in pts)for xx,yy in regions):
  rm[h['id']]={'type':'LINE','net':'GND','reason':'evaluate 0.5mm ground bridge'};new.append({'type':'line','net':'GND','layers':[b['layerId']],'points':pts,'width':.5})
print('selected',rm);m.load('E24-R16-gap-geometry',rm)
for q in new:
 try:m.validate(q);print('pass',q)
 except Exception as e:print('fail',q,e)
m.write_plan('E24-ground-widen-PARTIAL-diagnostic','E24-R16-gap-geometry',rm)
