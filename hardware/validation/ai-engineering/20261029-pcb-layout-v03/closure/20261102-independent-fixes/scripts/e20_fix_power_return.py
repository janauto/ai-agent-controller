import json,uuid,copy
from pathlib import Path
C=Path('/tmp/pack-v03-e20-cache');r=json.loads((C/'E20-VBUS-independent-check.json').read_text())['result'];rows={}
for l in r['source'].splitlines():h,b=l.split('||',1);h=json.loads(h);rows[h.get('id','')]=[h,json.loads(b.rstrip('|'))]
i='8c7146f1dc26c052';changes=[dict(id=i,old=rows[i][1],new=None,newHeader=None)];v=copy.deepcopy(rows['f41aea9e7837d61f'][1]);v.update(startX=4.5/.0254,startY=58.7/.0254,endX=4.5/.0254,endY=55.8/.0254,width=.4/.0254);changes.append(dict(id=None,old=None,new=v,newHeader=dict(type='LINE',ticket=0,id=uuid.uuid4().hex[:16])))
s=(C/'E20-USB-followup4-fix.js').read_text();a=s.index('const changes=');b=s.index(';let rows=',a);s=s[:a]+'const changes='+json.dumps(changes,separators=(',',':'))+s[b:];(C/'E20-VBUS-return-fix.js').write_text(s)
