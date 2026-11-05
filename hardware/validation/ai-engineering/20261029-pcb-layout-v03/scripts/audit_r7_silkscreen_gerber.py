"""Measure exported Gerber strokes, not font-size fields or screenshots.
Requires gerbonara (isolated /tmp package here); all dimensions in mm.
"""
import sys,json,math,re
from pathlib import Path
sys.path.insert(0,'/tmp/pack-v03-gerbonara')
from gerbonara import GerberFile
from shapely.geometry import Point,LineString,Polygon,box
from shapely.ops import unary_union
import check_geometry as g
P=Path(__file__).resolve().parents[1];F=P/'reports/main-r7-silkscreen-r2-gerber';plan=json.loads((P/'snapshots/main-r7-silkscreen-plan-r2.json').read_text())
def arcpoints(a,b,c,cw):
 t0=math.atan2(a[1]-c[1],a[0]-c[0]);t1=math.atan2(b[1]-c[1],b[0]-c[0]);delta=(t1-t0)%(2*math.pi)
 if cw:delta=delta-2*math.pi
 if math.dist(a,b)<1e-8:delta=-2*math.pi if cw else 2*math.pi
 r=math.dist(a,c);n=max(2,math.ceil(abs(delta)/.01));return [(c[0]+r*math.cos(t0+delta*i/n),c[1]+r*math.sin(t0+delta*i/n))for i in range(n+1)]
def shape(q):
 t=type(q).__name__
 if t=='Line':return LineString([(q.x1,q.y1),(q.x2,q.y2)]).buffer(q.width/2,64)
 if t=='Circle':return Point(q.x,q.y).buffer(q.r,128)
 if t=='Rectangle':return shape(q.to_arc_poly())
 if t=='Arc':return LineString(arcpoints((q.x1,q.y1),(q.x2,q.y2),(q.x1+q.cx,q.y1+q.cy),q.clockwise)).buffer(q.width/2,64)
 if t=='ArcPoly':
  pts=[]
  for a,b,arc in q.segments:pts.extend(arcpoints(a,b,(a[0]+arc[1][0],a[1]+arc[1][1]),arc[0])[:-1]if arc else[a])
  return Polygon(pts)
 raise ValueError(t)
def geom(file):
 parts=[(p,shape(p))for o in file.objects for p in o.to_primitives()];assert all(p.polarity_dark for p,s in parts),'Mixed polarity requires order-aware evaluation';assert all(s.is_valid for p,s in parts),[(type(p).__name__,s.wkt[:400])for p,s in parts if not s.is_valid];return unary_union([s for p,s in parts])
report={'scope':'Actual exported Gerber reference-label audit; does not close routing/electrical/manufacturing release','label_assignment_envelope_tolerance_mm':.03,'layers':{},'labels':[]};layers={}
for side,name,ext,maskext in [(1,'Top','GTO','GTS'),(2,'Bottom','GBO','GBS')]:
 raw=(F/f'Gerber_{name}SilkscreenLayer.{ext}').read_text();prefix,rest=raw.split('G04 Text Start*',1);txt,tail=rest.split('G04 Text End*',1)
 textfile=GerberFile.from_string(prefix+txt+'\nM02*\n');textparts=[shape(p)for o in textfile.objects for p in o.to_primitives()];full=geom(GerberFile.from_string(raw));mask=geom(GerberFile.open(F/f'Gerber_{name}SolderMaskLayer.{maskext}'));ink=unary_union(textparts);labels=[a for a in plan['changes']if a['side']==side];rects={a['ref']:box(*a['bounds_mm'])for a in labels};assigned={a['ref']:[]for a in labels};unassigned=[]
 for i,s in enumerate(textparts):
  owners=[ref for ref,r in rects.items()if r.buffer(.03).covers(s)]
  if len(owners)!=1:unassigned.append({'index':i,'bounds':list(s.bounds),'owners':owners})
  else:assigned[owners[0]].append(s)
 for a in labels:
  q=unary_union(assigned[a['ref']]);bb=q.bounds
  if q.is_empty:report['labels'].append({'ref':a['ref'],'error':'No exported ink inside planned label envelope'});continue
  height=bb[2]-bb[0]if a['property']['rotation']==90 else bb[3]-bb[1]
  report['labels'].append({'ref':a['ref'],'side':side,'glyph_height_mm':height,'mask_gap_mm':q.distance(mask),'inside_board_with_0p3_margin':g.OUTLINE.buffer(-.3).covers(q),'bounds_mm':list(bb)})
 report['layers'][name]={'unassigned_segments':unassigned,'reference_ink_outside_board_mm2':ink.difference(g.OUTLINE).area,'all_silkscreen_outside_board_mm2':full.difference(g.OUTLINE).area,'all_silk_mask_overlap_mm2':full.intersection(mask).area,'reference_mask_gap_mm':ink.distance(mask)};layers[side]=(full,mask,ink)
report['reference_labels_pass']=len(report['labels'])==65 and all(not x.get('error')and x['glyph_height_mm']>=1-.0001 and x['mask_gap_mm']>=.15-.0001 and x['inside_board_with_0p3_margin']for x in report['labels'])and not any(v['unassigned_segments']for v in report['layers'].values())
(P/'reports/main-r7-silkscreen-r2-gerber-audit.json').write_text(json.dumps(report,indent=2));print(json.dumps({'pass':report['reference_labels_pass'],'layers':{k:{**v,'unassigned_segments':len(v['unassigned_segments'])}for k,v in report['layers'].items()},'bad_labels':[x for x in report['labels']if x.get('error')or x.get('glyph_height_mm',0)<.9999 or x.get('mask_gap_mm',0)<.1499 or not x.get('inside_board_with_0p3_margin')]}))
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,axes=plt.subplots(1,2,figsize=(8,16))
for side,ax in enumerate(axes,1):
 full,mask,ink=layers[side]
 for geom_,color in [(mask,'#aaa'),(full,'#075c45')]:
  for p in list(geom_.geoms)if hasattr(geom_,'geoms')else[geom_]:
   if p.geom_type=='Polygon':ax.fill(*p.exterior.xy,color=color);[ax.fill(*r.xy,color='white')for r in p.interiors]
 ax.plot(*g.OUTLINE.exterior.xy,color='black');ax.set_aspect('equal');ax.set_xlim((-1,25)if side==1 else(25,-1));ax.set_ylim(-1,102);ax.set_title('TOP'if side==1 else'BOTTOM (viewed from back)')
fig.suptitle('R7 — actual Gerber silkscreen and solder-mask openings');fig.savefig(P/'demonstration/main-r7-silkscreen-r2-actual-gerber.png',dpi=200);plt.close(fig)
