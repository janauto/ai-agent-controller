const lib='97be4eb72ce146b1b2c83b2b56b91851';
const uuid=await eda.lib_Symbol.copy('8aa91545875c4af5941a695891aa4943',lib,lib,undefined,'PACK_V03_R5_WIRE_2');
return {uuid,source:await eda.lib_Symbol.getDocumentSource(uuid,lib),capacitorSymbol:await eda.lib_Symbol.getDocumentSource('b8102689d17c4fb9b4f6a960d384fba3',lib)};
