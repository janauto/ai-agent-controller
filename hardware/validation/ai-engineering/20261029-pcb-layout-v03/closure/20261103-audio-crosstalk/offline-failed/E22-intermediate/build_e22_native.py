from pathlib import Path
import json,hashlib,uuid
from shapely.geometry import LineString,Point
from shapely.ops import unary_union
C=Path('/tmp/pack-v03-e21-cache');r=json.loads((C/'E22-open.json').read_text())['result'];rows=[list(map(json.loads,l.split('||',1)))for l in r['source'].split('|\n')if l.strip()]
nets=['I2S_BCLK','I2S_WS','MIC_DOUT','SPK_DIN','CHG_INT','AMP_EN','USB_VBUS_PRESENT','I2C_SDA']
selected=sorted([[h['id'],b]for h,b in rows if h['type']in ['LINE','VIA']and b.get('netName')in nets],key=lambda r:r[0]);sha=hashlib.sha256(json.dumps(selected,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
usb=[]
for h,b in rows:
 if not b.get('netName','').startswith('USB_D'):continue
 if h['type']=='LINE':usb.append(LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2+.508))
 if h['type']=='VIA':usb.append(Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2+.508))
g=unary_union(usb).simplify(.01);gs=list(g.geoms)if hasattr(g,'geoms')else[g];regions=[]
for poly in gs:
 coords=[(round(x/.0254,4),round(y/.0254,4))for x,y in poly.exterior.coords];p=[*coords[0],'L',*[v for xy in coords[1:]for v in xy]]
 regions.append([{'type':'REGION','ticket':999999,'id':uuid.uuid4().hex[:16]},{'partitionId':'','groupId':0,'layerId':12,'width':.2,'prohibitType':['TRACK'],'path':[p],'locked':True,'name':'E22_TEMP_USB_ROUTING_GUIDE','regionType':'PROHIBIT'}])
code="""const id=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(id.parentProjectUuid!=='375bb4bec66f4b64846bc12e73fca996'||id.uuid!=='fee77b071a08564b')throw Error('wrong doc');const nets=NETS;let rows=(await eda.sys_FileManager.getDocumentSource()).split('\\n').filter(Boolean).map(l=>{let i=l.indexOf('||');return[JSON.parse(l.slice(0,i)),JSON.parse(l.slice(i+2).replace(/\\|$/,''))]});const selected=rows.filter(([h,b])=>['LINE','VIA'].includes(h.type)&&nets.includes(b.netName)).map(([h,b])=>[h.id,b]).sort((a,b)=>a[0]<b[0]?-1:1);const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(selected)))),b=>b.toString(16).padStart(2,'0')).join('');if(hash!=='HASH')throw Error('geometry changed '+hash);rows=rows.filter(([h,b])=>!(['LINE','VIA'].includes(h.type)&&nets.includes(b.netName)));const guides=GUIDES;rows.push(...guides);await eda.sys_FileManager.setDocumentSource(rows.map(([h,b])=>JSON.stringify(h)+'||'+JSON.stringify(b)).join('|\\n'));await eda.pcb_Document.save();return{id,removed:selected.length,guideIds:guides.map(x=>x[0].id),source:await eda.sys_FileManager.getDocumentSource(),drc:await eda.pcb_Drc.check(true,false,true)};""".replace('NETS',json.dumps(nets)).replace('HASH',sha).replace('GUIDES',json.dumps(regions,separators=(',',':')))
(C/'E22-stage-routing.js').write_text(code);(C/'E22-stage-plan.json').write_text(json.dumps({'nets':nets,'removed_ids':[x[0]for x in selected],'guides':regions,'guard_sha256':sha},indent=2));print(len(selected),len(regions),len(code))
