if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const v=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveVia.get('4506011bfbd1d8f2')));
if(v.net!=='GND'||Math.abs(v.x*.0254-18.75)>.002)throw Error('Unexpected via');
const via=await eda.pcb_PrimitiveVia.modify(v.primitiveId,{net:'GND',x:18.4/.0254,y:39.65/.0254,holeDiameter:.3/.0254,diameter:.6/.0254,viaType:0});
const line=await eda.pcb_PrimitiveLine.modify('39b75106076e3feb',{net:'GND',layer:2,startX:18.75/.0254,startY:40/.0254,endX:18.4/.0254,endY:39.65/.0254,lineWidth:.2/.0254});
if(!via||!line||!await eda.pcb_Document.save())throw Error('Repair failed');
return {before:v,via,line,reason:'The first via touched C2.1 copper; moved left to retain 0.152mm clearance without changing rules'};
