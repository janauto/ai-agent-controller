const lib='0819f05c4eef4c71ace90d822a990e87';
const result={};
for(const [name,uuid] of Object.entries({supervisor:'45649a8df83b40c8bc45c0c26c7c850e',upper:'11a98143fdbf4fde979d18f4bb8c0327',lower:'c263ee8c7019459295f61b04febefcb1',inputCap:'4acf77d0f207463c92f581cc06d43bce',senseCap:'f7218f4330f6417aa864e05da749dbcb'}))result[name]=await eda.lib_Device.get(uuid,lib);
result.supervisorSymbol=await eda.lib_Symbol.getDocumentSource(result.supervisor.association.symbolUuid,lib);
result.supervisorFootprint=await eda.lib_Footprint.getDocumentSource(result.supervisor.association.footprintUuid,lib);
return result;
