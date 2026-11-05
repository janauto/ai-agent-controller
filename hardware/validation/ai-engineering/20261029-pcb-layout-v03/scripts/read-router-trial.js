if(identity.uuid!=='183eade16289b6d5')throw Error('Wrong router trial');
return {identity,source:await eda.sys_FileManager.getDocumentSource(),components:await eda.pcb_PrimitiveComponent.getAll(),lines:await eda.pcb_PrimitiveLine.getAll(),vias:await eda.pcb_PrimitiveVia.getAll(),drc:await eda.pcb_Drc.check(true,false,true)};
