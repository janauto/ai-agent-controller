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
const spec={"U8": {"1": "3V3", "2": "BUCK_L2", "3": "GND", "4": "BUCK_L1", "5": "VSYS", "6": "VSYS", "7": "GND", "8": "BUCK_VINA", "9": "GND", "10": "3V3", "11": "GND"}, "L1": {"1": "BUCK_L1", "2": "BUCK_L2"}, "R9": {"1": "VSYS", "2": "BUCK_VINA"}, "C17": {"1": "VSYS", "2": "GND"}, "C18": {"1": "3V3", "2": "GND"}, "C19": {"1": "3V3", "2": "GND"}};for(const [ref,pins]of Object.entries(spec))for(const [pin,net]of Object.entries(pins))await connect(ref,pin,net);const saved=await eda.sch_Document.save();const readback=await netlist();const failures=[];for(const[ref,pins]of Object.entries(spec)){const c=Object.values(readback.components).find(c=>c.props.Designator===ref);for(const[pin,net]of Object.entries(pins))if(c?.pinInfoMap[pin]?.net!==net)failures.push({ref,pin,expected:net,actual:c?.pinInfoMap[pin]?.net});}return{saved,changes,failures,netlist:readback};