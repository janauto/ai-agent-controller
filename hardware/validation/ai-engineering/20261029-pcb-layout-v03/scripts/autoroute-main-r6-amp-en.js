if(identity.uuid!=='3b8c2b816491732f')throw Error('Wrong R6');
const before=await eda.sys_FileManager.getDocumentSource();const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==65)throw Error('Wrong component count');
const drc=await eda.pcb_Drc.check(true,false,true);if(drc.some(x=>x.name!=='Connection Error'&&x.count))throw Error('Non-connectivity DRC present');
const routingNets=['AMP_EN'];const ignoreNets=(await eda.pcb_Net.getAllNetsName()).filter(n=>!routingNets.includes(n));
const props={layers:[1,2],RoutingNets:routingNets,ignoreNets,existingPrimitiveMode:'keep',optimization:0};
return {identity,before,props,result:await eda.pcb_Document.autoRouting(props)};
