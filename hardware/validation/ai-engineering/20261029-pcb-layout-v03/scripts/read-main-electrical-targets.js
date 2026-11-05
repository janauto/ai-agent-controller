if(identity.uuid!=='84f6d612d3f054de')throw Error('Wrong R5 P1');
const components=await eda.sch_PrimitiveComponent.getAll(),targets=[];
for(const c of components)if(['U1','U4','J1','L1'].includes(c.getState_Designator()))targets.push({component:c,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
return {identity,source:await eda.sys_FileManager.getDocumentSource(),components,targets};
