if(identity.uuid!=='f23f330afa40ba2e')throw Error('Wrong R4 page');
const cs=await eda.sch_PrimitiveComponent.getAll();
const c=cs.find(x=>x.getState_Designator()==='C1');
const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
const before=pins.map(p=>({id:p.getState_PrimitiveId(),type:p.getState_pinType()}));
const results=[];
for(const p of pins)results.push(await eda.sch_PrimitivePin.modify(p,{pinType:'Passive'}));
await eda.sch_Document.save();
return {before,results,after:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())};
