from pathlib import Path
import json,runpy
M=runpy.run_path(str(Path(__file__).with_name('connect-module.py')));R=M['ROOT']
g=json.loads((R/'snapshots/geometry-connected.json').read_text())['result'];rb=json.loads((R/'snapshots/02-nc-fixed.json').read_text())['result'];parts={c['designator']:c for c in g['components']if c.get('designator')};pins={d['ref']:d['pins']for d in rb['devices']}
xy={
'U1':[600,2700],'C7':[350,2900],'C8':[800,2900],'R6':[400,2450],'C16':[750,2450],'SW6':[400,2250],'R14':[400,2350],'SW7':[750,2250],
'U2':[1500,2700],'R1':[1250,2900],'R2':[1750,2900],'C1':[1250,2500],'C2':[1750,2500],
'U3':[2400,2700],'C3':[2150,2900],'R3':[2650,2500],
'U4':[3300,2700],'C14':[3050,2900],'C15':[3550,2900],'R5':[3050,2500],'J3':[3650,2700],
'U5':[700,1700],'J1':[300,1700],'F1':[300,2050],'D1':[700,2050],'J2':[700,1950],'R4':[700,1850],'R7':[200,1500],'R8':[400,1500],'U9':[300,1300],'C9':[700,1550],'C10':[700,1450],'C11':[700,1350],'SW5':[700,1150],
'U8':[1500,1700],'L1':[1500,1950],'R9':[1150,1700],'C20':[1150,1550],'C17':[1150,1950],'C18':[1850,1850],'C19':[1850,1700],'C4':[1150,2100],'C5':[1850,1550],'C6':[1150,1300],
'U6':[2400,1700],'C12':[2150,1950],'C13':[2650,1950],'J4':[2750,1700],
'SW1':[3150,1800],'SW2':[3600,1800],'SW3':[3150,1400],'SW4':[3600,1400],'R10':[3150,1950],'R11':[3600,1950],'R12':[3150,1550],'R13':[3600,1550],
}
assert set(xy)==set(parts),(set(parts)-set(xy),set(xy)-set(parts))
plan=[];seenw=set();seenc=set()
for ref,target in xy.items():
 c=parts[ref];dx=target[0]-c['x'];dy=target[1]-c['y'];item={'ref':ref,'id':c['primitiveId'],'x':target[0],'y':target[1],'wires':[],'ports':[],'nc':[]}
 for p in pins[ref]:
  if p['noConnected']:item['nc'].append({'id':p['primitiveId'],'x':p['x']+dx,'y':p['y']+dy})
  for w in g['wires']:
   line=w['line'];pt=[p['x'],p['y']]
   if line[:2]!=pt and line[-2:]!=pt:continue
   assert w['primitiveId'] not in seenw,(ref,w)
   seenw.add(w['primitiveId']);item['wires'].append({'id':w['primitiveId'],'line':[v+(dx if i%2==0 else dy)for i,v in enumerate(line)]})
   ep=line[-2:]if line[:2]==pt else line[:2]
   for q in g['components']:
    if q['componentType']in['netport','netflag']and[q['x'],q['y']]==ep:
     assert q['primitiveId']not in seenc,(ref,q)
     seenc.add(q['primitiveId']);item['ports'].append({'id':q['primitiveId'],'x':q['x']+dx,'y':q['y']+dy})
 plan.append(item)
assert len(seenw)==len(g['wires']),(len(seenw),len(g['wires']))
(R/'snapshots/module-layout-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
code="""const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d')throw Error('wrong');const plan=PLAN;const done=[];
for(const q of plan){await eda.sch_PrimitiveComponent.modify(q.id,{x:q.x,y:q.y});for(const w of q.wires)await eda.sch_PrimitiveWire.modify(w.id,{line:w.line});for(const p of q.ports)await eda.sch_PrimitiveComponent.modify(p.id,{x:p.x,y:p.y});for(const p of q.nc)await eda.sch_PrimitivePin.modify(p.id,{x:p.x,y:p.y,noConnected:true});done.push(q.ref);}return{saved:await eda.sch_Document.save(),done};""".replace('PLAN',json.dumps(plan))
(R/'scripts/layout-modules.js').write_text(code);r=M['execute'](code);(R/'snapshots/layout-modules.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(r)
