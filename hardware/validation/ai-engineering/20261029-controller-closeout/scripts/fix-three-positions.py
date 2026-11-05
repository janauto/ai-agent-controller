from pathlib import Path
import runpy,json
M=runpy.run_path(str(Path(__file__).with_name('connect-module.py')));R=M['ROOT'];plan=json.loads((R/'snapshots/module-layout-plan.json').read_text());guard="const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d')throw Error('wrong');"
for q in [p for p in plan if p['ref']in ['R1','C14','SW1']]:
 code=guard+'const q='+json.dumps(q)+";const c=await eda.sch_PrimitiveComponent.get(q.id);const ps=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(q.id);const ws=JSON.parse(JSON.stringify(await eda.sch_PrimitiveWire.getAll()));const cs=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAll()));let nets={};for(const p of ps){const w=ws.find(w=>w.line.length===4&&((w.line[0]===p.x&&w.line[1]===p.y)||(w.line[2]===p.x&&w.line[3]===p.y)));if(!w)throw Error('no stub');nets[p.pinNumber]=w.net;const ep=w.line[0]===p.x&&w.line[1]===p.y?w.line.slice(2):w.line.slice(0,2);const pp=cs.find(c=>['netport','netflag'].includes(c.componentType)&&c.x===ep[0]&&c.y===ep[1]);if(!pp)throw Error('no port');await eda.sch_PrimitiveWire.delete(w.primitiveId);await eda.sch_PrimitiveComponent.delete(pp.primitiveId);}return{nets};"
 r=M['execute'](code)
 if r.get('type')!='result':raise RuntimeError(r)
 nets=r['result']['nets']
 for attempt in range(3):
  r=M['execute'](guard+'const q='+json.dumps(q)+";const c=await eda.sch_PrimitiveComponent.get(q.id);await c.toSync().setState_X(q.x).setState_Y(q.y).done();return await eda.sch_Document.save();")
  rr=M['execute'](guard+'return await eda.sch_PrimitiveComponent.get('+json.dumps(q['id'])+');');v=rr['result'];print(q['ref'],'position',v['x'],v['y'],flush=True)
  if[v['x'],v['y']]==[q['x'],q['y']]:break
 else:raise RuntimeError('position did not settle')
 code=guard+'const nets='+json.dumps(nets)+';const ps=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId('+json.dumps(q['id'])+");for(const p of ps){const v={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[p.rotation],x=p.x+40*v[0],y=p.y+40*v[1];await eda.sch_PrimitiveWire.create([p.x,p.y,x,y],nets[p.pinNumber]);await eda.sch_PrimitiveComponent.createNetPort('BI',nets[p.pinNumber],x,y,p.rotation,false);}return await eda.sch_Document.save();"
 r=M['execute'](code);(R/'snapshots'/f'position-repair-{q["ref"]}.json').write_text(json.dumps({'networks':nets,'position':rr,'rewire':r},ensure_ascii=False,indent=2));print(q['ref'],r.get('type'),flush=True)
