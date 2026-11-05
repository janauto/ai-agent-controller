from pathlib import Path
import numpy as np
from shapely.geometry import box,LineString,Point
from shapely.ops import unary_union
from shapely.affinity import rotate,translate
from shapely.strtree import STRtree
import json
out=Path('hardware/validation/ai-engineering/20261104-E24现货兼容替代料/R5-国产电感降本');exec((out/'电感局部核对.py').read_text().split('for net,sign in scales.items():')[0]); tree=STRtree([g for _,n,g in obstacles]); solutions=[];clean_pads=0; screened=0
for angle in (90,270,0,180):
 for x in np.arange(19.3,21.71,.1):
  for y in np.arange(62.5,65.51,.1):
   angle_r=math.radians(angle);body=translate(rotate(box(-1.7,-1.35,1.7,1.35),angle,origin=(0,0)),x,y)
   if body.bounds[2]>23.75:continue
   proposals={};valid=True;paths=[];minimum=10
   for net,sig in scales.items():
    cx=x+sig*1.05*math.cos(angle_r);cy=y+sig*1.05*math.sin(angle_r);land=translate(rotate(box(-.55,-1.25,.55,1.25),angle,origin=(0,0)),cx,cy);valid&=not any(obstacles[i][1]!=net and obstacles[i][2].distance(land)<.16 for i in tree.query(land.buffer(.16)))
    proposals[net]=(cx,cy,land)
   screened+=1
   if not valid:continue
   clean_pads+=1
   for net,sig in scales.items():
    cx,cy,land=proposals[net];start=(17.885,64+sig*1.185);dx=cx-start[0];dy=cy-start[1];delta=min(abs(dx),abs(dy));sx=math.copysign(delta,dx);sy=math.copysign(delta,dy);best=None
    for mid in [(start[0]+sx,start[1]+sy),(cx-sx,cy-sy)]:
     pts=[start,mid,(cx,cy)];g=LineString(pts).buffer(.3).union(land);gap=min([g.distance(obstacles[i][2]) for i in tree.query(g.buffer(1)) if obstacles[i][1]!=net]+[1.0]);
     if best is None or gap>best[0]:best=(gap,pts,g)
    minimum=min(minimum,best[0]);paths.append(best)
   minimum=min(minimum,paths[0][2].distance(paths[1][2]));
   if minimum>=.16:solutions.append({'x':round(x,2),'y':round(y,2),'rotation_deg':angle,'min_other_copper_mm':round(minimum,3),'points':[p[1]for p in paths]})
solutions.sort(key=lambda p:(math.hypot(p['x']-20.8,p['y']-64),-p['min_other_copper_mm']));report={'native_applied':False,'positions':screened,'clear_pad_pairs':clean_pads,'clear_pad_and_trace_pairs':len(solutions),'first_candidates':solutions[:5],'screen':'Two 0.60 mm top-layer 45-degree routes, no additional vias. Conservative 0.16 mm to static top copper other than 2 removed original end segments. Final body/silk/return and pour require native check.'};(out.parent/'R6-在线工程放行核验/FTC-厂图焊盘避让试算.json').write_text(json.dumps(report,indent=2));print({k:v for k,v in report.items()if k!='first_candidates'});print(solutions[:1])
