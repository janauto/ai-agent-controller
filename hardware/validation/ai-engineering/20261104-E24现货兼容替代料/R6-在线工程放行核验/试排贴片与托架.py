from pathlib import Path
from shapely.geometry import box
from shapely.affinity import translate
from shapely.ops import unary_union
import json, math, itertools
from matplotlib.patches import Polygon
import matplotlib.pyplot as plt
import numpy as np
R=Path('hardware/validation/ai-engineering/20261104-E24现货兼容替代料/R6-在线工程放行核验');exec((R.parent/'R5-国产电感降本'/'贴片位置筛查.py').read_text().split('# Compare explicitly')[0]);trials=[];step=.25;displacements=sorted([(round(i*step,2),round(j*step,2))for i in range(-12,13)for j in range(-12,13)],key=lambda p:(math.hypot(*p),abs(p[0]),abs(p[1])));limit=box(.25,0,23.75,94.5)
for q in solutions:
 if q[7]!=-90 or q[5]>.61 or q[11].bounds[1]<48.65:continue
 moving=q[9];unchanged=[g for n,g in bodies.items() if n not in moving];package=unary_union([q[11]]+q[12]);available={}
 for name in moving:
  original=bodies[name]; candidate=[]
  for dx,dy in displacements:
   g=translate(original,dx,dy)
   if not limit.covers(g) or package.distance(g)<.5 or any(gg.distance(g)<.5 for gg in unchanged):continue
   candidate.append((dx,dy,g))
   if len(candidate)>=18:break
  available[name]=candidate
 if any(not opts for opts in available.values()):
  if abs(q[5]-.4)<.01 and q[6]<54.26:print(q[6],{k:len(v)for k,v in available.items()})
  continue
 order=sorted(moving,key=lambda name:len(available[name]));states=[(0,[])];
 for name in order:
  nextstates=[]
  for cost,places in states:
   for dx,dy,g in available[name]:
    if any(g.distance(pg)<.5 for _,_,_,pg in places):continue
    nextstates.append((cost+math.hypot(dx,dy),places+[(name,dx,dy,g)]))
  states=sorted(nextstates,key=lambda opt:opt[0])[:20]
 if states:trials.append((len(moving),states[0][0],q[4],q,states[0][1]))
trials.sort(key=lambda row:row[:3]);res={'result':'no solution in local sampled set','native_applied':False}
if trials:
 count,cost,hits,q,places=trials[0];res={'result':'2D component screening only','native_applied':False,'study_count':len(trials),'mouth_x_mm':q[5],'mouth_y_mm':q[6],'rotation_deg':q[7],'body_bottom_Y_mm':q[11].bounds[1],'copper_nets_at_J2':q[10],'moved_refs':[{'ref':name,'dx_mm':dx,'dy_mm':dy}for name,dx,dy,g in places],'sum_displacement_mm':round(cost,3),'checks':['All moved geometries 0.5 mm clearance to fixed model outlines/copper pads and each other','Body above nominal tray edge + 0.55 mm at board Y=48.65; needs local height relief, left-facing mating mouth','Actual plug/harness tolerance, power routing and final native DRC pending']};fig, ax=plt.subplots(figsize=(8,6));ax.axhline(50.5,ls='--',color='#637995');ax.axvline(0,color='black');moved={n:g for n,dx,dy,g in places}
 for name,g in bodies.items():
  if not g.intersects(box(0,48,16,66)):continue
  if name in moved:ax.add_patch(Polygon(np.array(g.envelope.exterior.coords),fill=False,edgecolor='#aa7777',linestyle=':'))
  g=moved.get(name,g);ax.add_patch(Polygon(np.array(g.envelope.exterior.coords),facecolor='#fdd8a1' if name in moved else '#d5dce0',edgecolor='#657183'));ax.text(g.centroid.x,g.centroid.y,name,ha='center',va='center',fontsize=8)
 ax.add_patch(Polygon(np.array(q[11].exterior.coords),color='#93c9b4',alpha=.7));
 for land in q[12]:ax.add_patch(Polygon(np.array(land.exterior.coords),color='#e18a3d'))
 ax.annotate('Mating direction',xy=(-.6,q[6]),xytext=(1,q[6]+1.2),arrowprops={'arrowstyle':'->'},fontsize=8);ax.set(xlim=(-1,16),ylim=(48,66),aspect='equal',xlabel='Board X / mm',ylabel='Board Y / mm',title='Side-entry candidate | local placement only');fig.text(.09,.015,'Orange parts: proposed relocation   Dotted: original position   Shell, plug and rewiring pending',fontsize=9);fig.tight_layout(rect=(0,.03,1,1));fig.savefig(R/'J2-向左插拔局部排布.png',dpi=160);plt.close(fig)
(R/'J2-向左插拔局部排布.json').write_text(json.dumps(res,ensure_ascii=False,indent=2));print(res)
