if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const moved=[];
// C2 belongs to BMI270 VDDIO (pin 5), not the CSB pull-high on pin 12.
moved.push(await eda.pcb_PrimitiveComponent.modify('558d3af6edcdfcbb',{x:19.5/.0254,y:38.8/.0254,layer:2,rotation:270}));
// Clear the full component courtyard of the mounting keepout.
moved.push(await eda.pcb_PrimitiveComponent.modify('84d85d478e961b25',{x:15.6/.0254,y:70/.0254,layer:2,rotation:90}));
const source=await eda.sys_FileManager.getDocumentSource();
let fixed=0;
const out=source.split('\n').map(line=>{
 if(!line.includes('||'))return line;
 const [head,body]=line.split('||');const h=JSON.parse(head);
 if(h.type!=='PAD'||h.id!=='4309e12d59451e5e')return line;
 const b=JSON.parse(body.replace(/\|$/,''));
 if(b.plated!==false||b.num!=='H3')throw Error('Unexpected mounting hole');
 b.centerX=12/.0254;b.centerY=72.5/.0254;
 b.defaultPad={padType:'ELLIPSE',width:2.2/.0254,height:2.2/.0254};
 b.topSolderExpansion=null;b.bottomSolderExpansion=null;b.topPasteExpansion=null;b.bottomPasteExpansion=null;
 fixed++;return head+'||'+JSON.stringify(b)+'|';
});
if(fixed!==1)throw Error('Missing H3');
const result=await eda.sys_FileManager.setDocumentSource(out.join('\n'));
await eda.pcb_Document.save();
return {moved,result,fixed};
