const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(doc.uuid!=='8c7883d2e7a5118d')throw Error('wrong document');
// Deliberately unused pins. Bosch DS table 22; ADI MAX98357A pin table;
// USB2-only SBU; ESP32-S3 unused GPIO / PSRAM-reserved GPIO; JST mounting tabs.
const allowed={U1:['8','9','10','11','15','16','24','25','26','28','29','30','31','32','33','34','35','36','37','38','39'],U2:['2','3','9','10','11'],U4:['5','6','12','13'],J1:['A8','B8'],J2:['4','5'],J3:['3','4'],J4:['3','4']};
const nl=JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('controller','JLCEDA')).text());const all=await eda.sch_PrimitiveComponent.getAll();const changed=[];
for(const[ref,nums]of Object.entries(allowed)){
 const c=all.find(c=>c.getState_Designator()===ref),n=Object.values(nl.components).find(c=>c.props.Designator===ref);const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
 for(const num of nums){if(n.pinInfoMap[num]?.net)throw Error('connected NC '+ref+num);const p=pins.find(p=>String(p.pinNumber)===num);if(!p)throw Error('missing '+ref+num);await eda.sch_PrimitivePin.modify(p.primitiveId,{noConnected:true});changed.push({ref,pin:num,id:p.primitiveId});}
}
return{changed,saved:await eda.sch_Document.save()};
