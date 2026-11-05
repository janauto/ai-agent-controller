if(identity.uuid!=='fee77b071a08564b'||identity.parentProjectUuid!=='fcdb968b44ed42aea16e526ed94a0932')throw Error('Wrong document');
const files=[];
for(const [method,name,type] of [['getBomFile','PACK-V03-R7-BOM','csv'],['getPickAndPlaceFile','PACK-V03-R7-CPL','csv'],['getIpcD356AFile','PACK-V03-R7-NETTEST',undefined]]){
 const f=await eda.pcb_ManufactureData[method](name,type);if(!f)throw Error('No file: '+method);
 const bytes=new Uint8Array(await f.arrayBuffer());let bin='';for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode(...bytes.subarray(i,i+8192));
 files.push({method,name:f.name,size:bytes.length,base64:btoa(bin)});
}
return{identity,files,sourceAfter:await eda.sys_FileManager.getDocumentSource()};
