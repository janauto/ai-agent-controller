"""Compare the manufacturer's SMT land pattern to native R4 pad and outline geometry. Units mm."""
from pathlib import Path
from collections import defaultdict
import json, zipfile, math
import numpy as np
from shapely.geometry import box, Point, LineString
from shapely.affinity import rotate,translate
from shapely.ops import unary_union
from shapely.strtree import STRtree
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
base=Path('hardware/validation/ai-engineering'); root=base/'20261104-E24现货兼容替代料'; out=root/'R5-国产电感降本'; evidence=base/'20261029-pcb-layout-v03/closure/20261103-audio-crosstalk'; recovered=json.loads((evidence/'E24-bom-r5-withdraw-TH-check.json').read_text())['result']; pins=json.loads((evidence/'E24-bom-r4-hole05-reopen.json').read_text())['result']['pins']; mm=.0254
source=next((root/'R4-麦克风现货改版').glob('*HOLD.epro2'))
with zipfile.ZipFile(source) as archive: document=archive.read(next(i for i in archive.namelist() if i.endswith('.epru'))).decode()
outline=defaultdict(list); active=None
for row in document.splitlines():
 if '||' not in row:continue
 try: h,b=map(json.loads,row.rstrip('|').split('||',1))
 except (ValueError,TypeError):continue
 if h['type']=='DOCHEAD':active=b['uuid'] if b.get('docType')=='FOOTPRINT' else None
 if active and h['type']=='POLY' and b['layerId']==48:
  xy=[v*mm for v in b['path'] if isinstance(v,(int,float))];outline[active].extend(zip(xy[::2],xy[1::2]))
parts={c['primitiveId']:c for c in recovered['parts']}; bodies={}; pads=[]; nets=[]; old=[]
def transformed(rect,c):return translate(rotate(rect,c['rotation'],origin=(0,0)),c['x']*mm,c['y']*mm)
for pc in pins:
 c=parts[pc['id']];name=c['designator']; local=[]
 for p in pc['pins']:
  if p['layer'] not in (1,12):continue
  shape=p['pad'];x,y=p['x']*mm,p['y']*mm
  if not 45<y<67:continue
  if shape[0]=='ELLIPSE':w=h=max(shape[1:3])*mm
  elif shape[0]=='RECT':w,h=[t*mm for t in shape[1:3]]
  else:continue
  geom=translate(rotate(box(-w/2,-h/2,w/2,h/2),p['rotation'],origin=(0,0)),x,y);local.append(geom)
  if name=='J2':old.append(geom)
  else:pads.append(geom);nets.append((name,p['net']))
 if c['layer']!=1 or name=='J2' or not local:continue
 coords=outline[c['footprint']['uuid']];mx=[x for x,y in coords];my=[y for x,y in coords]
 if coords:local.append(transformed(box(min(mx),min(my),max(mx),max(my)),c))
 bodies[name]=unary_union(local)
conduct=[];cn=[]
for row in recovered['source'].split('|\n'):
 if not row.strip():continue
 h,b=map(json.loads,row.split('||',1));typ=h['type'];geo=None
 if typ=='LINE' and b['layerId']==1:geo=LineString([(mm*b['startX'],mm*b['startY']),(mm*b['endX'],mm*b['endY'])]).buffer(mm*b['width']/2)
 if typ=='VIA':geo=Point(mm*b['centerX'],mm*b['centerY']).buffer(mm*b['viaDiameter']/2)
 if geo is not None and geo.intersects(box(0,45,15,65)):conduct.append(geo);cn.append((typ,b['netName'],h['id']))
T=STRtree(conduct); B=STRtree(list(bodies.values())); bn=list(bodies); body_shapes=list(bodies.values()); units={'copper_clearance_screen_mm':.16,'hand_access_screen_mm':.5,'edge_screen_mm':.25}; board=box(.25,0,23.75,94.5)
# Connector mouth at v=0. Pads from drawing. Pin numbering requires native symbol and harness check.
body=box(-5.1,-.1,5.1,7.8); lands=[box(x-.5,6.0,x+.5,9.4) for x in [-2,0,2]]+[box(x-.75,0,x+.75,3.6) for x in [-4.3,4.3]]
def candidates():
 for angle in [-90,0,90,180]:
  outline_r=rotate(body,angle,origin=(0,0));land_r=[rotate(g,angle,origin=(0,0))for g in lands];envelope=unary_union([outline_r]+land_r).envelope
  xr={-90:np.arange(.4,1.81,.2),0:np.arange(5.4,6.61,.2),90:np.arange(9.8,11.21,.2),180:np.arange(5.4,6.61,.2)}[angle]
  yr={-90:np.arange(51.0,58.5,.25),90:np.arange(51.0,58.5,.25),0:np.arange(47.0,53.1,.25),180:np.arange(56.5,62.6,.25)}[angle]
  for x in xr:
   for y in yr:
    env=translate(envelope,x,y)
    if not board.covers(env):continue
    footprint=[translate(g,x,y)for g in land_r];body_world=translate(outline_r,x,y); material=unary_union([body_world]+footprint);near=B.query(material.buffer(.5));hits=[bn[i]for i in near if material.distance(body_shapes[i])<.5];over=[bn[i]for i in near if material.intersection(body_shapes[i]).area>1e-5];at=[]
    for j,pad in enumerate(footprint):
     guard=pad.buffer(.16);at.extend((j,cn[i])for i in T.query(guard) if guard.intersects(conduct[i]));
    nets_touch=sorted(set(o[1][1] for o in at));below=max(0,50.5-body_world.bounds[1]);yield (len(over),len(hits),round(below,2),len(nets_touch),len(at),round(float(x),2),round(float(y),2),angle,sorted(over),sorted(hits),nets_touch,body_world,footprint)
solutions=sorted(candidates(),key=lambda q:q[:8]);assert solutions
# Compare explicitly moving only J3, keeping J4 and all other assembly outlines fixed.
fixed={n:g for n,g in bodies.items() if n!='J3'}
shift_options=[]
for dx in np.arange(.25,2.76,.25):
 shifted=translate(bodies['J3'],dx,0)
 if any(shifted.distance(g)<.5 for g in fixed.values()):continue
 for q in solutions:
  if set(q[9])-{'J3'}:continue
  material=unary_union([q[11]]+q[12]); distance=material.distance(shifted)
  if distance<.5:continue
  shift_options.append((q[2],0 if q[7]==-90 else 1,float(dx),q[3],q[4],q[5],q[6],q[7],round(distance,3),q))
shift_options.sort(key=lambda row:(row[1],row[0],*row[2:-1])); option=shift_options[0] if shift_options else None
s=option[-1] if option else solutions[0];report={'source':source.name,'rollback_native_pcb_drc':recovered['drc'],'candidates_examined':len(solutions),'zero_body_overlaps':sum(q[0]==0 for q in solutions),'zero_body_overlaps_and_hand_margin':sum(q[1]==0 for q in solutions),'dimensions_mm':{'pitch':2,'width_max':10.2,'housing_depth_max':7.8,'height_max':5.6,'pins':3,'terminal_land':[1,3.4],'anchor_land':[1.5,3.6]},'screen':units,'notes':['Port-mouth coordinates are board-local. (-90) faces left. (0) faces down.','Top-layer pin rectangles and native layer-48 bounding boxes with 0.5 mm tool allowance. Excludes drawn pours, actual plugs, harness and shell.','All intersecting copper counted, including possibly same-net. Native land alignment, mechanical anchor semantics and pin numbering require verification.'],'placement_preference':'left-facing mouth with direct exit across the left board edge, then smallest lower-zone intrusion','trial_J3_shift':(dict(zip(['intrusion_lower_height_zone_mm','other_than_left_facing','delta_J3_x_mm','nearby_net_count','copper_hits','mouth_x_mm','mouth_y_mm','rotation_deg','min_to_J3_mm'],option[:-1]))if option else None),'positions':[dict(zip(['body_or_pad_overlaps','below_hand_access_count','penetration_into_lower_height_zone_mm','nearby_net_count','nearby_copper_object_hits','mouth_x_mm','mouth_y_mm','rotation_deg','overlap_refs','hand_access_refs','nearby_nets'],q[:11]))for q in solutions[:8]]};(out/'J2-卧贴位置筛查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report['candidates_examined'],report['zero_body_overlaps_and_hand_margin'],report['trial_J3_shift'],report['positions'][0])
fig,ax=plt.subplots(figsize=(8,6));
for name,g in bodies.items():
 if name=='J3' and option:g=translate(g,option[2],0)
 if g.intersects(box(0,45,15,65)):
  ax.add_patch(Polygon(np.array(g.envelope.exterior.coords),color='#9baabb',alpha=.45));ax.annotate(name,(g.centroid.x,g.centroid.y),ha='center',fontsize=8)
for g in old:ax.add_patch(Polygon(np.array(g.exterior.coords),fill=False,edgecolor='#464c54',linestyle=':'))
for g,(typ,net,_) in zip(conduct,cn):
 if g.geom_type=='Polygon':ax.add_patch(Polygon(np.array(g.exterior.coords),color='#b26666',alpha=.3,linewidth=.3))
ax.add_patch(Polygon(np.array(s[11].exterior.coords),edgecolor='#116b59',facecolor='#a4ddc2',alpha=.54));
for g in s[12]:ax.add_patch(Polygon(np.array(g.exterior.coords),color='#da822f'))
ax.annotate('Mating exit',xy=(0,s[6]),xytext=(2,s[6]+.7),arrowprops={'arrowstyle':'->'},fontsize=8) if s[7]==-90 else None
ax.axhline(50.5,ls='--',c='#546773');ax.axvline(0,c='black');ax.set(xlim=(-1,15),ylim=(47,65),aspect='equal',xlabel='Board X / mm',ylabel='Board Y / mm',title='J2 PH-3AWT | Offline fit screen, top view');fig.text(.04,.014,'Orange: proposed lands   Green: maximum body   Dotted: old J2 lands   Dashed: enclosure zone boundary',fontsize=8);fig.tight_layout(rect=(0,.035,1,1));fig.savefig(out/'J2-卧贴与现板叠合.png',dpi=155);plt.close(fig)
