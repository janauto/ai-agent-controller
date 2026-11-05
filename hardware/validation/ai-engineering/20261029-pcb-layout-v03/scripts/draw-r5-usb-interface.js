if(identity.uuid!=='502319e8b5256f52')throw Error('Wrong R5 interface page');
const lib='97be4eb72ce146b1b2c83b2b56b91851';
const initial=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAll())).filter(c=>c.designator);
if(initial.length!==8||initial.some(c=>!/^J(5|6|7|8|9|10|11|12)$/.test(c.designator)))throw Error('Unexpected R5 starting population');
const beforeSource=await eda.sys_FileManager.getDocumentSource();
const defs=[
 ['R15','69bbfe4b53be498b82a9dc632aa9b784','22',1800,1100,0],
 ['R16','69bbfe4b53be498b82a9dc632aa9b784','22',1800,970,0],
 ['R17','0ed3a188f6dc430e909b53437144aa00','2.21k 0.1%',1800,500,0],
 ['R18','3600892912064517875d09fc328fa9e1','243 0.1%',1900,400,90],
 ['R19','23a914ae3da843db8f1d0610057af3e2','100k',2400,600,90],
 ['C21','6408e32cf974495fb9371c946a01378d','100nF',2600,480,90],
 ['C22','2cd235775e6542d69a6a1d25ad7c9618','1nF',2020,400,90],
 ['U10','77b91314289740e28c9c1ea8bf0a43c9','TPS3808G01DBVR',2200,500,0]
];
const parts={};
for(const [ref,uuid,value,x,y,rotation]of defs){
 const c=await eda.sch_PrimitiveComponent.create({libraryUuid:lib,uuid},x,y,undefined,rotation,false,true,true);
 if(!c)throw Error('Place failed '+ref);const id=c.getState_PrimitiveId();
 await eda.sch_PrimitiveComponent.modify(id,{designator:ref,name:value,uniqueId:'packv03_r5_'+ref.toLowerCase(),otherProperty:{Value:value}});
 let pins=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)));
 if(rotation===90&&pins.find(p=>p.pinNumber==='1').y<pins.find(p=>p.pinNumber==='2').y){await eda.sch_PrimitiveComponent.modify(id,{rotation:270});pins=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)));}
 if(pins.length!==(ref==='U10'?6:2)||pins.some(p=>p.pinType==='Undefined'))throw Error('Pin model failed '+ref);
 parts[ref]={id,pins:Object.fromEntries(pins.map(p=>[p.pinNumber,p]))};
}
const pin=(r,n)=>parts[r].pins[String(n)];
const wire=async points=>{if(!await eda.sch_PrimitiveWire.create(points))throw Error('Wire create failed');};
const port=async(name,x,y,rotation=0)=>{if(!await eda.sch_PrimitiveComponent.createNetPort('BI',name,x,y,rotation,false))throw Error('Port failed '+name);};
for(const [ref,net]of [['R15','USB_D_MINUS'],['R16','USB_D_PLUS']]){
 const a=pin(ref,1),b=pin(ref,2);if(a.x>=b.x||a.y!==b.y)throw Error('Resistor polarity geometry changed');
 await wire([a.x-140,a.y,a.x,a.y]);await port(net,a.x-140,a.y,180);
 await wire([b.x,b.y,b.x+140,b.y]);await port(net+'_MCU',b.x+140,b.y,0);
}
const sense=pin('U10',5);if(sense.x!==2150||sense.y!==500)throw Error('Supervisor geometry mismatch');
await wire([1660,500,pin('R17',1).x,500]);await port('VBUS_FUSED',1660,500,180);
await wire([pin('R17',2).x,500,1900,500,2020,500,2150,500]);
for(const ref of ['R18','C22']){const a=pin(ref,1),b=pin(ref,2);if(a.y<=b.y||a.x!==b.x)throw Error('Vertical passive orientation');await wire([a.x,500,a.x,a.y]);await wire([b.x,b.y,b.x,330]);}
await wire([1900,330,2020,330]);await port('GND',2020,330);
await wire([1960,500,1960,550]);await port('USB_VBUS_SENSE',1960,550,180);
for(const [n,ys]of [[3,580],[6,440]]){const p=pin('U10',n);await wire([p.x,p.y,2100,p.y,2100,ys]);await port('3V3',2100,ys,180);}
const out=pin('U10',1),gnd=pin('U10',2);if(out.y!==520||gnd.y!==480)throw Error('Supervisor output coordinates');
await wire([out.x,out.y,2400,out.y,2500,out.y]);await port('USB_VBUS_PRESENT',2500,out.y);
await wire([gnd.x,gnd.y,2300,gnd.y,2300,400]);await port('GND',2300,400);
const pullTop=pin('R19',1),pullBottom=pin('R19',2);await wire([pullTop.x,pullTop.y,2400,680]);await port('3V3',2400,680);await wire([pullBottom.x,pullBottom.y,2400,520]);
const capTop=pin('C21',1),capBottom=pin('C21',2);await wire([capTop.x,capTop.y,2600,600]);await port('3V3',2600,600);await wire([capBottom.x,capBottom.y,2600,400]);await port('GND',2600,400);
const cp=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(parts.U10.id)).find(p=>p.getState_PinNumber()==='4');
if(!cp||!await eda.sch_PrimitivePin.modify(cp,{noConnected:true}))throw Error('CT no-connect failed');
if(!await eda.sch_Document.save())throw Error('R5 USB page save failed');
return {beforeSource,parts,source:await eda.sys_FileManager.getDocumentSource(),netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('r5-usb-interface','JLCEDA')).text())};
