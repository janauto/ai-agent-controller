if(identity.uuid!=='0133d0f8cb5cbe71') throw Error('Wrong working copy');
if((await eda.pcb_PrimitiveLine.getAll()).length) throw Error('Copy has lines; inspect before creating geometry');
const mm=v=>v/0.0254;
const points=[[2,0],[22,0],[24,9.5],[24,94.5],[0,94.5],[0,9.5]];
const lines=[];
for(let i=0;i<points.length;i++){
 const a=points[i],b=points[(i+1)%points.length];
 const line=await eda.pcb_PrimitiveLine.create('',11,mm(a[0]),mm(a[1]),mm(b[0]),mm(b[1]),mm(.05),true);
 if(!line) throw Error('Outline creation failed');
 lines.push(line);
}
const holes=[];
for(const [n,x,y] of [['H1',5,14.5],['H2',19,14.5],['H3',12,73]]) {
 const pad=await eda.pcb_PrimitivePad.create(12,n,mm(x),mm(y),0,['ELLIPSE',mm(2.2),mm(2.2)],'',['ROUND',mm(2.2)],0,0,0,false,0,[],null,null,true);
 if(!pad)throw Error('Hole creation failed');holes.push(pad);
 const poly=eda.pcb_MathPolygon.createPolygon(['CIRCLE',mm(x),mm(y),mm(2.5)]);
 if(!poly)throw Error('Hole keepout polygon failed');
 const region=await eda.pcb_PrimitiveRegion.create(12,poly,[2,5,6,7,8],'MECH_'+n,mm(.05),true);
 if(!region)throw Error('Hole keepout creation failed');
}
const set4=await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
const u1=(await eda.pcb_PrimitiveComponent.getAll()).find(c=>c.getState_Designator()==='U1');
const beforeU1=u1;
const moved=await eda.pcb_PrimitiveComponent.modify(u1.getState_PrimitiveId(),{x:mm(12),y:mm(84.4050365),rotation:0,layer:1,primitiveLock:true});
if(!moved)throw Error('U1 placement failed');
await eda.pcb_Document.save();
await eda.pcb_Document.zoomToBoardOutline();
return {lines,holes,set4,beforeU1,moved,layers:await eda.pcb_Layer.getAllLayers(),stack:await eda.pcb_Layer.getCurrentPhysicalStackingConfiguration(),saved:true};
