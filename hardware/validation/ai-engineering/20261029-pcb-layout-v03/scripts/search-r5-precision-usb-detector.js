return {
 supervisor:await eda.lib_Device.search('TPS3808G01DBVR',undefined,undefined,undefined,10,1),
 upper:await eda.lib_Device.search('RT0603BRD072K21L',undefined,undefined,undefined,10,1),
 lower:await eda.lib_Device.search('RT0603BRD07220RL',undefined,undefined,undefined,10,1),
 inputCap:await eda.lib_Device.search('GRM188R61E225',undefined,undefined,undefined,10,1),
 senseCap:await eda.lib_Device.search('CL10B102KB8NNNC',undefined,undefined,undefined,10,1)
};
