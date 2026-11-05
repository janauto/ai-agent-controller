return {
  schematic:(await eda.dmt_Schematic.getAllSchematicsInfo()).filter(x=>x.uuid==='f19e527e8683d485'),
  pages:(await eda.dmt_Schematic.getAllSchematicPagesInfo()).filter(x=>x.parentSchematicUuid==='f19e527e8683d485'),
  bufferSymbol:await eda.lib_Symbol.getDocumentSource('9b1b6f4c8a64413686308e05e00a9e2b','0819f05c4eef4c71ace90d822a990e87'),
  bufferFootprint:await eda.lib_Footprint.getDocumentSource('124f07aad233471aaaadd3ad027839dc','0819f05c4eef4c71ace90d822a990e87'),
  resistor100k:await eda.lib_Device.search('C25803',undefined,undefined,undefined,10,1)
};
