
if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const before=await eda.pcb_PrimitiveComponent.getAll();if(before.length!==56)throw Error('Component count drift');
const footprint=await eda.lib_Footprint.get('2b57741b16384c76870454f0677b13e2','97be4eb72ce146b1b2c83b2b56b91851');
let probe;
try {
 probe=await eda.pcb_PrimitiveComponent.create(footprint,1,2000,1000,0,false);if(!probe)throw Error('Probe create failed');
 const fresh=await eda.pcb_PrimitiveComponent.get(probe.getState_PrimitiveId());
 return {footprint,probe:fresh,pads:await fresh.getAllPins()};
}finally {if(probe){if(!await eda.pcb_PrimitiveComponent.delete(probe))throw Error('Probe removal failed');}if((await eda.pcb_PrimitiveComponent.getAll()).length!==56)throw Error('Probe left on product');await eda.pcb_Document.save();}
