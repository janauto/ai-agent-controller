if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong layout');
await eda.pcb_Document.save();
const schematicUuid=await eda.dmt_Schematic.copySchematic('1c4cee5961295c04');
if(!schematicUuid)throw Error('Schematic copy failed');
return {schematicUuid,schematics:await eda.dmt_Schematic.getAllSchematicsInfo(),pages:await eda.dmt_Schematic.getAllSchematicPagesInfo()};
