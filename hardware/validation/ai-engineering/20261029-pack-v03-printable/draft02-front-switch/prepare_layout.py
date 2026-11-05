from pathlib import Path
import json,numpy as np
P=Path(__file__).resolve().parent;old=P.parent/'20261029-pcb-envelope-v02';d=json.loads((old/'layout-v02.json').read_text());d['revision']='PACK-V0.3';b=d['boards'];cs=d['components'];refs={v['ref']:v for v in cs}
# Preserve primary board and module pose; reroute mechanical forces, not RF traces.
for name,c in [('KEY_L',[-8,102.5,15.8]),('KEY_R',[8,102.5,15.8]),('KEY_V',[0,79,4.5])]:b[name].update(size=[7.8,6.8,.8],center=c,matrix=np.eye(3).tolist())
for p in cs:
 if p['board']!='MAIN':
  bd=b[p['board']];T=np.array(bd['matrix']);p['center']=(np.array(bd['center'])+T@np.array([0,0,bd['size'][2]/2+p['body_mm'][2]/2])).tolist();p['matrix']=T.tolist()
for ref,x,y,side in [('U3',-8,71,'A'),('C3',-9,68,'B'),('R3',-5,70,'B'),('SW5',-7,53,'B'),('SW7',7,53,'B')]:
 p=refs[ref];p.update(side=side,local_xy=[x,y-49.75],center=[x,y,-6.8+(1 if side=='A'else -1)*(.6+p['body_mm'][2]/2)])
d['antenna']={'center':[0,100.05,-4.65],'body_mm':[18,6.5,3.1],'matrix':np.eye(3).tolist(),'ref':'RF_ANTENNA','clearance_mm':15,'note':'保守末端6.5mm天线体；正式禁布按原厂封装，馈电侧主板不计外来物'}
d['rf_status']='正在验证';d['harness']=[];d['mechanical']={};(P/'layout-v03.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
