const project='584e735356994bad95ca9e4e224750d0';
const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(info?.parentProjectUuid!==project)throw Error('Wrong project');
const j=await eda.lib_Device.searchByProperties({supplierId:'C5359611'},undefined,undefined,undefined,5,1);
const l=await eda.lib_Device.searchByProperties({supplierId:'C167206'},undefined,undefined,undefined,5,1);
return {info,j,l,components:await eda.pcb_PrimitiveComponent.getAll(),j2pins:await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId('31a2460ad066d144')};
