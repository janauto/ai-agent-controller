if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
if((await eda.pcb_PrimitivePour.getAll()).length)throw Error('Existing pours; inspect before repeating');
const mm=v=>v/.0254;const polygon=eda.pcb_MathPolygon.createPolygon([mm(14.4),mm(37.2),'L',mm(22),mm(37.2),mm(22),mm(43.1),mm(14.4),mm(43.1),mm(14.4),mm(37.2)]);
const pour=await eda.pcb_PrimitivePour.create('GND',2,polygon,'solid',false,'IMU_LOCAL_GND_WIP',5,mm(.2),false);
if(!pour)throw Error('Pour creation failed');
const copper=await pour.rebuildCopperRegion();
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {pour,copper,scope:'Local IMU return copper only. Whole-board ground distribution and stitching remain unfinished.'};
