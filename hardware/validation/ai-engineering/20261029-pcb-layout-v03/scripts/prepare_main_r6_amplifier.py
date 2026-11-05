"""Prepare explicit amplifier PCB ECO and geometric prechecks; never operates EDA."""
import argparse, copy, hashlib, json, subprocess
from pathlib import Path
P=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--emit-transaction',action='store_true');args=ap.parse_args()
raw=json.loads((P/'snapshots/main-r6-initial-readback.json').read_text());old=raw['result'];d=copy.deepcopy(old)
sch=json.loads((P/'snapshots/main-u10-reopened-readback.json').read_text())['result']['netlist']
r20=sch['components']['packv03_r5_r20'];u10=sch['components']['packv03_r5_u10']
remove=['a5c4ad3ce23162f2','e39cae434879f8cc','7cbd8f5c89587571']
template=copy.deepcopy(next(x for x in d['devices']if x['component']['designator']=='R17'))
c=template['component'];c.update(primitiveId='PLANNED_R20',designator='R20',uniqueId='packv03_r5_r20',x=7.8/.0254,y=71.2/.0254,rotation=0,layer=1)
for pad in c['pads']:pad['net']=r20['pinInfoMap'][str(pad['padNumber'])]['net']
template['pads']=[];d['devices'].append(template)
for dev in d['devices']:
    ref=dev['component']['designator']
    if ref in ('U1','U4'):
        number,net=('9','AMP_EN')if ref=='U1'else('4','AMP_SD')
        for pad in dev['component']['pads']+dev['pads']:
            if str(pad['padNumber'])==number:pad['net']=net
d['nets']=sorted(set(d['nets'])|{'AMP_EN','AMP_SD'})
d['source']='\n'.join(l for l in d['source'].splitlines()if not('||'in l and json.loads(l.split('||',1)[0]).get('id')in remove))
out={'planned_only':True,'scope':'Offline proposed R20 placement and AMP_SD path; not a native readback','result':d}
(P/'snapshots/main-r6-amplifier-proposed.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
points=[[11.24997242,68.92500058],[10.8,69.375],[9.2,69.375],[8.8,69.775],[8.8,70.5],[8.553364,70.746636],[8.553364,71.2]]
plan={'source_snapshot':'main-r6-initial-readback.json','units':'mm','scope':'R20 and amplifier shutdown ECO; GPIO16 AMP_EN remains to be routed',
      'remove_primitive_ids':remove,'lines':[{'net':'AMP_SD','layer':1,'width':.16,'a':a,'b':b}for a,b in zip(points,points[1:])], 'vias':[],
      'component_moves':[{'ref':'R20','id':'PLANNED_R20','from':{'x':7.8,'y':71.2,'rotation':0},'to':{'x':7.8,'y':71.2,'rotation':0}}]}
(P/'snapshots/main-r6-amplifier-plan-r1.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
if not args.emit_transaction:
    print('Prepared proposed snapshot and route plan; native transaction not emitted.');raise SystemExit
for f in ['reports/main-r6-amplifier-placement-precheck.json','reports/main-r6-amplifier-route-precheck.json']:
    assert json.loads((P/f).read_text())['pass'],f
records=[]
for line in old['source'].splitlines():
    if '||'not in line:continue
    h,b=line.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'));t=h['type']
    if t not in ('LINE','VIA'):continue
    fields=['netName','layerId','startX','startY','endX','endY','width','locked']if t=='LINE'else['netName','centerX','centerY','holeDiameter','viaDiameter','topSolderExpansion','bottomSolderExpansion','locked']
    records.append([h['id'],t]+[b.get(k)for k in fields])
poses=[]
for dev in old['devices']:
    c=dev['component'];poses.append([c['primitiveId'],c['designator'],c['x'],c['y'],c['layer'],c['rotation']%360,c['footprint']['uuid'],sorted([[str(x['padNumber']),x['net']]for x in c['pads']])])
def digest(rows):
    s=subprocess.run(['node','-e',"let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',()=>process.stdout.write(JSON.stringify(JSON.parse(s))));"],input=json.dumps(sorted(rows)),text=True,capture_output=True,check=True).stdout
    return hashlib.sha256(s.encode()).hexdigest()
baseline={'records_sha256':digest(records),'components_sha256':digest(poses),'components':64,'restore':'38-main-USB-matched-before-electrical-fixes-WIP.epro2','native_r6_snapshot':'main-r6-initial-readback.json'}
s="if(identity.uuid!=='3b8c2b816491732f')throw Error('Wrong isolated main PCB');\n"
s+='const baseline='+json.dumps(baseline)+';\n'
s+="const before=await eda.sys_FileManager.getDocumentSource();const records=before.split('\\n').filter(l=>l.includes('||')).map(l=>{const[h,b]=l.split('||');return{h:JSON.parse(h),b:JSON.parse(b.replace(/\\|$/,''))};});\n"
s+=(P/'scripts/route-sha256-guard.js').read_text()+'\n'
s+='const addition='+json.dumps(r20,ensure_ascii=False)+';\nconst timing='+json.dumps({k:v for k,v in u10['props'].items()if k in ('Reset Timeout','Sense Propagation Delay','Description','Timing Source','Function')},ensure_ascii=False)+';\n'
s+='const remove='+json.dumps(remove)+';\nconst plan='+json.dumps({'lines':plan['lines'],'vias':[]})+';\n'
s+="""
const exported=await eda.pcb_Net.getNetlist('JLCEDA');
const netlist=JSON.parse(Array.isArray(exported)?exported[0]:exported);
if(Object.keys(netlist.components).length!==64||netlist.components.packv03_r5_r20)throw Error('Unexpected PCB inventory');
if(netlist.components.gge1.pinInfoMap['9'].net||netlist.components.gge4.pinInfoMap['4'].net!=='VSYS')throw Error('Original amplifier nets changed');
if(!await eda.pcb_PrimitiveLine.delete(remove))throw Error('Old SD-to-VSYS branch removal failed');
netlist.components.gge1.pinInfoMap['9'].net='AMP_EN';
netlist.components.gge4.pinInfoMap['4'].net='AMP_SD';
netlist.components.packv03_r5_r20=addition;
Object.assign(netlist.components.packv03_r5_u10.props,timing);
const updated=await eda.pcb_Net.setNetlist('JLCEDA',JSON.stringify(netlist));
if(!updated)throw Error('Netlist ECO failed after branch removal; inspect before retry');
const cs=await eda.pcb_PrimitiveComponent.getAll();const r=cs.find(x=>x.getState_Designator()==='R20');
if(cs.length!==65||!r)throw Error('R20 import incomplete');
if(!await eda.pcb_PrimitiveComponent.modify(r.getState_PrimitiveId(),{x:7.8/.0254,y:71.2/.0254,rotation:0,layer:1}))throw Error('R20 placement failed');
const added=[];for(const l of plan.lines){const v=await eda.pcb_PrimitiveLine.create(l.net,l.layer,l.a[0]/.0254,l.a[1]/.0254,l.b[0]/.0254,l.b[1]/.0254,l.width/.0254,false);if(!v)throw Error('AMP_SD route failed');added.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,baseline,before,remove,updated,R20:r.getState_PrimitiveId(),added,rebuilt,source:await eda.sys_FileManager.getDocumentSource(),drc:await eda.pcb_Drc.check(true,false,true)};
"""
target=P/'scripts/sync-main-r6-amplifier.js';assert not target.exists();target.write_text(s)
subprocess.run(['node','-e',"new Function('eda','identity','return(async()=>{'+require('fs').readFileSync(process.argv[1],'utf8')+'})()')",str(target)],check=True)
assert len(json.dumps({'action':'execute','code':s}).encode())<59*1024
print('Generated guarded native amplifier ECO:',len(s.encode()),'bytes; not executed')
