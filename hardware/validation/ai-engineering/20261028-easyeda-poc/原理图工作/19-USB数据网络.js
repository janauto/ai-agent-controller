const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(d?.uuid!=='8c7883d2e7a5118d')throw Error('目标图页不匹配');
const f=await eda.sch_ManufactureData.getNetlistFile('controller','JLCEDA');const n=JSON.parse(await f.text());
const j=Object.values(n.components).find(x=>x.props.Designator==='J1');
if(j?.props['Manufacturer Part']!=='USB4105-GF-A-120')throw Error('连接器型号不匹配');
const spec={'A6':['Dp1','USB_D_PLUS'],'B6':['Dp2','USB_D_PLUS'],'A7':['Dn1','USB_D_MINUS'],'B7':['Dn2','USB_D_MINUS']};
for(const [num,[name]] of Object.entries(spec)) if(j.pinInfoMap[num]?.name!==name || j.pinInfoMap[num]?.net) throw Error('引脚不匹配或已有连接 '+num);
const c=(await eda.sch_PrimitiveComponent.getAll()).find(x=>x.getState_Designator()==='J1');const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());let done=[];
for(const [num,[name,net]] of Object.entries(spec)) {const p=pins.find(x=>x.pinNumber===num);const v={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[p?.rotation];if(!v)throw Error('引脚或旋转有误 '+num);const x=p.x+v[0]*20,y=p.y+v[1]*20;if(!await eda.sch_PrimitiveWire.create([p.x,p.y,x,y],net))throw Error('连线失败 '+num);if(!await eda.sch_PrimitiveComponent.createNetPort('BI',net,x,y,p.rotation,false))throw Error('端口失败 '+num);done.push('J1.'+num+'='+net)}
return {done,saved:await eda.sch_Document.save()};
