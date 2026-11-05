const lib='97be4eb72ce146b1b2c83b2b56b91851';
return {libraryUuid:lib,
 devices:await eda.lib_Device.search('PACK_V03_R5_',lib,undefined,undefined,50,1),
 symbols:(await eda.lib_Symbol.search('',lib,undefined,undefined,100,1)).filter(x=>x.name.startsWith('PACK_V03_R5_')),
 footprints:await eda.lib_Footprint.search('PACK_V03_R5_',lib,undefined,50,1),
 capacitor:await eda.lib_Device.get('39ca6ca1010e4e139d3ba8e61c9c5e3e',lib),
 resistorSymbol:await eda.lib_Symbol.getDocumentSource('ca251143fc8543cd81cd4a9d348008c2',lib),
 connectorSymbol:await eda.lib_Symbol.getDocumentSource('8aa91545875c4af5941a695891aa4943',lib)
};
