const id="1e184cc986c58da0";
if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const before=await eda.sys_FileManager.getDocumentSource();let found;
for(const l of before.split('\n')){if(!l.includes('||'))continue;const [a,b]=l.split('||');const h=JSON.parse(a);if(h.type==='LINE'&&h.id===id)found=JSON.parse(b.replace(/\|$/,''));}
if(!found||found.netName!=='GND'||found.layerId!==2||Math.abs(found.startY*.0254-40.57904)>.0001||Math.abs(found.endY*.0254-40.57904)>.0001)throw Error('Unexpected target');
if(!await eda.pcb_PrimitiveLine.delete(id))throw Error('Delete failed');for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();await eda.pcb_Document.save();return {identity,before,deleted:id,reason:'U2.6 and U2.7 already joined by existing V-shaped ground paths; retain only necessary island bridge',restore:'17-IMU-ground-bridge.epro2'};
