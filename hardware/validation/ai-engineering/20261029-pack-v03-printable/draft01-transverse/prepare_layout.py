from pathlib import Path
import json,numpy as np
P=Path(__file__).resolve().parent;old=P.parent/'20261029-pcb-envelope-v02';d=json.loads((old/'layout-v02.json').read_text());d['revision']='PACK-V0.3';b=d['boards'];cs=d['components'];refs={v['ref']:v for v in cs}
b['MAIN'].update(size=[24,106,1.2],center=[0,55.5,-5.7],outline_xy_global=[[-10,2.5],[10,2.5],[12,12],[12,108.5],[-7.5,108.5],[-7.5,89],[-12,89],[-12,12]])
for p in cs:
 if p['board']=='MAIN':p['center'][2]+=1.1;p['local_xy']=[p['center'][0],p['center'][1]-55.5]
p=refs['U1'];p.update(center=[-1.25,98.5,-7.85],matrix=[[0,-1,0],[1,0,0],[0,0,1]],side='B',local_xy=[-1.25,43],note='旋转90度转到B面；天线朝-X，保守6.5mm天线段位于板外')
for name,c in [('KEY_L',[-6.5,103.2,14.0]),('KEY_R',[12,106.3,-10])]:b[name].update(size=[7.8,6.8,.8],center=c)
# Voice switch approaches the keycap on its existing normal; lateral shift stays beneath cap.
v=b['KEY_V'];T=np.array(v['matrix']);anchor=np.array([0,90,12.9994]);v.update(size=[7.8,6.8,.8],center=(anchor-2.5*T[:,2]+[1.5,0,0]).tolist())
for p in cs:
 if p['board']!='MAIN':
  bd=b[p['board']];T=np.array(bd['matrix']);p['center']=(np.array(bd['center'])+T@np.array([0,0,bd['size'][2]/2+p['body_mm'][2]/2])).tolist()
# Upper shoulder copper corridor; relocate all free parts below antenna 15mm envelope.
for ref,x,y,side in [('U3',-8,71,'A'),('C3',-9,68,'B'),('R3',-5,70,'B'),('R1',3,73,'B'),('R2',6,73,'B'),('C1',-6,70,'B'),('C2',-3,70,'B'),('C5',0,72,'A'),('C6',3,72,'A'),('R4',-3,72.5,'A'),('C15',9,72,'A')]:
 p=refs[ref];p.update(side=side,local_xy=[x,y-55.5],center=[x,y,-5.7+(1 if side=='A'else -1)*(.6+p['body_mm'][2]/2)])
d['antenna']={'center':[-10.75,98.5,-7.85],'body_mm':[6.5,18,3.1],'matrix':np.eye(3).tolist(),'ref':'RF_ANTENNA','clearance_mm':15,'note':'保守天线包络；宿主模块馈电侧不属于外部导体检查对象'}
d['rf_status']='正在验证';d['harness']=[];d['mechanical']={};(P/'layout-v03.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
