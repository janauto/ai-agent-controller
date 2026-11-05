const netlist=JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('c9-corrected','JLCEDA')).text());
const c9=netlist.components.gge19;if(c9.props['Value']!=='4.7uF'||c9.props['Supplier Part']!=='C90057'||c9.pinInfoMap['1'].net!=='VBUS_FUSED'||c9.pinInfoMap['2'].net!=='GND')throw Error('C9 verification failed');
const drc=await eda.sch_Drc.check(true,false,true);const passed=await eda.sch_Drc.check(true,false,false);if(!await eda.sch_Document.save())throw Error('Save failed');return {identity,netlist,drc,passed,source:await eda.sys_FileManager.getDocumentSource()};
