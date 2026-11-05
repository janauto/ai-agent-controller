const identity=await eda.dmt_SelectControl.getCurrentDocumentInfo();return {identity,components:await eda.sch_PrimitiveComponent.getAll(),source:await eda.sys_FileManager.getDocumentSource()};
