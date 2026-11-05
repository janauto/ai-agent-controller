if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const libraryUuid='97be4eb72ce146b1b2c83b2b56b91851';
const plans=[{ref:'U6',old:'7b98c5946d98453785a1344836898168',name:'PACK_V03_DRV2605L_DGS_R2'},{ref:'U8',old:'2b57741b16384c76870454f0677b13e2',name:'PACK_V03_TPS63001_DRC_R2'}];
const created=[];
for(const p of plans){const uuid=await eda.lib_Footprint.copy(p.old,libraryUuid,libraryUuid,undefined,p.name);if(!uuid)throw Error('Footprint copy failed; inspect before retry');created.push({...p,uuid,libraryUuid});}
return {identity,created,restore:'21-power-footprints-R4-PCB-sync.epro2'};
