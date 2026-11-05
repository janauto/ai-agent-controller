const cs=await eda.sch_PrimitiveComponent.getAll();
return {identity,netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('c9-review','JLCEDA')).text()),source:await eda.sys_FileManager.getDocumentSource(),c9:cs.filter(c=>c.getState_Designator()==='C9')};
