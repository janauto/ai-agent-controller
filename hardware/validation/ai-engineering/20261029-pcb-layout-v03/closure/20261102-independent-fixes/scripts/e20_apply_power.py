from pathlib import Path
import json,copy,uuid
C=Path('/tmp/pack-v03-e20-cache');res=json.loads((C/'E20-main-reopened-read.json').read_text())['result'];rows={}
for l in res['source'].splitlines():h,b=l.split('||',1);h=json.loads(h);rows[h.get('id','')]=[h,json.loads(b.rstrip('|'))]
plan=json.loads((C/'E20-VBUS-ground-plan.json').read_text());changes=[];old=['4128982451431a2b','76c3ddb49493e3d6','d53004ed073c7767','1d0e2ae3fb9b9ebb'];line=copy.deepcopy(rows[old[0]][1])
for i in old:changes.append(dict(id=i,old=rows[i][1],new=None,newHeader=None))
for route in plan['routes']:
 for a,b in zip(route['points'],route['points'][1:]):
  v=copy.deepcopy(line);v.update(layerId=route['layer'],startX=a[0]/.0254,startY=a[1]/.0254,endX=b[0]/.0254,endY=b[1]/.0254,width=.4/.0254);changes.append(dict(id=None,old=None,new=v,newHeader=dict(type='LINE',id=uuid.uuid4().hex[:16],ticket=0)))
for move in plan['ground_moves']:
 i=move['id'];h,b=rows[i];v=copy.deepcopy(b);v.update(centerX=move['to'][0]/.0254,centerY=move['to'][1]/.0254);changes.append(dict(id=i,old=b,new=v,newHeader=h))
template=rows['57560792f11c9222'][1];print('via template',template)
for net,points in [('VBUS_FUSED',plan['vias']),('GND',plan['extra_ground'])]:
 for xy in points:
  v=copy.deepcopy(template);v.update(netName=net,centerX=xy[0]/.0254,centerY=xy[1]/.0254,viaDiameter=.6/.0254,holeDiameter=.3/.0254);changes.append(dict(id=None,old=None,new=v,newHeader=dict(type='VIA',id=uuid.uuid4().hex[:16],ticket=0)))
(C/'E20-VBUS-source-changes.json').write_text(json.dumps(changes,indent=2))
s=(C/'E20-USB-followup4-fix.js').read_text();a=s.index('const changes=');b=s.index(';let rows=',a);s=s[:a]+'const changes='+json.dumps(changes,separators=(',',':'))+s[b:];(C/'E20-VBUS-main-fix.js').write_text(s);print('changes',len(changes),'script bytes',len(s))
