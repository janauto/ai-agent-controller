from pathlib import Path
import json,runpy,sys
M=runpy.run_path(str(Path(__file__).with_name('connect-module.py')));R=M['ROOT'];plan=json.loads((R/'snapshots/module-layout-plan.json').read_text());expected=json.loads((R/'snapshots/02-nc-fixed.json').read_text())['result']['netlist'];expected={c['props']['Designator']:{n:p['net']for n,p in c['pinInfoMap'].items()}for c in expected['components'].values()}
guard="const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d')throw Error('wrong document');"
if '--clear' in sys.argv:
 code=guard+"const ws=await eda.sch_PrimitiveWire.getAll();const cs=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAll()));const ps=cs.filter(c=>['netport','netflag'].includes(c.componentType));await eda.sch_PrimitiveWire.delete(ws.map(w=>w.getState_PrimitiveId()));await eda.sch_PrimitiveComponent.delete(ps.map(p=>p.primitiveId));return{wires:ws.length,ports:ps.length,saved:await eda.sch_Document.save()};"
 r=M['execute'](code);(R/'snapshots/rebuild-clear.json').write_text(json.dumps(r));print(r,flush=True)
 if r.get('type')!='result':raise SystemExit(1)
for q in plan:
 code=guard+'const q='+json.dumps(q)+";const c=await eda.sch_PrimitiveComponent.get(q.id);await c.toSync().setState_X(q.x).setState_Y(q.y).done();for(const p of q.nc)await eda.sch_PrimitivePin.modify(p.id,{x:p.x,y:p.y,noConnected:true});return{saved:await eda.sch_Document.save()};"
 r=M['execute'](code)
 if r.get('type')!='result':print(q['ref'],r);raise SystemExit(1)
print('positions complete',flush=True)
# Obtain fresh pin coordinates only AFTER all component positions settle; no wire dragging.
for q in plan:
 spec={k:v for k,v in expected[q['ref']].items()if v};code=guard+'const ref='+json.dumps(q['ref'])+';const spec='+json.dumps(spec)+";const c=(await eda.sch_PrimitiveComponent.getAll()).find(c=>c.getState_Designator()===ref);const ps=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());const ws=JSON.parse(JSON.stringify(await eda.sch_PrimitiveWire.getAll()));for(const p of ps){const net=spec[p.pinNumber];if(!net)continue;const v={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[p.rotation];const x=p.x+40*v[0],y=p.y+40*v[1];if(ws.some(w=>JSON.stringify(w.line)===JSON.stringify([p.x,p.y,x,y])))continue;await eda.sch_PrimitiveWire.create([p.x,p.y,x,y],net);await eda.sch_PrimitiveComponent.createNetPort('BI',net,x,y,p.rotation,false);}return{ref,pins:ps.length,saved:await eda.sch_Document.save()};"
 r=M['execute'](code);(R/'snapshots'/f'rebuilt-{q["ref"]}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(q['ref'],r.get('type'),r.get('error',''),flush=True)
 if r.get('type')!='result':raise SystemExit(1)
