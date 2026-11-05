if(identity.uuid!=='84f6d612d3f054de')throw Error('Wrong R5 P1');
const restore={file:'38-main-USB-matched-before-electrical-fixes-WIP.epro2',sha256:'47848435b5caa130c4d26f102111b9a6644f60029f310a16fe1b284004fde333'};
const before=await eda.sys_FileManager.getDocumentSource();
const parts=await eda.sch_PrimitiveComponent.getAll();
if(parts.some(c=>c.getState_Designator()==='R20'))throw Error('R20 already exists; inspect partial transaction');
const mcu=parts.find(c=>c.getState_PrimitiveId()==='df484fe6549e6b7c'&&c.getState_Designator()==='U1');
const amp=parts.find(c=>c.getState_PrimitiveId()==='f58532fa44fc6033'&&c.getState_Designator()==='U4');
if(!mcu||!amp)throw Error('Electrical baseline drift');
const gpio=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(mcu.getState_PrimitiveId())).find(p=>p.getState_PinNumber()==='9');
const g=JSON.parse(JSON.stringify(gpio));if(!g.noConnected||g.pinName!=='IO16'||g.x!==320||g.y!==1600)throw Error('GPIO16 not available');
let removed=0;
const source=before.split('\n').filter(line=>{
 if(!line.includes('||'))return true;
 const [h,b]=line.split('||');const head=JSON.parse(h),body=JSON.parse(b.replace(/\|$/,''));
 if(head.type==='LINE'&&head.id==='669ded055d9f465b'){
  if(body.lineGroup!=='28e272a51a9f9da2'||body.startX!==1670||body.startY!==-1005||body.endX!==1705||body.endY!==-1005)throw Error('Unexpected SD_MODE power branch');
  removed++;return false;
 }return true;
}).join('\n');
if(removed!==1)throw Error('SD_MODE branch not uniquely found');
if(!await eda.sys_FileManager.setDocumentSource(source))throw Error('Could not remove SD_MODE VSYS branch');
const freshGpio=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId('df484fe6549e6b7c')).find(p=>p.getState_PinNumber()==='9');
if(!await eda.sch_PrimitivePin.modify(freshGpio,{noConnected:false}))throw Error('GPIO16 NC removal failed');
for(const points of [[320,1600,300,1600],[1705,1005,1685,1005]])if(!await eda.sch_PrimitiveWire.create(points))throw Error('Control wire creation failed');
if(!await eda.sch_PrimitiveComponent.createNetPort('BI','AMP_EN',300,1600,180,false))throw Error('AMP_EN MCU port failed');
if(!await eda.sch_PrimitiveComponent.createNetPort('BI','AMP_SD',1685,1005,180,false))throw Error('AMP_SD amplifier port failed');
const r=await eda.sch_PrimitiveComponent.create({uuid:'0ed3a188f6dc430e909b53437144aa00',libraryUuid:'97be4eb72ce146b1b2c83b2b56b91851'},1600,850,undefined,0,false,true,true);
if(!r)throw Error('R20 creation failed');const rid=r.getState_PrimitiveId();
if(!await eda.sch_PrimitiveComponent.modify(rid,{designator:'R20',uniqueId:'packv03_r5_r20',name:'2.21k',otherProperty:{Value:'2.21k','Function':'MAX98357A SD_MODE series current limiting; GPIO16 low=shutdown'}}))throw Error('R20 identity failed');
let pins=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(rid)));
if(pins.find(p=>p.pinNumber==='1').x>pins.find(p=>p.pinNumber==='2').x){await eda.sch_PrimitiveComponent.modify(rid,{rotation:180});pins=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(rid)));}
if(pins.length!==2||pins.some(p=>p.pinType!=='Passive'||p.y!==850))throw Error('Unexpected R20 pin geometry');
for(const p of pins){const left=p.pinNumber==='1',x=p.x+(left?-30:30),net=left?'AMP_EN':'AMP_SD';
 if(!await eda.sch_PrimitiveWire.create([p.x,p.y,x,p.y]))throw Error('R20 wire failed');
 if(!await eda.sch_PrimitiveComponent.createNetPort('BI',net,x,p.y,left?180:0,false))throw Error('R20 port failed');
}
if(!await eda.sch_Document.save())throw Error('Amplifier correction save failed');
return {identity,restore,before,removed,R20:rid,pins,source:await eda.sys_FileManager.getDocumentSource(),netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('main-amplifier-correction','JLCEDA')).text()),drc:await eda.sch_Drc.check(true,false,true)};
