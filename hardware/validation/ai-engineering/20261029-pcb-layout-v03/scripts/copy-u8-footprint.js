if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong board');
const cs=await eda.pcb_PrimitiveComponent.getAll();const u8=cs.find(x=>x.getState_Designator()==='U8');
if(!u8)throw Error('U8 missing');
const uuid=await eda.lib_Footprint.copy('45b7856bc4594ed382bcc828560cd104','0819f05c4eef4c71ace90d822a990e87','97be4eb72ce146b1b2c83b2b56b91851',undefined,'PACK_V03_TPS63001_DRC0010J_R1');
if(!uuid)throw Error('Footprint copy failed');
return {identity,u8,uuid,libraryUuid:'97be4eb72ce146b1b2c83b2b56b91851',restorePoint:'09-control-routes.epro2'};
