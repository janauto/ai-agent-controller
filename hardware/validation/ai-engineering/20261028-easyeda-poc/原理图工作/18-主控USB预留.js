const d = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (d?.uuid !== '8c7883d2e7a5118d') throw Error('目标图页不匹配');
const f = await eda.sch_ManufactureData.getNetlistFile('controller','JLCEDA');
const n = JSON.parse(await f.text());
const item = Object.values(n.components).find(x => x.props.Designator === 'U1');
if (!item || item.props['Manufacturer Part'] !== 'ESP32-S3-WROOM-1-N8R8') throw Error('主控不匹配');
const specs = {'13':'USB_D_MINUS','14':'USB_D_PLUS'};
for (const [p,net] of Object.entries(specs)) if (item.pinInfoMap[p]?.net) throw Error('引脚已有网络，先人工核对：'+p);
const c = (await eda.sch_PrimitiveComponent.getAll()).find(x => x.getState_Designator()==='U1');
const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
let created=[];
for (const [num,net] of Object.entries(specs)) {
  const p=pins.find(x=>x.pinNumber===num); if (!p) throw Error('缺引脚 '+num);
  const v={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[p.rotation]; if(!v)throw Error('不支持的旋转角');
  const x=p.x+v[0]*20,y=p.y+v[1]*20;
  if(!await eda.sch_PrimitiveWire.create([p.x,p.y,x,y],net)) throw Error('连线失败 '+num);
  if(!await eda.sch_PrimitiveComponent.createNetPort('BI',net,x,y,p.rotation,false)) throw Error('网络端口失败 '+num);
  created.push('U1.'+num+'='+net);
}
return {created,saved:await eda.sch_Document.save()};
