from pathlib import Path
import json,uuid,copy
C=Path('/tmp/pack-v03-e20-cache');s=json.loads((C/'E20-U10-cache-repair.json').read_text())['result']['source'];r={}
for l in s.splitlines():
 h,b=l.split('||',1);h=json.loads(h);r[h.get('id','')]=[h,json.loads(b.rstrip('|'))]
changes=[]
def poly(ids,pts):
 old=[r[i]for i in ids];template=old[0][1]
 for j in range(max(len(ids),len(pts)-1)):
  a=old[j]if j<len(old)else None
  if j<len(pts)-1:
   b=copy.deepcopy(template);b.update(zip(['startX','startY','endX','endY'],[v/.0254 for p in pts[j:j+2]for v in p]));h=copy.deepcopy(a[0])if a else {'type':'LINE','id':uuid.uuid4().hex[:16],'ticket':0}
  else:b=None;h=None
  changes.append({'id':a[0]['id']if a else None,'old':a[1]if a else None,'new':b,'newHeader':h})
poly(['2bc66215903aa9f3','63fb74b5078a3ef2','012719a990ff4b0c','4f130c9c9ef2c69c','c9d272ab567cf4ba','12b01182d704727c','68a617962552f1a4'],[(13.0505,11.1481),(13.0505,12.5505),(14,13.5)])
poly(['e134c66e6a84d1a2','52e2dbba3d33a683','c70b5c56e26dc3aa'],[(14,13.5),(13.7505,13.5),(1.67,25.5805)])
poly(['16abad55e0fa672b'],[(14.9504,11.1481),(14.9504,11.9496),(14.3,12.6)])
poly(['8a4b25d47fb9433a','a723fa0835a5cae6','9b9ed635c4b14735'],[(14.3,12.6),(14.1,12.8),(13.8,12.8),(1.21,25.39)])
for i,xy in [('7a69d22a8a75327f',(14,13.5)),('2213a0678c5d22f2',(14.3,12.6))]:
 h,b=r[i];new=copy.deepcopy(b);new.update(centerX=xy[0]/.0254,centerY=xy[1]/.0254);changes.append({'id':i,'old':b,'new':new,'newHeader':h})
(C/'E20-USB-output-plan.json').write_text(json.dumps(changes,indent=2))
code="""const identity=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(identity.parentProjectUuid!=='bc7a57808c7f42a395cfb9b79722e494'||identity.uuid!=='fee77b071a08564b')throw Error('wrong doc');const changes=CHANGES;let rows=(await eda.sys_FileManager.getDocumentSource()).split('\\n').filter(Boolean).map(l=>{let i=l.indexOf('||');return[JSON.parse(l.slice(0,i)),JSON.parse(l.slice(i+2).replace(/\\|$/,''))]});for(const c of changes){let hit=rows.filter(([h,b])=>h.id===c.id);if(c.id&&(hit.length!==1||JSON.stringify(hit[0][1])!==JSON.stringify(c.old)))throw Error('guard '+c.id);if(c.id)rows=rows.filter(x=>x!==hit[0]);if(c.new){c.newHeader.ticket=Date.now();rows.push([c.newHeader,c.new]);}}await eda.sys_FileManager.setDocumentSource(rows.map(([h,b])=>JSON.stringify(h)+'||'+JSON.stringify(b)).join('|\\n'));for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();await eda.pcb_Document.save();return{identity,drc:await eda.pcb_Drc.check(true,false,true),source:await eda.sys_FileManager.getDocumentSource()};""".replace('CHANGES',json.dumps(changes,separators=(',',':')))
(C/'E20-USB-output-fix.js').write_text(code)
