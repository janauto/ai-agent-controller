if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const old=await eda.pcb_PrimitiveLine.getAll();
if(old.length!==3||(await eda.pcb_PrimitiveVia.getAll()).length)throw Error('Unexpected routing state');
const cs=await eda.pcb_PrimitiveComponent.getAll();const pins={};
for(const ref of ['U2','C1','C2']){const c=cs.find(x=>x.getState_Designator()===ref);pins[ref]=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())));}
const p=(ref,n)=>{const a=pins[ref].find(x=>x.padNumber===n);if(!a||a.net!=='GND')throw Error('Wrong ground pin');return [a.x*.0254,a.y*.0254];};
const g6=p('U2','6'),g7=p('U2','7'),cap1=p('C1','2'),cap2=p('C2','2'),g1=p('U2','1');
const joint=[18.75,40];const vias=[[cap1[0],39.8],[20.6,cap2[1]],[21,g1[1]],[18.75,39.6]];
const paths=[{name:'C1 ground return',points:[cap1,vias[0]]},{name:'C2 ground return',points:[cap2,vias[1]]},
 {name:'BMI270 pin1 ground',points:[g1,vias[2]]},
 {name:'BMI270 pin6 ground',points:[g6,[g6[0],joint[1]+Math.abs(g6[0]-joint[0])],joint]},
 {name:'BMI270 pin7 ground',points:[g7,[g7[0],joint[1]+Math.abs(g7[0]-joint[0])],joint]},
 {name:'BMI270 ground via neck',points:[joint,vias[3]]}];
const created=[];
for(const route of paths)for(let i=1;i<route.points.length;i++){
 const a=route.points[i-1],b=route.points[i];const line=await eda.pcb_PrimitiveLine.create('GND',2,a[0]/.0254,a[1]/.0254,b[0]/.0254,b[1]/.0254,.2/.0254,false);
 if(!line)throw Error('Route failed '+route.name);created.push({purpose:route.name,line});
}
const madeVias=[];
for(const a of vias){const v=await eda.pcb_PrimitiveVia.create('GND',a[0]/.0254,a[1]/.0254,.3/.0254,.6/.0254);if(!v)throw Error('Via failed');madeVias.push(v);}
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {created,madeVias,paths,scope:'Local ground-to-via connections; copper planes and complete return paths remain pending'};
