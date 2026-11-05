if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const targets=[['1ed5ad7ab15f963f','I2C_SDA'],['f714cc658987d31b','IMU_INT']];
const before=await eda.sys_FileManager.getDocumentSource();
for(const [id,net] of targets){const r=await eda.pcb_PrimitiveLine.get(id);if(!r||r.getState_Net()!==net)throw Error('Unexpected remnant; inspect first');}
if(!await eda.pcb_PrimitiveLine.delete(targets.map(x=>x[0])))throw Error('Delete failed');
const remaining=await eda.pcb_PrimitiveLine.getAll();
if(remaining.some(x=>targets.some(t=>t[0]===x.getState_PrimitiveId())))throw Error('Remnant still present');
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,removed:targets,remainingLines:remaining.length,rebuilt};
