from pathlib import Path
import json
C=Path('/tmp/pack-v03-e20-cache')
def rows(name):
 s=json.loads((C/(name+'.json')).read_text())['result']['source'];out={}
 for l in s.splitlines():
  h,b=l.split('||',1);h=json.loads(h);out[(h['type'],h.get('id',''))]=[h,json.loads(b.rstrip('|'))]
 return out
b=rows('E20-baseline-document');e=rows('E20-cache-E17-libraries');ids=['a4b9224601fe291c','aea4981e45ab5dfc'];changes=[]
for k,(h,v)in b.items():
 if h['type']=='COMPONENT' and h['id']==ids[1]:
  print('componentDiff',[(f,v.get(f),e[k][1].get(f))for f in v.keys()|e[k][1].keys()if v.get(f)!=e[k][1].get(f)]);changes.append({'key':list(k),'old':v,'new':e[k][1]})
 elif h['type']=='ATTR' and v.get('parentId')in ids and v['key']in ['Footprint','3D Model Transform']:
  if v!=e[k][1]:changes.append({'key':list(k),'old':v,'new':e[k][1]})
 elif h['type']=='PAD_NET' and ids[1]in str(h['id']):
  # PAD_NET row ids may be JSON strings; match candidate using pin number
  kk=json.loads(h['id']);cand=[(ek,ev)for ek,ev in e.items()if ek[0]=='PAD_NET' and ids[1]in str(ek[1]) and json.loads(ek[1])[2]==kk[2]]
  assert len(cand)==1;candk,candv=cand[0];changes.append({'key':list(k),'old':v,'new':candv[1],'newHeader':candv[0]})
for i in ['9315bd3cc3d5b11a','c08d3ffffa6b4fcd','707d82a756d2c912','ab9ae833647b0765','bda4b89107e83b11','4aadaf05c732921b']:
 k=('LINE',i);changes.append({'key':list(k),'old':b[k][1],'new':e.get(k,[None,None])[1]})
(C/'E20-U6U10-patch.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2));print('patch',[(c['key'],c.get('newHeader'))for c in changes])
js="""const identity=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(identity.parentProjectUuid!=='bc7a57808c7f42a395cfb9b79722e494'||identity.uuid!=='fee77b071a08564b')throw Error('wrong doc');const changes=CHANGES;const source=await eda.sys_FileManager.getDocumentSource();let rows=source.split('\\n').filter(Boolean).map(l=>{const i=l.indexOf('||');return [JSON.parse(l.slice(0,i)),JSON.parse(l.slice(i+2).replace(/\\|$/,''))]});for(const c of changes){const matches=rows.filter(([h,b])=>h.type===c.key[0]&&(h.id||'')===c.key[1]);if(matches.length!==1||JSON.stringify(matches[0][1])!==JSON.stringify(c.old))throw Error('guard '+JSON.stringify(c.key));const row=matches[0];if(c.new===null){rows=rows.filter(x=>x!==row)}else{row[1]=c.new;if(c.newHeader)row[0]=c.newHeader;row[0].ticket=Date.now();}}const changed=await eda.sys_FileManager.setDocumentSource(rows.map(([h,b])=>JSON.stringify(h)+'||'+JSON.stringify(b)).join('|\\n'));if(changed===false)throw Error('write false');for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();await eda.pcb_Document.save();return {identity,changed,drc:await eda.pcb_Drc.check(true,false,true),source:await eda.sys_FileManager.getDocumentSource(),pinsU6:await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId('a4b9224601fe291c'),pinsU10:await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId('aea4981e45ab5dfc')};""".replace('CHANGES',json.dumps(changes,ensure_ascii=False,separators=(',',':')))
(C/'E20-apply-U6U10.js').write_text(js)
(C/'E20-open-isolated-main.js').write_text("const p=await eda.dmt_Project.getCurrentProjectInfo();if(p.uuid!=='bc7a57808c7f42a395cfb9b79722e494')throw Error('wrong project');await eda.dmt_EditorControl.openDocument('fee77b071a08564b');return await eda.dmt_SelectControl.getCurrentDocumentInfo();")
