from pathlib import Path
import json,sys,copy
C=Path('/tmp/pack-v03-e20-cache');ref=sys.argv[1];plan=json.loads((C/'E20-instance-binding-plan.json').read_text())[ref];docs=json.loads((C/'E20-main-embedded-library.json').read_text());private=docs[plan['privateFootprint']];base=docs[plan['baseFootprint']];basepad={b['num']:h['id']for h,b in base if h['type']=='PAD'};ids={h['id']:basepad[b['num']]for h,b in private if h['type']=='PAD'};used=set(ids.values());n=500
geomtypes={'PAD','POLY','FILL','ATTR','LINE','ARC','REGION','STRING','IMAGE','DIMENSION','VIA'}
for h,b in private:
 if h['type']in geomtypes and h['type']!='PAD':
  new=h['id']
  if new in used:
   while 'e'+str(n)in used:n+=1
   new='e'+str(n);n+=1
  ids[h['id']]=new;used.add(new)
def replace(v):
 if isinstance(v,str):return ids.get(v,v)
 if isinstance(v,list):return[replace(x)for x in v]
 if isinstance(v,dict):return{ids.get(k,k):replace(x)for k,x in v.items()}
 return v
geometry=[]
for h,b in private:
 if h['type']not in geomtypes:continue
 hh=copy.deepcopy(h);hh['id']=ids[h['id']];geometry.append([hh,replace(b)])
plan['instance']='fee77b071a08564b_'+plan['componentId'];plan['geometry']=geometry;plan['geometryTypes']=list(geomtypes);plan['ref']=ref
(C/f'E20-{ref}-instance-geometry-plan.json').write_text(json.dumps(plan,indent=2))
s="""const identity=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(identity.parentProjectUuid!=='bc7a57808c7f42a395cfb9b79722e494'||identity.uuid!=='fee77b071a08564b')throw Error('wrong main');const plan=PLAN;const c=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.get(plan.componentId)));if(c.footprint.uuid!==plan.instance)throw Error('native GUI instance missing '+JSON.stringify(c.footprint));const before=await eda.lib_Footprint.getDocumentSource(plan.instance,identity.parentProjectUuid);const rows=before.split('\\n').filter(Boolean).map(l=>{const i=l.indexOf('||');return[JSON.parse(l.slice(0,i)),JSON.parse(l.slice(i+2).replace(/\\|$/,''))]});const meta=rows.find(([h])=>h.type==='META')[1];if(meta.source!==plan.baseFootprint+'|'+identity.parentProjectUuid)throw Error('wrong native provenance '+meta.source);const revised=rows.filter(([h])=>!plan.geometryTypes.includes(h.type));for(const[h,b]of revised){if(h.type==='ELE_PLACEHOLDER')b.max=1000;h.ticket=Date.now();}for(const[h,b]of plan.geometry){h.ticket=Date.now();revised.push([h,b]);}const wanted=revised.map(([h,b])=>JSON.stringify(h)+'||'+JSON.stringify(b)).join('|\\n');const updated=await eda.lib_Footprint.updateDocumentSource(plan.instance,identity.parentProjectUuid,wanted);if(!updated)throw Error('update rejected');await eda.pcb_Document.save();return{identity,ref:plan.ref,instance:plan.instance,baseFootprint:plan.baseFootprint,before,wanted,updated,after:await eda.lib_Footprint.getDocumentSource(plan.instance,identity.parentProjectUuid),source:await eda.sys_FileManager.getDocumentSource()};""".replace('PLAN',json.dumps(plan,separators=(',',':')))
assert len(s.encode())<59000;(C/f'E20-{ref}-instance-geometry.js').write_text(s);print(ref,'script bytes',len(s.encode()))
