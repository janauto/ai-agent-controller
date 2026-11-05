if(identity.uuid!=='502319e8b5256f52')throw Error('Wrong R5 P2');
const restore='snapshots/main-p2-before-metadata-fixes.json';
const c=(await eda.sch_PrimitiveComponent.getAll()).find(x=>x.getState_PrimitiveId()==='8fa3a5e18fc8d8c8'&&x.getState_Designator()==='U10');
if(!c)throw Error('U10 identity drift');
const old=JSON.parse(JSON.stringify(c));
if(old.manufacturerId!=='TPS3808G01DBVR'||old.supplierId!=='C19653'||old.otherProperty['Reset Timeout']!=='20us')throw Error('U10 metadata baseline changed');
const pins=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(old.primitiveId)));
if(!pins.find(p=>p.pinNumber==='4'&&p.pinName==='CT'&&p.noConnected))throw Error('CT is not open');
const sourceBefore=await eda.sys_FileManager.getDocumentSource();
const corrected={...old.otherProperty,
 'Reset Timeout':'CT open: 20ms typical (12ms min, 28ms max)',
 'Sense Propagation Delay':'SENSE falling to RESET low: 20us typical; not the reset release delay',
 'Description':'TPS3808G01 adjustable supervisor, open-drain RESET; CT open gives 20ms typical reset release delay (12-28ms). See TI SBVS050N timing table.',
 'Timing Source':'https://www.ti.com/lit/ds/symlink/tps3808.pdf; SBVS050N timing characteristics',
 'Function':'VBUS presence supervisor; SENSE falling asserts RESET, rising releases RESET after CT-open delay'};
if(!await eda.sch_PrimitiveComponent.modify(old.primitiveId,{otherProperty:corrected}))throw Error('U10 metadata update failed');
if(!await eda.sch_Document.save())throw Error('U10 metadata save failed');
return {identity,restore,old,sourceBefore,source:await eda.sys_FileManager.getDocumentSource(),component:await eda.sch_PrimitiveComponent.get(old.primitiveId),pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(old.primitiveId),drc:await eda.sch_Drc.check(true,false,true)};
