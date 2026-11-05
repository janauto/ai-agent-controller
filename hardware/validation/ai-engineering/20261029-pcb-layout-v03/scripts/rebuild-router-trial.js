if(identity.uuid!=='183eade16289b6d5')throw Error('Wrong router trial');
const pour=await eda.pcb_PrimitivePour.getAll();
for(const p of pour){if(!await p.rebuildCopperRegion())throw Error('Pour rebuild failed');}
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,pour,pcbInfo:await eda.dmt_Pcb.getPcbInfo(identity.uuid),schematicInfo:await eda.dmt_Schematic.getSchematicInfo('88316c89b881a29c')};
