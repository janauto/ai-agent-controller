const lib='97be4eb72ce146b1b2c83b2b56b91851',system='0819f05c4eef4c71ace90d822a990e87';
const footprint=await eda.lib_Footprint.copy('47d9e12405e949c2b190fdcf22199fbb',system,lib,undefined,'PACK_V03_R5_TPS3808_DBV6');
return {footprint,source:await eda.lib_Footprint.getDocumentSource(footprint,lib),lower:await eda.lib_Device.get('dc9aec76597e437a89465813a3b384af',system)};
