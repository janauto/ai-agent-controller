const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d')throw Error('wrong document');
return {components:await eda.sch_PrimitiveComponent.getAll(),wires:await eda.sch_PrimitiveWire.getAll(),source:await eda.sys_FileManager.getDocumentSource()};
