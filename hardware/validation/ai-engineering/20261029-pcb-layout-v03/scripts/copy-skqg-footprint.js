if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const uuid=await eda.lib_Footprint.copy('05853339435d4a61aaef96435764b8cc','0819f05c4eef4c71ace90d822a990e87','97be4eb72ce146b1b2c83b2b56b91851',undefined,'PACK_V03_SKQG_RECOMMENDED_R1');
if(!uuid)throw Error('Footprint copy failed; inspect before retry');
return {identity,uuid,libraryUuid:'97be4eb72ce146b1b2c83b2b56b91851',restore:'13-U8-power-bottom-ground.epro2'};
