from pathlib import Path
import json,sys,hashlib,uuid,zlib,base64,math
C=Path('/tmp/pack-v03-e21-cache');name=sys.argv[1];plan=json.loads((C/(name+'-plan.json')).read_text());r=json.loads((C/plan['source']).read_text())['result'];source=r['source'];rows=[tuple(map(json.loads,s.split('|\n')[0].split('||',1)))for s in source.split('|\n')if s.strip()];sha=hashlib.sha256('|\n'.join(s for s in source.split('|\n')if s.strip()and json.loads(s.split('||')[0])['type']!='DOCHEAD').encode()).hexdigest();ticket=max(h.get('ticket',0)for h,b in rows);adds=[];prefix=uuid.uuid4().hex[:8]
for q in plan['routes']:
 assert q['net'] and set(q['layers'])<={1,2}
 if q['type']=='line':
  for aa,bb in zip(q['points'],q['points'][1:]):
   if math.dist(aa,bb)<1e-6:continue
   body={'partitionId':'','groupId':0,'netName':q['net'],'layerId':q['layers'][0],'startX':aa[0]/.0254,'startY':aa[1]/.0254,'endX':bb[0]/.0254,'endY':bb[1]/.0254,'width':q['width']/.0254,'locked':False,'zIndex':-1};ticket+=1;body={k:round(v,4)if k in ['startX','startY','endX','endY','width']else v for k,v in body.items()};adds.append([{'type':'LINE','ticket':ticket,'id':prefix+format(ticket,'08x')},body])
 else:
  pp=q['points'][0];body={'partitionId':'','groupId':0,'netName':q['net'],'ruleName':'','centerX':pp[0]/.0254,'centerY':pp[1]/.0254,'holeDiameter':.3/.0254,'viaDiameter':q.get('diameter',.5)/.0254,'viaType':'NORMAL','topSolderExpansion':-1000,'bottomSolderExpansion':-1000,'locked':False,'unusedInnerLayers':[],'propagationDelay':0};ticket+=1;body={k:round(v,4)if k in ['centerX','centerY','holeDiameter','viaDiameter']else v for k,v in body.items()};adds.append([{'type':'VIA','ticket':ticket,'id':prefix+format(ticket,'08x')},body])
remove=list(plan['remove']);orig={h.get('id'):(h,b)for h,b in rows};assert all(k in orig and orig[k][0]['type']in['LINE','VIA']for k in remove)
(C/(name+'-additions.json')).write_text(json.dumps(adds,ensure_ascii=False,indent=2));packed=base64.b64encode(zlib.compress(json.dumps(adds,separators=(',',':')).encode())).decode()
code="const id=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(id?.parentProjectUuid!=='6f9c0ddc95f84532bd1c097ab7285e02'||id.uuid!=='fee77b071a08564b')throw Error('wrong document');const source=await eda.sys_FileManager.getDocumentSource();const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(source.split('|\\n').filter(s=>s.trim()&&JSON.parse(s.split('||')[0]).type!=='DOCHEAD').join('|\\n'))))).map(x=>x.toString(16).padStart(2,'0')).join('');"
code+=f"if(hash!=='{sha}')throw Error('source changed '+hash);const remove={json.dumps(remove)};"
code+="let rows=source.split('|\\n').filter(s=>s.trim()).map(s=>s.split('||').map(JSON.parse));if(rows.filter(([h,b])=>remove.includes(h.id)&&['LINE','VIA'].includes(h.type)).length!==remove.length)throw Error('remove mismatch');rows=rows.filter(([h,b])=>!remove.includes(h.id));"
code+="const additions=JSON.parse(await new Response(new Blob([Uint8Array.from(atob('"+packed+"'),c=>c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('deflate'))).text());rows.push(...additions);await eda.sys_FileManager.setDocumentSource(rows.map(([h,b])=>JSON.stringify(h)+'||'+JSON.stringify(b)).join('|\\n'));await eda.pcb_Document.save();return{id,source:await eda.sys_FileManager.getDocumentSource(),added:additions.length,removed:remove,release_authorized:false};"
# JS source needs literal backslash-n escape within string, not double escaped at runtime.
code=code.replace('\\\\n','\\n');(C/(name+'-apply.js')).write_text(code);print('prepared',len(adds),'additions',len(remove),'removals',len(code),'bytes; NOT EXECUTED')
