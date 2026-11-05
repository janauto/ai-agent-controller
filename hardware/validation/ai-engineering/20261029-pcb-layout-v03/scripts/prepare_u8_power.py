import pathlib,json,math
P=pathlib.Path.cwd()/'hardware/validation/ai-engineering/20261029-pcb-layout-v03';d=json.loads((P/'snapshots/u8-footprint-main-reopened-after-reload.json').read_text())['result'];dv={v['component']['designator']:v for v in d['devices']}
def pad(ref,n):
 p=next(v for v in dv[ref]['pads']if v['padNumber']==str(n));return[p['x']*.0254,p['y']*.0254]
lines=[];vias=[]
def route(net,pts,width=.2,layer=1,label=''):
 for a,b in zip(pts,pts[1:]):
  if math.dist(a,b)>1e-5:lines.append({'net':net,'layer':layer,'width':width,'a':a,'b':b,'label':label})
def via(net,x,y):vias.append({'net':net,'xy':[x,y],'drill':.3,'diameter':.6})
y1=pad('U8',4)[1];y2=pad('U8',2)[1]
route('BUCK_L1',[pad('U8',4),[14.25,y1]],.2,label='switch neck')
route('BUCK_L1',[[14.25,y1],[15.5,y1],[16.1883,61.6839],pad('L1',1)],.6,label='short switch loop')
route('BUCK_L2',[pad('U8',2),[14.25,y2]],.2,label='switch neck')
route('BUCK_L2',[[14.25,y2],[15.5,y2],[16.1807,59.3141],pad('L1',2)],.6,label='short switch loop')
route('GND',[pad('U8',3),pad('U8',11)],.25,label='PGND to EP')
route('GND',[pad('U8',7),[12,pad('U8',7)[1]]],.25,label='PS/SYNC ground')
route('GND',[pad('U8',9),[12,pad('U8',9)[1]]],.25,label='signal ground to EP')
route('GND',[[11.75,61.8],[11.75,62.7]],.25,label='EP finger outside paste')
route('GND',[[12.25,61.8],[12.25,62.5],[12.45,62.7]],.25,label='EP finger outside paste')
via('GND',11.75,62.7);via('GND',12.45,62.7)
route('VSYS',[pad('U8',5),[13.9,pad('U8',5)[1]],[14.6,62.1959],pad('C17',1)],.2,label='input neck')
route('VSYS',[pad('U8',6),[pad('U8',6)[0],62.1]],.2,label='EN input neck')
route('VSYS',[[pad('U8',6)[0],62.1],[pad('U8',6)[0],63.4],[13.55,63.4],[14.55,62.4],pad('C17',1)],.4,label='input/EN branch')
route('3V3',[pad('U8',1),[13.75,59.1455],[14.0005,58.895],pad('C18',1)],.2,label='output neck')
route('3V3',[pad('C18',1),[15.2,58.6003]],.5,label='output cap interconnect')
via('3V3',15.2,58.6003)
route('3V3',[pad('U8',10),[10.099,58.994],[10.099,57.8993]],.2,label='FB to output cap')
route('3V3',[pad('C19',1),[10.099,56.7]],.4,label='output cap interconnect')
via('3V3',10.099,56.7)
route('3V3',[[15.2,58.6003],[11.9993,58.6003],[10.099,56.7]],.6,2,'output cap interconnect')
route('GND',[pad('C19',2),[12.1006,58.6506],[12.25,58.8],[12.25,59.4]],.25,label='output return to EP')
route('GND',[pad('C18',2),[14.4993,56.5988],[15.2,57.2995]],.4,label='output return')
via('GND',15.2,57.2995)
route('GND',[pad('C17',2),[13.3,64.3992]],.4,label='input return')
via('GND',13.3,64.3992)
route('BUCK_VINA',[pad('U8',8),[9.599,60.4952],[9.2027,60.0989],pad('C20',1)],.2,label='filtered supply')
route('BUCK_VINA',[pad('R9',2),pad('C20',1)],.2,label='filter resistor to capacitor')
route('GND',[pad('C20',2),[9.75,61.501]],.2,label='VINA return')
via('GND',9.75,61.501)
plan={'units':'mm','source_snapshot':'u8-footprint-main-reopened-after-reload.json','scope':'U8 local power only; global rails and ground plane remain incomplete','lines':lines,'vias':vias}
(P/'snapshots/u8-power-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2));print(len(lines),'segments',len(vias),'vias')
