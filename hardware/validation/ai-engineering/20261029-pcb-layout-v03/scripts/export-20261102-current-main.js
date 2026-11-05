if(identity.uuid!=='fee77b071a08564b')throw Error('Wrong current PCB');
const before=await eda.sys_FileManager.getDocumentSource();const drc=await eda.pcb_Drc.check(true,false,true);
const footprints=await eda.sys_FileManager.getDocumentFootprintSources();
const file=await eda.sys_FileManager.getDocumentFile('PACK-V03-R7-R8-CURRENT-MAIN-HOLD',undefined,'epro2');if(!file)throw Error('No native PCB export');
const bytes=new Uint8Array(await file.arrayBuffer());let binary='';for(let i=0;i<bytes.length;i+=32768)binary+=String.fromCharCode(...bytes.subarray(i,i+32768));
return {identity,before,after:await eda.sys_FileManager.getDocumentSource(),drc,footprints,file:{name:file.name,size:file.size,type:file.type,base64:btoa(binary)}};
