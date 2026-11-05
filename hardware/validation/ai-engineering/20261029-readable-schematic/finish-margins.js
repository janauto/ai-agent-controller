if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='8c7883d2e7a5118d')throw Error('wrong');
const cs=await eda.sch_PrimitiveComponent.getAll();const sheet=cs.find(c=>c.getState_ComponentType()==='sheet');if(!sheet)throw Error('No sheet');await sheet.toSync().setState_X(-50).setState_Y(-50).done();
const nets=['I2C_SCL','IMU_INT','CHG_INT','KEY_LEFT','KEY_RIGHT','KEY_VOICE','KEY_DRAW'];
for(const w of await eda.sch_PrimitiveWire.getAll()){const line=w.getState_Line();let changed=false;for(let i=0;i<line.length;i+=2)if(line[i]===650&&line[i+1]>=1310&&line[i+1]<=1430){line[i]=570;changed=true;}if(changed)await eda.sch_PrimitiveWire.modify(w.getState_PrimitiveId(),{line});}
for(const c of cs)if(c.getState_ComponentType()==='netport'&&c.getState_X()===650&&nets.includes(c.getState_Net()))await c.toSync().setState_X(570).done();
await eda.sch_Document.save();return{sheet:await eda.sch_PrimitiveComponent.get(sheet.getState_PrimitiveId()),zoom:await eda.dmt_EditorControl.zoomToRegion(-70,2240,2080,-80)};
