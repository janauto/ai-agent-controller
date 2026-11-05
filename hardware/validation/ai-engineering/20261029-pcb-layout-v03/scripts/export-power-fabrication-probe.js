
await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const file=await eda.pcb_ManufactureData.getGerberFile('WIP-NOT-FOR-FAB-POWER-FOOTPRINT-PROBE');if(!file)throw Error('No Gerber file');
const bytes=new Uint8Array(await file.arrayBuffer());let bin='';for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode(...bytes.subarray(i,i+8192));return {name:file.name,size:bytes.length,base64:btoa(bin),scope:'Footprint and drill export verification only; not approved for manufacture'};
