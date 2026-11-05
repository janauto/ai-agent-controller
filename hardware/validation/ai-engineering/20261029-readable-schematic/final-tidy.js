const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d')throw Error('wrong');
for(const w of await eda.sch_PrimitiveWire.getAll()){const l=w.getState_Line();if(l.some((v,i)=>i%2===0&&v===650&&l[i+1]===1310))await eda.sch_PrimitiveWire.delete(w.getState_PrimitiveId());}
for(const c of await eda.sch_PrimitiveComponent.getAll())if(c.getState_ComponentType()==='netport'&&c.getState_Net()==='I2C_SCL'&&c.getState_X()===650&&c.getState_Y()===1310)await eda.sch_PrimitiveComponent.delete(c.getState_PrimitiveId());
await eda.sch_PrimitiveWire.create([365,1500,365,1310]);await eda.sch_PrimitiveWire.create([365,1310,570,1310]);await eda.sch_PrimitiveComponent.createNetPort('BI','I2C_SCL',570,1310,0,false);
const rects=JSON.parse(JSON.stringify(await eda.sch_PrimitiveRectangle.getAll()));for(const r of rects)if(r.topLeftX===0){await eda.sch_PrimitiveRectangle.delete(r.primitiveId);await eda.sch_PrimitiveRectangle.create(20,r.topLeftY,680,r.height,0,0,'#303030',null,1);}
await eda.sch_Document.save();return{zoom:await eda.dmt_EditorControl.zoomToRegion(-20,2230,2070,-30)};
