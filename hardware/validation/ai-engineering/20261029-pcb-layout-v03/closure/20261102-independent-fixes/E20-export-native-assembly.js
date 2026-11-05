const identity=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(identity.uuid!=='fee77b071a08564b'||identity.parentProjectUuid!=='bc7a57808c7f42a395cfb9b79722e494')throw Error('Wrong document');
const files=[];
for(const [method,name,type] of [['getBomFile','PACK-V03-R9E20-CANDIDATE-BOM','csv'],['getPickAndPlaceFile','PACK-V03-R9E20-CANDIDATE-CPL','csv'],['getIpcD356AFile','PACK-V03-R9E20-CANDIDATE-NETTEST',undefined]]){
 const f=await eda.pcb_ManufactureData[method](name,type);if(!f)throw Error('No file: '+method);
 const bytes=new Uint8Array(await f.arrayBuffer());let bin='';for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode(...bytes.subarray(i,i+8192));
 files.push({method,name:f.name,size:bytes.length,base64:btoa(bin)});
}
return{identity,files,sourceAfter:await eda.sys_FileManager.getDocumentSource()};
