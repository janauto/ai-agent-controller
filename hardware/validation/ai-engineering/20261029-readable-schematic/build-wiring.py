from pathlib import Path
import json,collections
R=Path(__file__).resolve().parent
s=json.loads((R/'positioned.json').read_text())['result'];expected=json.loads((R/'expected-nets.json').read_text())
pins={(d['ref'],str(p['pinNumber'])):p for d in s['devices']for p in d['pins']};used=set();wires=[];marks=[]
def pt(r,n):
 p=pins[r,str(n)];return [round(p['x'],4),round(p['y'],4)]
def add(net,*ps):
 out=[]
 for p in ps:
  p=list(p)
  if not out or p!=out[-1]:out.append(p)
 for a,b in zip(out,out[1:]):
  assert a[0]==b[0]or a[1]==b[1],(net,a,b)
  if a!=b:wires.append({'net':net,'line':a+b})
def link(r,n,*via):
 key=(r,str(n));used.add(key);add(expected[r][str(n)],pt(r,n),*via)
def mark(net,x,y,rotation=0,kind=None):
 kind=kind or ('Ground'if net=='GND'else'Power'if net in ['3V3','VSYS','VBAT','USB_VBUS_RAW','VBUS_FUSED']else'Port')
 q={'net':net,'x':x,'y':y,'rotation':rotation,'kind':kind}
 if q not in marks:marks.append(q)
def bank(refs,top,bottom,net):
 xs=[pt(r,1)[0]for r in refs]
 for r in refs:
  assert expected[r]['1']==net and expected[r]['2']=='GND'
  link(r,1,[pt(r,1)[0],top]);link(r,2,[pt(r,2)[0],bottom])
 add(net,[min(xs),top],[max(xs),top]);add('GND',[min(xs),bottom],[max(xs),bottom]);mark(net,min(xs),top);mark('GND',min(xs),bottom)
def switch(r,net,top,bottom):
 for n in ['1','2']:link(r,n,[pt(r,n)[0],top])
 add(net,[pt(r,1)[0],top],[pt(r,2)[0],top])
 for n in ['3','4']:link(r,n,[pt(r,n)[0],bottom])
 add('GND',[pt(r,3)[0],bottom],[pt(r,4)[0],bottom]);mark('GND',pt(r,3)[0],bottom)
# Main controller: local bypass bank, reset RC and two service switches.
bank(['C7','C8'],1780,1690,'3V3');link('U1',2,[270,1670],[270,1780],[130,1780])
link('R6',1,[130,1550]);mark('3V3',130,1550);link('R6',2,[130,1470]);link('C16',1,[130,1470]);link('C16',2,[130,1370]);mark('GND',130,1370)
switch('SW7','MCU_EN',1470,1370);add('MCU_EN',[130,1470],[260,1470]);mark('MCU_EN',190,1470)
link('R14',1,[560,1860]);mark('3V3',560,1860);link('R14',2,[560,1770]);switch('SW6','BOOT_N',1770,1680);mark('BOOT_N',540,1770,180)
for i,n in enumerate(['17','18','19','20','21','22','23']):
 x,y=pt('U1',n);yy=1310+i*20;link('U1',n,[x,yy],[650,yy]);mark(expected['U1'][n],650,yy,0)
# USB input protection: fuse, TVS, then named power path to the charger.
link('F1',1,[910,1840]);mark('USB_VBUS_RAW',910,1840,180)
link('F1',2,[1100,1840]);link('D1',1,[1060,1840]);mark('VBUS_FUSED',1100,1840)
link('D1',2,[1060,1740]);mark('GND',1060,1740)
for r in ['R7','R8']:
 x,y=pt(r,1);link(r,1,[x,1550]);mark(expected[r]['1'],x,1550,90)
 x,y=pt(r,2);link(r,2,[x,1460]);mark('GND',x,1460)
bank(['C9'],1530,1450,'VBUS_FUSED');link('U5','A2',[1200,1445],[1200,1530],[1250,1530])
bank(['C10'],1480,1360,'VSYS');link('U5','B2',[990,1445],[990,1480],[930,1480])
bank(['C11'],1420,1350,'VBAT')
link('R4',1,[1320,1600]);mark('3V3',1320,1600);link('R4',2,[1320,1500]);mark('CHG_INT',1320,1500)
switch('SW5','BAT_NTC',1340,1260);mark('BAT_NTC',1300,1340,180)
# Buck-boost: input capacitors, inductor, input enable, VINA RC and output bank.
bank(['C17','C4','C6'],1720,1610,'VSYS');link('U8',5,[1690,1650],[1690,1720],[1500,1720]);link('U8',6,[1710,1620],[1710,1650])
link('L1',1,[1720,1780],[1720,1670]);link('U8',4,[1720,1670]);link('L1',2,[1860,1780],[1860,1670]);link('U8',2,[1860,1670])
link('R9',1,[1470,1570],[1470,1720],[1500,1720]);link('R9',2,[1690,1570],[1690,1640]);link('U8',8,[1690,1640]);link('C20',1,[1660,1570]);link('C20',2,[1660,1480]);mark('GND',1660,1480)
bank(['C18','C19','C5'],1700,1550,'3V3');link('U8',1,[1890,1650],[1890,1700],[1940,1700]);link('U8',10,[1890,1630],[1890,1650])
for n in ['3','9','11']:link('U8',n,[1870,pt('U8',n)[1]],[1870,1500])
mark('GND',1870,1500)
# IMU: two local bypass branches and shared pull-up supply.
bank(['C1'],1080,970,'3V3');link('U2',5,[260,990],[260,1080],[150,1080])
bank(['C2'],1010,910,'3V3');link('U2',8,[460,970],[460,1010],[540,1010]);link('U2',12,[540,1010])
for r in ['R1','R2']:link(r,1,[pt(r,1)[0],1160])
add('3V3',[500,1160],[600,1160]);mark('3V3',500,1160)
link('R1',2,[500,1030]);link('U2',14,[500,1030]);mark('I2C_SDA',500,1030)
link('R2',2,[600,1020]);link('U2',13,[600,1020]);mark('I2C_SCL',600,1020)
# Microphone: supply bypass, select grounding and DATA pull-down.
bank(['C3'],1110,1010,'3V3');link('U3',5,[965,1110],[850,1110])
link('U3',2,[1050,990],[1050,910]);link('U3',3,[965,910],[1050,910]);mark('GND',965,910)
link('U3',6,[1210,1000]);link('R3',1,[1210,1000]);mark('MIC_DOUT',1210,1000)
link('R3',2,[1210,890]);mark('GND',1210,890)
# Amplifier: adjacent bypass and connected BTL speaker.
bank(['C14','C15'],1170,1080,'VSYS')
for n in ['4','7','8']:link('U4',n,[1670,pt('U4',n)[1]],[1670,1170],[1610,1170])
link('R5',1,[1570,1010]);mark('VSYS',1570,1010);link('R5',2,[1570,910]);mark('PA_GAIN',1570,910)
link('U4',9,[1900,965],[1900,955],pt('J3',1));used.add(('J3','1'))
link('U4',10,[1920,975],[1920,965],pt('J3',2));used.add(('J3','2'))
# Haptic: REG bypass separate from VDD; BTL output to connector.
bank(['C13'],620,540,'3V3');link('U6',10,[450,490],[450,620],[220,620]);link('U6',6,[450,450],[450,490])
link('U6',1,[250,490],[250,530],[140,530]);link('C12',1,[140,530]);link('C12',2,[140,440]);mark('GND',140,440)
link('U6',7,[480,460],[480,465],pt('J4',1));used.add(('J4','1'))
link('U6',9,[500,480],[500,475],pt('J4',2));used.add(('J4','2'))
# Four external switches, shown as complete pull-up + switch + ground circuits.
for i in range(1,5):
 sw='SW'+str(i);rr='R'+str(i+9);net=expected[sw]['1'];x=pt(rr,1)[0]
 link(rr,1,[x,620]);mark('3V3',x,620);link(rr,2,[x,510]);switch(sw,net,510,400);mark(net,x-20,510,180)
# Remaining pins: short cross-block signal labels and conventional power/ground symbols.
for (ref,n),p in pins.items():
 net=expected[ref][n]
 if not net or (ref,n)in used:continue
 x,y=pt(ref,n);dx,dy={0:(1,0),90:(0,1),180:(-1,0),270:(0,-1)}[p['rotation']];xx=x+20*dx;yy=y+20*dy
 link(ref,n,[xx,yy]);kind='Ground'if net=='GND'else'Power'if net in ['3V3','VSYS','VBAT','USB_VBUS_RAW','VBUS_FUSED']else'Port'
 rotation=(p['rotation']-270)%360 if kind=='Ground'else(p['rotation']-90)%360 if kind=='Power'else p['rotation']
 mark(net,xx,yy,rotation,kind)
# Remove exact duplicate segments, preserving task geometry.
unique={}
for w in wires:
 a,b=w['line'][:2],w['line'][2:];key=(w['net'],tuple(sorted([tuple(a),tuple(b)])));unique[key]=w
wires=list(unique.values())
(R/'wiring-plan.json').write_text(json.dumps({'wires':wires,'marks':marks},ensure_ascii=False,indent=2))
code="""if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='8c7883d2e7a5118d')throw Error('wrong');
const plan=PLAN;const existing=await eda.sch_PrimitiveWire.getAll();if(existing.length)throw Error('Unexpected existing wires; inspect before replay');
for(const w of plan.wires)await eda.sch_PrimitiveWire.create(w.line,w.net);
for(const m of plan.marks){if(m.kind==='Port')await eda.sch_PrimitiveComponent.createNetPort('BI',m.net,m.x,m.y,m.rotation,false);else await eda.sch_PrimitiveComponent.createNetFlag(m.kind,m.net,m.x,m.y,m.rotation,false);}
return{wires:plan.wires.length,markers:plan.marks.length,saved:await eda.sch_Document.save()};""".replace('PLAN',json.dumps({'wires':wires,'marks':marks}))
(R/'draw-wiring.js').write_text(code)
print('planned',len(wires),'wire segments',len(marks),'markers')
