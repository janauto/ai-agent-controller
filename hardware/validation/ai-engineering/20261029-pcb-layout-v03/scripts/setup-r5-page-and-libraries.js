const target='f19e527e8683d485';
const before=(await eda.dmt_Schematic.getAllSchematicsInfo()).find(x=>x.uuid===target);
if(!before || before.page.length!==1)throw Error('Expected stable R5 copy with exactly one page');
if(!await eda.dmt_Schematic.modifySchematicName(target,'PACK_V03_R5_USB_KEYS'))throw Error('R5 rename failed');
const page=await eda.dmt_Schematic.createSchematicPage(target);
if(!page)throw Error('Interface page creation failed');
return {page,schematic:target,devices10k:await eda.lib_Device.search('C25804',undefined,undefined,undefined,10,1),devices100n:await eda.lib_Device.search('C1591',undefined,undefined,undefined,10,1)};
