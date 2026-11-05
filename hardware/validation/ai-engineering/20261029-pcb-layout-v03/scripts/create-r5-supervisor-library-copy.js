const lib='97be4eb72ce146b1b2c83b2b56b91851',system='0819f05c4eef4c71ace90d822a990e87';
const symbol=await eda.lib_Symbol.copy('0e9d54497d924e1bb60b87aa680736c2',system,lib,undefined,'PACK_V03_R5_TPS3808G01');
return {libraryUuid:lib,symbol,source:await eda.lib_Symbol.getDocumentSource(symbol,lib)};
