if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong board');
const before=await eda.sys_FileManager.getDocumentSource();
const firstDrc=await eda.pcb_Drc.check(true,false,true);
const afterFirst=await eda.sys_FileManager.getDocumentSource();
const secondDrc=await eda.pcb_Drc.check(true,false,true);
const afterSecond=await eda.sys_FileManager.getDocumentSource();
return {identity,before,firstDrc,afterFirst,secondDrc,afterSecond,scope:'Read-only investigation of DRC/pour snapshot ordering; not an acceptance override'};
