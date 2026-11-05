from pathlib import Path
import json,socket
ROOT=Path(__file__).resolve().parents[1]
def execute(code):
 s=socket.socket(socket.AF_UNIX);s.settimeout(45);s.connect(str(Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());r=json.loads(s.makefile().readline());s.close();return r
candidates={}
for name in ['part-search.json','parts-extra.json']:
 for items in json.loads((ROOT/'snapshots'/name).read_text())['result'].values():
  for d in items:candidates[d['supplierId']]=d
specs=[('F1','C84140',100,1550),('D1','C1977665',300,1550),('U9','C7519',600,1650),('U8','C28060',1200,1750),('L1','C122469',1500,1660),('R9','C22775',1000,1950),('C17','C77074',1000,1610),('C18','C77074',1460,1850),('C19','C77074',1460,1950)]
for ref,c,x,y in specs:
 dev=candidates[c]
 code="""const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(doc?.uuid!=='8c7883d2e7a5118d'||doc?.parentProjectUuid!=='da0f3deddf6b4ffa81a00b0b085918dd')throw Error('wrong document');const spec=SPEC;const all=await eda.sch_PrimitiveComponent.getAll();let comp=all.find(c=>c.getState_Designator()===spec.ref);if(comp) return {existing:true,ref:spec.ref,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(comp.getState_PrimitiveId())};comp=await eda.sch_PrimitiveComponent.create(spec.dev,spec.x,spec.y,undefined,0,false,true,true);if(!comp)throw Error('create failed');await eda.sch_PrimitiveComponent.modify(comp.getState_PrimitiveId(),{designator:spec.ref});return {ref:spec.ref,id:comp.getState_PrimitiveId(),pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(comp.getState_PrimitiveId()),saved:await eda.sch_Document.save()};""".replace('SPEC',json.dumps({'ref':ref,'dev':dev,'x':x,'y':y},ensure_ascii=False))
 r=execute(code);(ROOT/'snapshots'/f'place-{ref}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(ref,r.get('type'),r.get('error',''),flush=True)
 if r.get('type')!='result':raise SystemExit(1)
