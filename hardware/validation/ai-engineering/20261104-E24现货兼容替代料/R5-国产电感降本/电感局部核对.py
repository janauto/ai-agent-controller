from pathlib import Path
import json, math
from shapely.geometry import box,Point,LineString,Polygon
from shapely.affinity import rotate,translate
root=Path('hardware/validation/ai-engineering'); batch=root/'20261029-pcb-layout-v03/closure/20261103-audio-crosstalk';out=root/'20261104-E24现货兼容替代料/R5-国产电感降本';data=json.loads((batch/'E24-bom-r5-withdraw-TH-check.json').read_text())['result']; read=json.loads((batch/'E24-bom-r4-hole05-reopen.json').read_text())['result'];mil=.0254
scales={'BUCK_L1':1,'BUCK_L2':-1};target={};skip={'6f06e8b10285e6b6','d0d1d0ddd2c39fbf'}; obstacles=[]
for row in data['source'].split('|\n'):
 if not row.strip():continue
 h,b=map(json.loads,row.split('||',1));kind=h['type'];name=b.get('netName','');shape=None
 if kind=='LINE' and b['layerId']==1 and h.get('id')not in skip:shape=LineString([(b['startX']*mil,b['startY']*mil),(b['endX']*mil,b['endY']*mil)]).buffer(b['width']*mil/2)
 if kind=='VIA':shape=Point(b['centerX']*mil,b['centerY']*mil).buffer(b['viaDiameter']*mil/2)
 if shape is not None:obstacles.append((h['id'],name,shape))
for group in read['pins']:
 if group['id']=='5ff18f440e616f28':continue
 for p in group['pins']:
  if p['layer']not in [1,12]:continue
  x,y=p['x']*mil,p['y']*mil
  if not(12<x<24 and 55<y<75):continue
  d=p['pad']
  if d[0]=='POLYGON':
   values=[v*mil for v in d[1]if isinstance(v,(int,float))];obstacles.append((p['primitiveId'],p['net'],Polygon(zip(values[::2],values[1::2]))));continue
  w,h=d[1:3];w,h=w*mil,h*mil
  if d[0]=='ELLIPSE':w=h=max(w,h)
  shape=translate(rotate(box(-w/2,-h/2,w/2,h/2),p['rotation'],origin=(0,0)),x,y);obstacles.append((p['primitiveId'],p['net'],shape))
for net,sign in scales.items():
 y=64+sign*1.85;pad=box(20.8-1.25,y-.75,20.8+1.25,y+.75);pts=[(17.885,64+sign*1.185),(18.55,y),(20.8,y)];trace=LineString(pts).buffer(.3);g=pad.union(trace);closest=sorted((g.distance(o),n,i)for i,n,o in obstacles if n!=net)[:5];target[net]={'center_mm':[20.8,y],'copper_pad_mm':[2.5,1.5],'trace_width_mm':.6,'points_mm':pts,'nearest_other_net':closest,'violations_below_0_152_mm':[x for x in closest if x[0]<.152]}
calc=[]
for vin in [1.8,2.4,2.7,3.0]:
 avg=.8*3.3/(.85*vin);ripple=vin*(1-vin/3.3)/(1.76*1.25);calc.append({'Vin_V':vin,'Iout_A':.8,'avg_A':round(avg,3),'peak_A':round(avg+ripple/2,3),'saturation_screen_A_with_20pct':round(1.2*(avg+ripple/2),3),'note':'Steady-state estimate; switch limit can prevent requested output.'})
report={'status':'offline only, not applied','source':'E24-bom-r5-withdraw-TH-check.json','manufacturer':'FXL v7 p5 p8 p27','tentative_pad_number_to_net':{'1':'BUCK_L1','2':'BUCK_L2'},'new_rotation_deg':90,'nominal_mount_center_mm':[20.8,64.0],'old_objects_to_replace':sorted(skip),'proposal':target,'steady_state_boost_estimates':calc,'estimation_assumptions':{'efficiency':.85,'inductance_uH':1.76,'oscillator_MHz':1.25},'loss_at_2A_rms_W':{'original_DCR_21.35mOhm':.0854,'new_DCR_58mOhm':.232},'unverified':['temperature at sustained load','transient and EMI','native DRC and manufactured pads','actual battery lower cutoff and simultaneous system load']};(out/'L1-两条开关线与损耗核对.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print([(k,v['nearest_other_net'][0],len(v['violations_below_0_152_mm']))for k,v in target.items()]);print(calc)
