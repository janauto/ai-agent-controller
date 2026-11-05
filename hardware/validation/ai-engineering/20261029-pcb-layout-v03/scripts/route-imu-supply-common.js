if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
if((await eda.pcb_PrimitiveLine.getAll()).length!==11||(await eda.pcb_PrimitiveVia.getAll()).length!==4)throw Error('Unexpected routing state');
const cs=await eda.pcb_PrimitiveComponent.getAll();const pins={};
for(const ref of ['U2','C1','C2']){const c=cs.find(x=>x.getState_Designator()===ref);pins[ref]=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())));}
const p=(ref,n)=>{const a=pins[ref].find(x=>x.padNumber===n);if(!a||a.net!=='3V3')throw Error('Wrong supply pin');return [a.x*.0254,a.y*.0254];};
const csb=p('U2','12'),c1=p('C1','1'),c2=p('C2','1');
const vias=[[c1[0],42.1],[21.1,c2[1]]];
const paths=[{name:'CSB mode pull-high from local VDD',layer:2,width:.2,points:[[17.2,c1[1]],[17.2,42.6],[17.5,42.9],[18.2,42.9],[csb[0],42.9-(csb[0]-18.2)],csb]},
 {name:'C1 supply via neck',layer:2,width:.2,points:[c1,vias[0]]},
 {name:'C2 supply via neck',layer:2,width:.2,points:[c2,vias[1]]},
 {name:'Local 3V3 distribution on top',layer:1,width:.3,points:[vias[0],[18.5,42.1],[21.1,39.5],vias[1]]}];
const created=[];
for(const route of paths)for(let i=1;i<route.points.length;i++){
 const a=route.points[i-1],b=route.points[i];if(Math.hypot(a[0]-b[0],a[1]-b[1])<.002)continue;
 const line=await eda.pcb_PrimitiveLine.create('3V3',route.layer,a[0]/.0254,a[1]/.0254,b[0]/.0254,b[1]/.0254,route.width/.0254,false);
 if(!line)throw Error('Route failed');created.push({purpose:route.name,line});
}
const madeVias=[];for(const a of vias){const v=await eda.pcb_PrimitiveVia.create('3V3',a[0]/.0254,a[1]/.0254,.3/.0254,.6/.0254);if(!v)throw Error('Via failed');madeVias.push(v);}
if(!await eda.pcb_Document.save())throw Error('Save failed');return {created,madeVias,paths,scope:'Local IMU supplies tied together; main 3V3 distribution and ground planes remain unfinished'};
