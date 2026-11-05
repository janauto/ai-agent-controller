if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const old=await eda.pcb_PrimitivePour.getAll();
if(old.length!==1||old[0].getState_PourName()!=='IMU_LOCAL_GND_WIP')throw Error('Unexpected pour state');
const before=await eda.sys_FileManager.getDocumentSource();
const mm=v=>v/.0254;
// Follow the nominal mainboard outline; the native copper-to-edge rule clips copper inward.
const polygon=eda.pcb_MathPolygon.createPolygon([mm(2),0,'L',mm(22),0,mm(24),mm(9.5),mm(24),mm(94.5),0,mm(94.5),0,mm(9.5),mm(2),0]);
const changed=await eda.pcb_PrimitivePour.modify(old[0],{complexPolygon:polygon,pourName:'MAIN_GND_B_WIP',preserveSilos:false});
if(!changed)throw Error('Pour modification failed');
const rebuilt=await changed.rebuildCopperRegion();
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,pour:changed.toAsync(),rebuilt};
