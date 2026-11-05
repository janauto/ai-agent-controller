if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
if((await eda.pcb_PrimitiveLine.getAll()).length || (await eda.pcb_PrimitiveVia.getAll()).length)throw Error('Existing routing; inspect instead of repeating');
const cs=await eda.pcb_PrimitiveComponent.getAll();const pins={};
for(const ref of ['U2','C1','C2']){
 const c=cs.find(x=>x.getState_Designator()===ref);
 if(c.getState_Layer()!==2)throw Error('Unexpected side '+ref);
 pins[ref]=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())));
}
const p=(ref,n,net)=>{const a=pins[ref].find(x=>x.padNumber===n);if(!a||a.net!==net)throw Error('Wrong net');return [a.x*.0254,a.y*.0254];};
const c1=p('C1','1','3V3'),vdd=p('U2','8','3V3'),c2=p('C2','1','3V3'),vio=p('U2','5','3V3');
if(Math.hypot(c1[0]-16.7005,c1[1]-40.8)>.002||Math.abs(vio[0]-19.4996)>.002)throw Error('Unexpected pose');
const paths=[{name:'C1 to BMI270 VDD',net:'3V3',points:[c1,[vdd[0]-Math.abs(vdd[1]-c1[1]),c1[1]],vdd]},
 {name:'C2 to BMI270 VDDIO',net:'3V3',points:[c2,vio]}];
const created=[];
for(const route of paths)for(let i=1;i<route.points.length;i++){
 const a=route.points[i-1],b=route.points[i];const line=await eda.pcb_PrimitiveLine.create(route.net,2,a[0]/.0254,a[1]/.0254,b[0]/.0254,b[1]/.0254,.2/.0254,false);
 if(!line)throw Error('Route failed '+route.name);created.push({purpose:route.name,line});
}
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {created,paths,scope:'First short decoupling supply traces only; ground returns and remaining nets still pending'};
