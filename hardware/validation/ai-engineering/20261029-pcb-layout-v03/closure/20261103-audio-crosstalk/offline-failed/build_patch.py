from pathlib import Path
import json,uuid,copy
C=Path('/tmp/pack-v03-e21-cache')
def parse(s):return {h.get('id',''):[h,b]for h,b in (list(map(json.loads,l.split('||',1)))for l in s.split('|\n')if l.strip())}
def script(name,changes):
 code="""const identity=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(identity.parentProjectUuid!=='4300396265414fefbdf471330479f17a'||identity.uuid!=='fee77b071a08564b')throw Error('wrong doc');const changes=CHANGES;let rows=(await eda.sys_FileManager.getDocumentSource()).split('\\n').filter(Boolean).map(l=>{let i=l.indexOf('||');return[JSON.parse(l.slice(0,i)),JSON.parse(l.slice(i+2).replace(/\\|$/,''))]});for(const c of changes){let hit=rows.filter(([h,b])=>h.id===c.id);if(c.id&&(hit.length!==1||JSON.stringify(hit[0][1])!==JSON.stringify(c.old)))throw Error('guard '+c.id);if(c.id)rows=rows.filter(x=>x!==hit[0]);if(c.new){c.newHeader.ticket=Date.now();rows.push([c.newHeader,c.new]);}}await eda.sys_FileManager.setDocumentSource(rows.map(([h,b])=>JSON.stringify(h)+'||'+JSON.stringify(b)).join('|\\n'));for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();await eda.pcb_Document.save();return{identity,drc:await eda.pcb_Drc.check(true,false,true),source:await eda.sys_FileManager.getDocumentSource()};""".replace('CHANGES',json.dumps(changes,separators=(',',':')))
 (C/(name+'.js')).write_text(code);(C/(name+'-plan.json')).write_text(json.dumps(changes,indent=2))
def change(h,b,nb):return {'id':h['id'],'old':b,'new':nb,'newHeader':h}
if __name__=='__main__':
 rows=parse(json.loads((C/'E21-clone-baseline.json').read_text())['result']['source']);changes=[]
 for h,b in rows.values():
  if h['type']=='COMPONENT'and h['id']=='8c600f27bed9abfb':
   assert b['attrs']['Manufacturer Part']=="b't";nb=copy.deepcopy(b);del nb['attrs']['Manufacturer Part'];changes.append(change(h,b,nb))
  if h['type']=='ATTR'and b.get('parentId')=='8c600f27bed9abfb'and b.get('key')=='Manufacturer Part':
   assert b['value']=="b't";changes.append(change(h,b,None))
 assert len(changes)==2;script('E21-MPN-repair',changes)
