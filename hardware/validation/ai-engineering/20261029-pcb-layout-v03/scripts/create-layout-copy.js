if(identity.uuid !== '9ad23b749a0c2b40') throw Error('Not expected PCB source');
const before = await eda.dmt_Pcb.getAllPcbsInfo();
if(before.some(x=>JSON.stringify(x).includes('MAIN_LAYOUT_V03'))) throw Error('Layout copy already exists; inspect it');
const copyUuid = await eda.dmt_Pcb.copyPcb(identity.uuid);
if(!copyUuid) throw Error('PCB copy failed');
await eda.dmt_Pcb.modifyPcbName(copyUuid,'MAIN_LAYOUT_V03_WORK');
return {source:identity,copyUuid,before,after:await eda.dmt_Pcb.getAllPcbsInfo()};
