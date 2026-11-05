const result={};
for(const key of ['SN74LVC1G17DBVR','0603WAF2002T5E']) result[key]=await eda.lib_Device.search(key,undefined,undefined,undefined,15,1);
return result;
