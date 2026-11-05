from pathlib import Path
import runpy,json
M=runpy.run_path(str(Path(__file__).with_name('connect-module.py')));R=M['ROOT'];plan=json.loads((R/'snapshots/module-layout-plan.json').read_text());g=json.loads((R/'snapshots/geometry-connected.json').read_text())['result'];ports={c['primitiveId']:c for c in g['components']}
for q in plan:
 for p in q['ports']:
  o=ports[p['id']];p.update(net=o['net'],rotation=o['rotation'],type=o['componentType'])
 code="""const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d')throw Error('wrong');const q=SPEC;
 const component=await eda.sch_PrimitiveComponent.get(q.id);await component.toSync().setState_X(q.x).setState_Y(q.y).done();
 for(const w of q.wires)await eda.sch_PrimitiveWire.modify(w.id,{line:w.line});
 for(const p of q.ports){let cs=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAll()));if(cs.some(c=>c.primitiveId===p.id))await eda.sch_PrimitiveComponent.delete(p.id);if(!cs.some(c=>c.primitiveId!==p.id&&['netport','netflag'].includes(c.componentType)&&c.net===p.net&&c.x===p.x&&c.y===p.y)){await eda.sch_PrimitiveComponent.createNetPort('BI',p.net,p.x,p.y,p.rotation,false);}}
 for(const p of q.nc)await eda.sch_PrimitivePin.modify(p.id,{x:p.x,y:p.y,noConnected:true});return{ref:q.ref,saved:await eda.sch_Document.save()};""".replace('SPEC',json.dumps(q))
 r=M['execute'](code);(R/'snapshots'/f'layout-{q["ref"]}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(q['ref'],r.get('type'),r.get('error',''),flush=True)
 if r.get('type')!='result':raise SystemExit(1)
