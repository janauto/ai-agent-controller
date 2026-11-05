const lib='97be4eb72ce146b1b2c83b2b56b91851',sys='0819f05c4eef4c71ace90d822a990e87';
const ids={};
for(const [key,uuid] of [['R22','dc350a4449fc446cb76492694e54aa4c'],['R10k','b948db94476e4027ac8953235755ec96'],['R100k','40ff282b3d594c33b798d1707d8406cb'],['U10','4f7a0ea24d734e93830e74ea7183d607']]){
 ids[key]=await eda.lib_Device.copy(uuid,sys,lib,undefined,'PACK_V03_R5_'+key);
 if(!ids[key])throw Error('Copy failed for '+key+'; inspect library before retry');
}
ids.U10Symbol=await eda.lib_Symbol.copy('9b1b6f4c8a64413686308e05e00a9e2b',sys,lib,undefined,'PACK_V03_R5_SN74LVC1G17');
for(const key of ['WIRE_H','WIRE_V'])ids[key]=await eda.lib_Footprint.copy('50b4943912284dab97752312e589e9e2',sys,lib,undefined,'PACK_V03_R5_'+key+'_P3_PAD1_5x2');
if(Object.values(ids).some(x=>!x))throw Error('Incomplete copy; inspect before retry');
return {libraryUuid:lib,ids,capacitor:await eda.lib_Device.get('39ca6ca1010e4e139d3ba8e61c9c5e3e',lib),resistorSymbol:await eda.lib_Symbol.getDocumentSource('ca251143fc8543cd81cd4a9d348008c2',lib),connectorSymbol:await eda.lib_Symbol.getDocumentSource('8aa91545875c4af5941a695891aa4943',lib)};
