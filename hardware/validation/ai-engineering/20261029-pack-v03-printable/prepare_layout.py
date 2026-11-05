from pathlib import Path
import json,numpy as np
P=Path(__file__).resolve().parent;old=P.parent/'20261029-pcb-envelope-v02';d=json.loads((old/'layout-v02.json').read_text());d['revision']='PACK-V0.3';b=d['boards'];cs=d['components'];refs={v['ref']:v for v in cs}
# Preserve primary board and module pose; reroute mechanical forces, not RF traces.
for name,c in [('KEY_L',[-6.5,102.0,14.0]),('KEY_R',[6.5,102.0,14.0]),('KEY_V',[0,77.8,3.4])]:b[name].update(size=[7.8,6.8,.8],center=c,matrix=np.eye(3).tolist())
for name in ['KEY_L','KEY_R']:b[name]['matrix']=json.loads((old/'layout-v02.json').read_text())['boards'][name]['matrix']
for p in cs:
 if p['board']!='MAIN':
  bd=b[p['board']];T=np.array(bd['matrix']);p['center']=(np.array(bd['center'])+T@np.array([0,0,bd['size'][2]/2+p['body_mm'][2]/2])).tolist();p['matrix']=T.tolist()
for ref,x,y,side in [('U3',-8,71,'A'),('C3',-5.5,66.5,'B'),('R3',-3.5,69.5,'B'),('SW5',-7,53,'B'),('SW7',7,53,'B'),('R1',3,70,'B'),('R2',6,70,'B'),('C1',-6,73,'A'),('C5',2.5,72.2,'A'),('C2',5,76,'A'),('C6',5,73,'A'),('R4',-4,75,'A'),('R5',8,74.5,'A'),('C15',8,72,'B'),('F1',-5,12.5,'A'),('U9',5.5,12.5,'A'),('R7',-8,76,'A'),('R8',8,76,'A')]:
 p=refs[ref];p.update(side=side,local_xy=[x,y-49.75],center=[x,y,-6.8+(1 if side=='A'else -1)*(.6+p['body_mm'][2]/2)])
d['antenna']={'center':[0,100.05,-5.7],'body_mm':[18,6.5,1.0],'matrix':np.eye(3).tolist(),'ref':'RF_ANTENNA','clearance_mm':15,'note':'原厂图10-1天线为6mm长0.8mm厚PCB；保守用6.5mm长1.0mm厚，主体屏蔽罩3.1mm不覆盖天线段；正式禁布按原厂封装，馈电侧主板不计外来物'}
d['mounting_holes']=[{'center':[x,y],'diameter':2.2,'keepout_radius':2.5} for x,y in [(-7,17),(7,17),(0,75.0)]]
d['main_origin']='DXF以主板包围盒左下角为XY零点：x=global_x+12，y=global_y−2.5；全局PCB中面z=−6.8；CSV直接列出全局与DXF坐标。'
d['rf_status']='目标15mm；同版本实际几何结果见assembly-check.json，RF性能未测试';d['harness']=[];d['mechanical']={'stage': 'FDM_fit_study_not_manufacturing_release', 'main_thickness_mm': 1.2, 'support_stations_global_y': [17, 47, 75], 'wire_envelope_diameter_mm': 1.2, 'routing_slot_diameter_mm': 1.8, 'key_motion_samples': 'top/draw:0.3mm; voice:1.5deg; physical trigger/overtravel not validated'};d['height_limits']={'MAIN_A_lower_y2p5_53': 1.5, 'MAIN_A_upper_y53_97': 4.5, 'MAIN_B_general': 1.5, 'MAIN_B_USB_pocket_y2p5_16': 4, 'MAIN_total_upper': 7.2, 'wire_channel': [1.8, 1.8]};(P/'layout-v03.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
