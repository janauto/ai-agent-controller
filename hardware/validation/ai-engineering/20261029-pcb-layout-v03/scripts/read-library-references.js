const parts=[];
for(const code of ['C28060','C115351','C202424','C19190864']){
 const item=await eda.lib_Device.getByLcscIds(code,'0819f05c4eef4c71ace90d822a990e87',true);
 if(!item)throw Error('Missing library device '+code);
 parts.push({code,item});
}
return {identity,parts};
