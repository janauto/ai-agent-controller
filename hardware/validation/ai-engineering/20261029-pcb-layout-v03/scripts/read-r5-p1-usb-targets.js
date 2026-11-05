const beforePage=await eda.dmt_SelectControl.getCurrentDocumentInfo();await eda.dmt_EditorControl.openDocument('84f6d612d3f054de');
const i=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(i.uuid!=='84f6d612d3f054de'||i.parentProjectUuid!=='fcdb968b44ed42aea16e526ed94a0932')throw Error('Wrong R5 P1');
const components=await eda.sch_PrimitiveComponent.getAll(),targets=[];
for(const c of components){if(['C9','U1'].includes(c.getState_Designator()))targets.push({component:c,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});}
return {identity:i,beforePage,targets,components,source:await eda.sys_FileManager.getDocumentSource()};
