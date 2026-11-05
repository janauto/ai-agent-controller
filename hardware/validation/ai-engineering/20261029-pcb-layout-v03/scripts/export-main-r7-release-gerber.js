if(identity.uuid!=='fee77b071a08564b'||identity.parentProjectUuid!=='fcdb968b44ed42aea16e526ed94a0932')throw Error('Wrong PCB');
if(!await eda.pcb_Document.save())throw Error('Save failed');
const sourceBefore=await eda.sys_FileManager.getDocumentSource();
const file=await eda.pcb_ManufactureData.getGerberFile('PACK-V03-R7-2L-PROTOTYPE');if(!file)throw Error('No Gerber');
const sourceAfter=await eda.sys_FileManager.getDocumentSource();
const bytes=new Uint8Array(await file.arrayBuffer());let bin='';for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode(...bytes.subarray(i,i+8192));
return{identity,name:file.name,size:bytes.length,base64:btoa(bin),sourceBefore,sourceAfter,scope:'Prototype fabrication export; physical commissioning remains untested'};
