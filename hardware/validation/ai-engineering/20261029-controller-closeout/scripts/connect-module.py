"""Apply reviewed pin/net assignments with document guards and independent netlist readback."""
from pathlib import Path
import json,socket,sys
ROOT=Path(__file__).resolve().parents[1]
def execute(code):
 s=socket.socket(socket.AF_UNIX);s.settimeout(45);s.connect(str(Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());r=json.loads(s.makefile().readline());s.close();return r
PREFIX="""const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(doc?.uuid!=='8c7883d2e7a5118d'||doc?.parentProjectUuid!=='da0f3deddf6b4ffa81a00b0b085918dd')throw Error('wrong document');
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
"""
modules={
'controls':{'U1':{'20':'KEY_LEFT','21':'KEY_RIGHT','22':'KEY_VOICE','23':'KEY_DRAW','27':'BOOT_N'},'SW1':{'1':'KEY_LEFT','2':'KEY_LEFT','3':'GND','4':'GND'},'SW2':{'1':'KEY_RIGHT','2':'KEY_RIGHT','3':'GND','4':'GND'},'SW3':{'1':'KEY_VOICE','2':'KEY_VOICE','3':'GND','4':'GND'},'SW4':{'1':'KEY_DRAW','2':'KEY_DRAW','3':'GND','4':'GND'},'SW5':{'1':'BAT_NTC','2':'BAT_NTC','3':'GND','4':'GND'},'SW6':{'1':'BOOT_N','2':'BOOT_N','3':'GND','4':'GND'},'SW7':{'1':'MCU_EN','2':'MCU_EN','3':'GND','4':'GND'},'R10':{'1':'3V3','2':'KEY_LEFT'},'R11':{'1':'3V3','2':'KEY_RIGHT'},'R12':{'1':'3V3','2':'KEY_VOICE'},'R13':{'1':'3V3','2':'KEY_DRAW'},'R14':{'1':'3V3','2':'BOOT_N'}},

'usb-battery':{'F1':{'1':'USB_VBUS_RAW','2':'VBUS_FUSED'},'U9':{'1':'USB_D_PLUS','6':'USB_D_PLUS','3':'USB_D_MINUS','4':'USB_D_MINUS','2':'GND','5':'USB_VBUS_RAW'},'J2':{'1':'VBAT','2':'GND','3':'BAT_NTC'}},
'buckboost':{'U8':{'1':'3V3','2':'BUCK_L2','3':'GND','4':'BUCK_L1','5':'VSYS','6':'VSYS','7':'GND','8':'BUCK_VINA','9':'GND','10':'3V3','11':'GND'},'L1':{'1':'BUCK_L1','2':'BUCK_L2'},'R9':{'1':'VSYS','2':'BUCK_VINA'},'C17':{'1':'VSYS','2':'GND'},'C18':{'1':'3V3','2':'GND'},'C19':{'1':'3V3','2':'GND'}},
}
if __name__=='__main__':
 name=sys.argv[1];spec=modules[name];code=PREFIX+'const spec='+json.dumps(spec)+';for(const [ref,pins]of Object.entries(spec))for(const [pin,net]of Object.entries(pins))await connect(ref,pin,net);const saved=await eda.sch_Document.save();const readback=await netlist();const failures=[];for(const[ref,pins]of Object.entries(spec)){const c=Object.values(readback.components).find(c=>c.props.Designator===ref);for(const[pin,net]of Object.entries(pins))if(c?.pinInfoMap[pin]?.net!==net)failures.push({ref,pin,expected:net,actual:c?.pinInfoMap[pin]?.net});}return{saved,changes,failures,netlist:readback};'
 (ROOT/'scripts'/f'connect-{name}.js').write_text(code)
 r=execute(code);(ROOT/'snapshots'/f'connected-{name}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(r.get('type'),r.get('error'),str({k:v for k,v in r.get('result',{}).items() if k!='netlist'}));
 if r.get('type')!='result' or r['result']['failures']:raise SystemExit(1)
