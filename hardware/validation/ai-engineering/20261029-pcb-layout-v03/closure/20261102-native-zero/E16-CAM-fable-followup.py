import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
"""Close R8b follow-up: signed pin locations, ALPS no-copper regions, full local paste geometry."""
import json,hashlib
from pathlib import Path
from shapely.geometry import Point,box,Polygon
from shapely import make_valid
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
import check_geometry as g
from finish_silkscreen_cam import geometry,GerberFile,shape as primitive_shape,MM
P=Path(__file__).resolve().parents[2];F=P/'closure/20261102-native-zero';raw=(P/'closure/20261102-native-zero/E16-pcb-reopened-verified.json').read_bytes();s=json.loads(raw)['result'];D={v['component']['designator']:v for v in s['devices']}
def shape(p):
 if isinstance(p[0],list):assert len(p)==1;p=p[0]
 return g.pathshape(p)
actualpaste={side:geometry(GerberFile.open(F/'E16-gerber'/f'Gerber_{name}PasteMaskLayer.{ext}'))for side,name,ext in [(1,'Top','GTP'),(2,'Bottom','GBP')]}
repairs=[]
def copper_geometry(file):
 current=Polygon()
 for obj in file.objects:
  for primitive in obj.to_primitives(unit=MM):
   p=primitive_shape(primitive)
   if not p.is_valid:
    repaired=make_valid(p);repairs.append({'before_area_mm2':p.area,'after_area_mm2':repaired.area});assert abs(repaired.area-p.area)<1e-6;p=repaired
   current=current.union(p)if primitive.polarity_dark else current.difference(p)
 return current
actualcopper={2:copper_geometry(GerberFile.open(F/'E16-gerber'/'Gerber_BottomLayer.GBL'))}
rows=[];pinrows=[];keep=[]
for ref in ['U4','U5','U6','U8','U10','SW5','SW6','SW7','D1','R15','R16','R17','R18','R19','R20']:
 c=D[ref]['component'];recs=g.load_footprint(c)['records'];pads={b['num']:b for h,b in recs if h['type']=='PAD'};windows=[shape(b['path'])for h,b in recs if h['type']=='FILL' and b.get('layerId')==7]
 for n,b in pads.items():
  expansion=b.get('topPasteExpansion') or 0
  if expansion<-100:continue
  q=b['defaultPad'];w=q.get('width',0)*.0254;h=q.get('height',0)*.0254
  if q['padType']=='RECT':
   radius=q.get('radius',0)*min(w,h)/200
   sh=box(-w/2+radius,-h/2+radius,w/2-radius,h/2-radius).buffer(radius,32)if radius else box(-w/2,-h/2,w/2,h/2)
  elif q['padType']=='ELLIPSE':sh=scale(Point(0,0).buffer(1,64),w/2,h/2)
  else:raise ValueError((ref,n,'unsupported active paste pad',q['padType']))
  sh=translate(rotate(sh,b.get('padAngle',0),origin=(0,0)),b['centerX']*.0254,b['centerY']*.0254).buffer(expansion*.0254)
  windows.append(sh)
 expected=g.transform(unary_union(windows),c);roi=box(*expected.bounds).buffer(.3);actual=actualpaste[c['layer']].intersection(roi);missing=expected.difference(actual).area;extra=actual.difference(expected).area
 rows.append({'ref':ref,'expected_apertures':len(windows),'expected_area_mm2':expected.area,'actual_area_in_roi_mm2':actual.area,'missing_mm2':missing,'extra_mm2':extra,'pass':missing<.002 and extra<.002})
 if ref.startswith('SW'):
  nominal={'1':(-3.1,1.85),'2':(3.1,1.85),'3':(-3.1,-1.85),'4':(3.1,-1.85)}
  nets={p['padNumber']:p['net']for p in c['pads']};assert nets['1']==nets['2'] and nets['3']==nets['4']=='GND' and nets['1']!='GND'
  for n,(x,y)in nominal.items():
   b=pads[n];assert abs(b['centerX']*.0254-x)<.003 and abs(b['centerY']*.0254-y)<.003
   native=next(p for p in D[ref]['pads']if p['padNumber']==n);target=g.transform(Point(x,y),c);err=target.distance(Point(native['x']*.0254,native['y']*.0254));assert err<.003
   pinrows.append({'ref':ref,'pin':n,'signed_local_mm':[x,y],'global_position_error_mm':err,'net':nets[n],'pass':True})
  prohibited=g.transform(unary_union([box(-4,-1.3,-1,1.3),box(1,-1.3,4,1.3)]),c)
  area=prohibited.buffer(-.003).intersection(actualcopper[2]).area
  keep.append({'ref':ref,'required_local_regions_mm':[[-4,-1.3,-1,1.3],[1,-1.3,4,1.3]],'copper_overlap_mm2':area,'numerical_boundary_allowance_mm':.003,'pass':area<1e-6})
 if ref=='U10':
  nominal={'1':(1.3,-.95,'USB_VBUS_PRESENT'),'2':(1.3,0,'GND'),'3':(1.3,.95,'3V3'),'4':(-1.3,.95,''),'5':(-1.3,0,'USB_VBUS_SENSE'),'6':(-1.3,-.95,'3V3')}
  nominal={n:(-x,-y,net)for n,(x,y,net)in nominal.items()}
  for n,(x,y,net)in nominal.items():
   b=pads[n];assert abs(b['centerX']*.0254-x)<.003 and abs(b['centerY']*.0254-y)<.003
   native=next(p for p in D[ref]['pads']if p['padNumber']==n);assert (native['net']or'')==net
   err=g.transform(Point(x,y),c).distance(Point(native['x']*.0254,native['y']*.0254));assert err<.003
   pinrows.append({'ref':ref,'pin':n,'signed_local_mm':[x,y],'global_position_error_mm':err,'net':net,'pass':True})
result={'pass':all(x['pass']for x in rows+pinrows+keep),'snapshot_sha256':hashlib.sha256(raw).hexdigest(),'interpretation_self_touch_repairs':repairs,'paste_full_local_geometry':rows,'signed_pin_positions_and_nets':pinrows,'alps_prohibited_copper_regions':keep,'notes':['TI DBV0006A drawing rotated 180 degrees to library local convention; mapping and actual board coordinates checked.','ALPS 1-2 and 3-4 are internal common groups; actual net pairing checked.','Paste tolerance 0.002 mm2 accounts for tessellated round corners and Gerber quantization; both missing and extra copper-free paste area tested, not containment only.','No physical tests; no manufacturing geometry modified by this audit.']}
(P/'closure/20261102-native-zero/E16-CAM-fable-followup.json').write_text(json.dumps(result,indent=2));print('pass',result['pass']);print('failed',[x for x in rows+keep if not x['pass']]);assert result['pass']
