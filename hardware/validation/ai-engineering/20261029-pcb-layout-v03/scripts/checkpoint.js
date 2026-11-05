const saved = identity.documentType === 1 ? await eda.sch_Document.save() : await eda.pcb_Document.save();
if(!saved) throw Error('Save failed');
const file = await eda.sys_FileManager.getProjectFile('AI-controller-layout-baseline',undefined,'epro2');
if(!file) throw Error('Project export failed');
const bytes=new Uint8Array(await file.arrayBuffer());
let bin='';for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode(...bytes.subarray(i,i+8192));
return {identity,name:file.name,size:bytes.length,base64:btoa(bin)};
