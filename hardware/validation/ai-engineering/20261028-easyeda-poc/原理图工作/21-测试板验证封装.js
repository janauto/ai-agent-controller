const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d?.uuid!=='bf4ee2083ee0f429')throw Error('不是隔离测试PCB');
if((await eda.pcb_PrimitiveComponent.getAllPrimitiveId()).length)throw Error('测试板不是空板，先核对，禁止重复创建');
const specs=[['USB4105-GF-A','C5184243',3000],['SM03B-SRSS-TB','C160403',4000],['SM02B-SRSS-TB','C160402',5000]];let out=[];
for(const [term,id,x] of specs){let dev=(await eda.lib_Device.search(term,undefined,undefined,undefined,10,1)).find(c=>c.supplierId===id);if(!dev)throw Error('未找到 '+id);let c=await eda.pcb_PrimitiveComponent.create(dev,1,x,3000,0,false);if(!c)throw Error('创建失败 '+id);let pid=c.getState_PrimitiveId();let pads=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(pid);out.push({part:dev.name,id,primitive:pid,footprint:c.getState_Footprint(),pads})}
return out;
