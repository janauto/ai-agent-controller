const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(doc?.uuid!=='8c7883d2e7a5118d'||doc?.parentProjectUuid!=='da0f3deddf6b4ffa81a00b0b085918dd')throw Error('wrong document');
const raw=async o=>JSON.parse(JSON.stringify(o));
const netlist=async()=>JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('controller','JLCEDA')).text());
const changes=[];let nl=await netlist();
async function connect(ref,num,net){
 const nc=Object.values(nl.components).find(c=>c.props.Designator===ref);if(!nc)throw Error('missing '+ref);
 const pin=nc.pinInfoMap[String(num)];if(!pin)throw Error('missing pin '+ref+'.'+num);if(pin.net===net)return;
 if(pin.net)throw Error('occupied '+ref+'.'+num+' '+pin.net);
 const c=(await eda.sch_PrimitiveComponent.getAll()).find(c=>c.getState_Designator()===ref);
 const p=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())).find(p=>String(p.pinNumber)===String(num));
 const v={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[p.rotation];if(!v)throw Error('rotation');
 const x=p.x+40*v[0],y=p.y+40*v[1];
 await eda.sch_PrimitiveWire.create([p.x,p.y,x,y],net);
 await eda.sch_PrimitiveComponent.createNetPort('BI',net,x,y,p.rotation,false);
 changes.push({ref,pin:num,net});
}

const replacements={U4:['4','7','8'],R5:['1'],C14:['1'],C15:['1']};
for(const[ref,nums]of Object.entries(replacements))for(const num of nums){
 const nc=Object.values(nl.components).find(c=>c.props.Designator===ref);const old=nc.pinInfoMap[num].net;if(old==='VSYS')continue;if(old!=='3V3')throw Error('unexpected old rail '+ref+num+old);
 const all=await eda.sch_PrimitiveComponent.getAll();const c=all.find(c=>c.getState_Designator()===ref);const p=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())).find(p=>String(p.pinNumber)===num);
 const ws=(await raw(await eda.sch_PrimitiveWire.getAll())).filter(w=>w.line.length===4&&((w.line[0]===p.x&&w.line[1]===p.y)||(w.line[2]===p.x&&w.line[3]===p.y)));if(ws.length!==1)throw Error('ambiguous stub '+ref+'.'+num);
 const w=ws[0],xy=w.line[0]===p.x&&w.line[1]===p.y?w.line.slice(2):w.line.slice(0,2);
 const ports=(await raw(all)).filter(q=>['netport','netflag'].includes(q.componentType)&&q.x===xy[0]&&q.y===xy[1]);if(ports.length!==1)throw Error('ambiguous port');
 await eda.sch_PrimitiveWire.delete(w.primitiveId);await eda.sch_PrimitiveComponent.delete(ports[0].primitiveId);
 nc.pinInfoMap[num].net='';await connect(ref,num,'VSYS');
}
await connect('C20','1','BUCK_VINA');await connect('C20','2','GND');
await connect('D1','1','VBUS_FUSED');await connect('D1','2','GND');
return {saved:await eda.sch_Document.save(),changes};
