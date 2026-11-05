from pathlib import Path
import json,socket
ROOT=Path(__file__).resolve().parents[1]
def execute(code):
 s=socket.socket(socket.AF_UNIX);s.settimeout(45);s.connect(str(Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());r=json.loads(s.makefile().readline());s.close();return r
candidates={}
for name in ['part-search.json','parts-extra.json']:
 for items in json.loads((ROOT/'snapshots'/name).read_text())['result'].values():
  for d in items:candidates[d['supplierId']]=d
g=json.loads((ROOT/'snapshots/geometry-before.json').read_text())['result']['components']
candidates['C_BYPASS']=json.loads((ROOT/'snapshots/search-cap.json').read_text())['result'][0]
specs=[('C20','C_BYPASS',1000,2070),('SW1','C115351',2450,1100),('SW2','C115351',2800,1100),('SW3','C202424',2450,1350),('SW4','C202424',2800,1350),('SW5','C115351',700,1550),('SW6','C115351',250,920),('SW7','C115351',600,920),('R10','C25804',2450,1000),('R11','C25804',2800,1000),('R12','C25804',2450,1250),('R13','C25804',2800,1250),('R14','C25804',250,820)]
for ref,c,x,y in specs:
 dev=candidates[c]
 code="""const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(doc?.uuid!=='8c7883d2e7a5118d'||doc?.parentProjectUuid!=='da0f3deddf6b4ffa81a00b0b085918dd')throw Error('wrong document');const spec=SPEC;const all=await eda.sch_PrimitiveComponent.getAll();let comp=all.find(c=>c.getState_Designator()===spec.ref);if(comp) return {existing:true,ref:spec.ref,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(comp.getState_PrimitiveId())};comp=await eda.sch_PrimitiveComponent.create(spec.dev,spec.x,spec.y,undefined,0,false,true,true);if(!comp)throw Error('create failed');await eda.sch_PrimitiveComponent.modify(comp.getState_PrimitiveId(),{designator:spec.ref});return {ref:spec.ref,id:comp.getState_PrimitiveId(),pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(comp.getState_PrimitiveId()),saved:await eda.sch_Document.save()};""".replace('SPEC',json.dumps({'ref':ref,'dev':dev,'x':x,'y':y},ensure_ascii=False))
 r=execute(code);(ROOT/'snapshots'/f'place-{ref}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(ref,r.get('type'),r.get('error',''),flush=True)
 if r.get('type')!='result':raise SystemExit(1)
