const lib='0819f05c4eef4c71ace90d822a990e87';const parts={};
for(const [ref,uuid]of Object.entries({R15:'dc350a4449fc446cb76492694e54aa4c',R17:'11a98143fdbf4fde979d18f4bb8c0327',R18:'dc9aec76597e437a89465813a3b384af',R19:'40ff282b3d594c33b798d1707d8406cb',C21:'ac7072e4a0764739a31216c96ed3c9cc',C22:'f7218f4330f6417aa864e05da749dbcb',U10:'45649a8df83b40c8bc45c0c26c7c850e'}))parts[ref]=await eda.lib_Device.get(uuid,lib);
return {parts,inputCapSearch:await eda.lib_Device.search('C469542',lib,undefined,undefined,10,1)};
