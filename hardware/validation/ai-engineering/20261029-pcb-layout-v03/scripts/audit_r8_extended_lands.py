"""Final-instance measurements against primary drawings and actual exported paste apertures."""
import json,hashlib
from pathlib import Path
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
import check_geometry as g
from finish_silkscreen_cam import geometry,GerberFile
from gerbonara import ExcellonFile
from gerbonara.utils import MM
P=Path(__file__).resolve().parents[1];F=P/'manufacturing/20261101-main-r7-r8-candidate'
raw=(P/'snapshots/main-r7-r8b-final-reopened.json').read_bytes();snap=json.loads(raw)['result'];D={v['component']['designator']:v for v in snap['devices']};checks=[];details=[];inactive_holes=[]
def test(name,actual,expected,tolerance=.003):
 checks.append({'name':name,'actual':actual,'expected':expected,'tolerance':tolerance,'pass':abs(actual-expected)<=tolerance})
def shape(path):
 if isinstance(path[0],list):assert len(path)==1;path=path[0]
 return g.pathshape(path)
for ref in ['U4','U5','U6','U8','U10','SW5','SW6','SW7','D1']:
 c=D[ref]['component'];records=g.load_footprint(c)['records'];pads={b['num']:b for h,b in records if h['type']=='PAD'};actual={b['padNumber']:b for b in D[ref]['pads']};assert len(pads)==len(actual)
 for n,b in pads.items():
  q=b['defaultPad'];assert b['hole']is None and actual[n]['layer']==c['layer']
  if actual[n]['hole'] is not None:
   assert ref=='U8' and n=='11' and actual[n]['layer']==1
   pos=Point(actual[n]['x']*.0254,actual[n]['y']*.0254);nearest=[]
   for drillfile in (F/'cam-gerber').glob('*.DRL'):
    for obj in ExcellonFile.from_string('\n'.join(l for l in drillfile.read_text().splitlines() if 'G85' not in l)).objects:
     if hasattr(obj,'x'):
      m=obj.converted(MM);nearest.append(pos.distance(Point(m.x,m.y)))
   assert min(nearest)>.1
   inactive_holes.append({'ref':'U8.11','api_hole_field':actual[n]['hole'],'native_library_hole':None,'layer':1,'nearest_exported_round_drill_mm':min(nearest),'disposition':'Inactive hole metadata returned for a surface polygon; no corresponding manufactured drill. Do not infer a drill from this field alone.'})
  if q['padType']=='POLYGON':continue
  # The live API rounds dimensions/coordinates to 0.1 mil. Verify this final instance, not only a private library.
  test(ref+'.'+n+' live width',actual[n]['pad'][1]*.0254,q['width']*.0254)
  test(ref+'.'+n+' live height',actual[n]['pad'][2]*.0254,q['height']*.0254)
  w,h=q['width']*.0254,q['height']*.0254;x,y=b['centerX']*.0254,b['centerY']*.0254
  if ref=='U4':expected=(1.23,1.23)if n=='17' else(.3,.8)
  elif ref=='U5':expected=(.23,.23)
  elif ref=='U6':expected=(.3,1.45);test(ref+'.'+n+' row',abs(y),2.2);test(ref+'.'+n+' pitch grid',min(abs(x-v)for v in [-1,-.5,0,.5,1]),0)
  elif ref=='U8':expected=(.6,.24);test(ref+'.'+n+' row',abs(x),1.4);test(ref+'.'+n+' pitch grid',min(abs(y-v)for v in [-1,-.5,0,.5,1]),0)
  elif ref=='U10':expected=(1.1,.6);test(ref+'.'+n+' row',abs(x),1.3);test(ref+'.'+n+' pitch grid',min(abs(y-v)for v in [-.95,0,.95]),0)
  elif ref.startswith('SW'):expected=(1.8,1.1);test(ref+'.'+n+' column',abs(x),3.1);test(ref+'.'+n+' row',abs(y),1.85)
  elif ref=='D1':expected=(1.3,1.4);test(ref+'.'+n+' row',abs(x),1.45)
  for a,e,k in zip((w,h),expected,('width','height')):test(ref+'.'+n+' recommended '+k,a,e)
 if ref=='U4':
  for n,b in pads.items():
   if n=='17':continue
   test(ref+'.'+n+' outer row',max(abs(b['centerX']),abs(b['centerY']))*.0254,1.425)
   test(ref+'.'+n+' half-pitch grid',min(abs(min(abs(b['centerX']),abs(b['centerY']))*.0254-v)for v in [.25,.75]),0)
 if ref=='U5':
  for n,b in pads.items():
   test(ref+'.'+n+' row',abs(b['centerY']*.0254),.2);test(ref+'.'+n+' pitch grid',min(abs(b['centerX']*.0254-v)for v in [-.6,-.2,.2,.6]),0)
 if ref=='U8':test('U8 EP copper area mm2',shape(pads['11']['defaultPad']['path']).area,4.46,.005)
 fills=[b for hd,b in records if hd['type']=='FILL' and b.get('layerId')==7]
 details.append({'ref':ref,'footprint_uuid':c['footprint']['uuid'],'pads':len(pads),'holes':0,'explicit_paste_count':len(fills),'explicit_paste_area_mm2':sum(shape(x['path']).area for x in fills),'pads_net_map':c['pads']})
paste={side:geometry(GerberFile.open(F/'cam-gerber'/f'Gerber_{name}PasteMaskLayer.{ext}'))for side,name,ext in [(1,'Top','GTP'),(2,'Bottom','GBP')]}
resistors=[]
for ref in ['R15','R16','R17','R18','R19','R20']:
 c=D[ref]['component'];records=g.load_footprint(c)['records'];fills=[b for h,b in records if h['type']=='FILL' and b.get('layerId')==7];assert len(fills)==2
 apertures=[]
 for b in fills:
  expected=g.transform(shape(b['path']),c);intersect=expected.intersection(paste[c['layer']]);ratio=intersect.area/expected.area
  apertures.append({'expected_area_mm2':expected.area,'exported_overlap_mm2':intersect.area,'coverage_ratio':ratio,'pass':ratio>.999})
 resistors.append({'ref':ref,'footprint_uuid':c['footprint']['uuid'],'actual_paste_side':c['layer'],'apertures':apertures,'pass':all(x['pass']for x in apertures)})
report={'pass':all(x['pass']for x in checks+resistors),'snapshot_sha256':hashlib.sha256(raw).hexdigest(),'checks':checks,'components':details,'inactive_api_hole_metadata':inactive_holes,'resistor_paste_gerber':resistors,'paste_explanation':'Negative automatic pad expansion intentionally suppresses duplicate paste; two explicit layer-7 FILL apertures per resistor transform to the component side and are present in actual GTP/GBP. No PCB or CAM mutation needed.','primary_drawings':['sources/ADI-90-0031-page1.png','sources/DRV2605LDGSR-land-70.png','sources/TI-TPS63001-package-24.png','sources/TI-TPS3808-land-pattern-37.png','https://tech.alpsalpine.com/e/products/detail/SKQGABE010/','sources/Littelfuse-SMF-R8-package-5.png'],'scope':'Digital native land and paste Gerber measurements only; no physical soldering or qualification.'}
(P/'reports/main-r7-r8-extended-land-and-paste-audit.json').write_text(json.dumps(report,indent=2));print('checks',len(checks),'pass',report['pass']);print('failures',[x for x in checks if not x['pass']]);assert report['pass']
