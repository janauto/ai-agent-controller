if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong main PCB');
const before=await eda.dmt_Schematic.getAllSchematicsInfo();
if(JSON.stringify(before).includes('PACK_V03_R5_USB_KEYS'))throw Error('R5 already exists; read state instead of copying again');
if(!await eda.pcb_Document.save())throw Error('Main save failed');
const schematicUuid=await eda.dmt_Schematic.copySchematic('88316c89b881a29c');
if(!schematicUuid)throw Error('R5 copy failed');
await eda.dmt_Schematic.modifySchematicName(schematicUuid,'PACK_V03_R5_USB_KEYS');
return {schematicUuid,schematics:await eda.dmt_Schematic.getAllSchematicsInfo(),pages:await eda.dmt_Schematic.getAllSchematicPagesInfo(),restore:'33-usb-input-power-repaired-WIP.epro2'};
