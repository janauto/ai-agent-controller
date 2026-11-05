if(identity.uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
const personal=await eda.lib_LibrariesList.getPersonalLibraryUuid();
const symbol=await eda.lib_Symbol.copy('7e4a3fa416de498785d4b983a65978c9','0819f05c4eef4c71ace90d822a990e87',personal,undefined,'PACK_V03_ERC_C1591');
if(!symbol)throw Error('Symbol copy failed');
const device=await eda.lib_Device.copy('ac7072e4a0764739a31216c96ed3c9cc','0819f05c4eef4c71ace90d822a990e87',personal,undefined,'PACK_V03_ERC_C1591');
return {personal,symbol,device};
