const identity=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(identity.uuid!=='fee77b071a08564b'||identity.parentProjectUuid!=='bc7a57808c7f42a395cfb9b79722e494')throw Error('Wrong PCB');
if(!await eda.pcb_Document.save())throw Error('Save failed');
const sourceBefore=await eda.sys_FileManager.getDocumentSource();
const file=await eda.pcb_ManufactureData.getGerberFile('PACK-V03-R9E20C-2L-CANDIDATE-NOT-RELEASED');if(!file)throw Error('No Gerber');
const sourceAfter=await eda.sys_FileManager.getDocumentSource();
const bytes=new Uint8Array(await file.arrayBuffer());let bin='';for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode(...bytes.subarray(i,i+8192));
return{identity,name:file.name,size:bytes.length,base64:btoa(bin),sourceBefore,sourceAfter,scope:'Prototype fabrication export; physical commissioning remains untested'};
