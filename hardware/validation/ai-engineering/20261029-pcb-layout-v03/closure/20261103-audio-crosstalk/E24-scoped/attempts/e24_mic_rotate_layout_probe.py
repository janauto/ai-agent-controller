import native_route_model as m,json,copy
from shapely.geometry import Point
name='E24-amp-improved-geometry';m.load(name);a=m.a;r={'result':copy.deepcopy(m.r)};oldrows=copy.deepcopy(m.rows);hx,hy=4.71032332/.0254,68.50001286/.0254
poses={'U3':None,'C3':(7.45,66.3),'R3':(9.8,69.5)};component={}
for ref,pos in poses.items():
 ps=r['result']['pins'][ref];id=ps[0]['parentComponentPrimitiveId'];h,b=next((h,b)for h,b in oldrows if h.get('id')==id);ox,oy=b['x'],b['y'];nx,ny=(2*hx-ox,2*hy-oy)if ref=='U3'else(pos[0]/.0254,pos[1]/.0254);component[id]=(nx,ny,180 if ref=='U3'else b['angle'])
 for p in ps:
  if ref=='U3':
   p['x'],p['y']=2*hx-p['x'],2*hy-p['y'];p['rotation']=(p['rotation']+180)%360
   if p['pad'][0]=='POLYGON':
    k=0
    for i,v in enumerate(p['pad'][1]):
     if isinstance(v,(int,float)):p['pad'][1][i]=2*(hx if k%2==0 else hy)-v;k+=1
  else:p['x']+=nx-ox;p['y']+=ny-oy
rows=[];rm={}
for h,b in oldrows:
 if h.get('id')in component:b['x'],b['y'],b['angle']=component[h['id']]
 rows.append(json.dumps(h)+'||'+json.dumps(b))
 if h['type']not in ['LINE','VIA']:continue
 n=b['netName'];pts=[(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]if h['type']=='LINE'else[(b['centerX']*.0254,b['centerY']*.0254)]
 if n=='MIC_DOUT' or(n in ['I2S_BCLK','I2S_WS']and min(y for x,y in pts)>65 and max(x for x,y in pts)<11)or(n=='3V3'and b.get('layerId')==1 and all(2<x<5.5 and 68<y<73 for x,y in pts)):
  rm[h['id']]={'type':h['type'],'net':n,'reason':'hypothetical U3 rotate around unchanged acoustic port; C3 R3 relocate'}
r['result']['source']='|\n'.join(rows)+'|\n';r['result']['hypothesis_only']=True;(m.C/'E24-mic-rotate-simulated.json').write_text(json.dumps(r));m.load('E24-mic-rotate-simulated',rm)
hits=[]
for n,ll,g,id in m.pads:
 if not id.startswith(('U3.','C3.','R3.')):continue
 hits.extend({'pad':id,'obstacle':jd,'net':nn,'gap_mm':g.distance(gg)}for nn,ls,gg,jd in m.obs if n!=nn and ll&ls and g.distance(gg)<.152)
print(json.dumps({'hypothetical_component_poses_mils':component,'pad_conflicts':hits,'initial_removed_count':len(rm)},indent=2));(m.C/'E24-mic-rotate-layout-check.json').write_text(json.dumps({'component_poses_mils':component,'pad_conflicts':hits,'remove':rm,'native_applied':False},indent=2))
