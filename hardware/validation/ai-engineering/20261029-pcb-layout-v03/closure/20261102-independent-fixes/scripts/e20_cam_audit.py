from pathlib import Path
import json,sys,hashlib,math
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');D=P/'closure/20261102-independent-fixes';F=P/'manufacturing/20261102-main-r9-e20-candidate';sys.path.insert(0,str(P/'scripts'))
import check_geometry as g
from finish_silkscreen_cam import GerberFile,shape as primitive_shape,MM
from shapely.geometry import Point,box,Polygon,LineString
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
from shapely import make_valid
repairs=[]
def geom(path):
 out=Polygon()
 for obj in GerberFile.open(path).objects:
  for prim in obj.to_primitives(unit=MM):
   p=primitive_shape(prim)
   if not p.is_valid:
    q=make_valid(p);assert abs(q.area-p.area)<1e-6;repairs.append({'file':path.name,'old_area':p.area,'new_area':q.area});p=q
   out=out.union(p)if prim.polarity_dark else out.difference(p)
 return out
layers={}
for side,pre,ex in[(1,'Top',('GTL','GTS','GTP','GTO')),(2,'Bottom',('GBL','GBS','GBP','GBO'))]:
 for label,suffix,ext in zip(['copper','mask','paste','silk'],['Layer','SolderMaskLayer','PasteMaskLayer','SilkscreenLayer'],ex):
  layers[side,label]=geom(F/'native-gerber'/f'Gerber_{pre}{suffix}.{ext}')
 print('parsed side',side,flush=True)
r=json.loads((C/'E20-main-linked-allocation-reopened-check.json').read_text())['result'];docs=json.loads((C/'E20-final-embedded-library.json').read_text());expected={1:[],2:[]};pads=[];keepouts=[]
def pathshape(p):
 if isinstance(p[0],list):assert len(p)==1;p=p[0]
 return g.pathshape(p)
def padshape(b,expand=0):
 q=b['defaultPad'];w=q.get('width',0)*.0254;h=q.get('height',0)*.0254;t=q['padType']
 if t=='RECT':
  rad=q.get('radius',0)*min(w,h)/200;sh=box(-w/2+rad,-h/2+rad,w/2-rad,h/2-rad).buffer(rad,32)if rad else box(-w/2,-h/2,w/2,h/2)
 elif t=='ELLIPSE':sh=scale(Point(0,0).buffer(1,64),w/2,h/2)
 elif t=='OVAL':sh=LineString([(-max(w-h,0)/2,-max(h-w,0)/2),(max(w-h,0)/2,max(h-w,0)/2)]).buffer(min(w,h)/2,32)
 elif t=='POLYGON':return pathshape(q['path']).buffer(expand*.0254)
 else:raise ValueError(t)
 return translate(rotate(sh,b.get('padAngle',0),origin=(0,0)),b['centerX']*.0254,b['centerY']*.0254).buffer(expand*.0254)
for c in r['components']:
 ref=c['designator'];side=c['layer'];records=docs[c['footprint']['uuid']]
 for hd,b in records:
  if hd['type']=='PAD':
   copper=g.transform(padshape(b),c);use_sides=[1,2]if b['layerId']==12 else[side]
   for ss in use_sides:
    missing=copper.difference(layers[ss,'copper'].buffer(.00002)).area;pads.append({'ref':ref,'pin':b['num'],'id':hd['id'],'side':ss,'missing_mm2':missing,'pass':missing<.001})
   expansion=b.get('topPasteExpansion')or 0
   if b['layerId']!=12 and expansion>-100:expected[side].append(g.transform(padshape(b,expansion),c))
  elif hd['type']=='FILL'and b.get('layerId')in[7,8]:
   ss=side if b['layerId']==7 else 3-side;expected[ss].append(g.transform(pathshape(b['path']),c))
 if ref in['SW5','SW6','SW7']:
  forbid=g.transform(unary_union([box(-4,-1.3,-1,1.3),box(1,-1.3,4,1.3)]),c);overlap=forbid.buffer(-.003).intersection(layers[side,'copper']);keepouts.append({'ref':ref,'copper_overlap_mm2':overlap.area,'overlap_bounds':list(overlap.bounds)if not overlap.is_empty else[],'pass':overlap.area<1e-6})
paste=[];silk=[]
for side in[1,2]:
 e=unary_union(expected[side]);a=layers[side,'paste'];missing=e.difference(a).area;extra=a.difference(e).area;paste.append({'side':side,'missing_mm2':missing,'extra_mm2':extra,'pass':missing<.01 and extra<.01})
 ink=layers[side,'silk'];mask=layers[side,'mask'];gap=ink.distance(mask);outside=ink.difference(g.OUTLINE).area;silk.append({'side':side,'mask_gap_mm':gap,'outside_board_mm2':outside,'pass':gap>=.15 and outside<1e-7})
report={'scope':'Exact exported instance footprint geometry vs native Gerber; no fabrication edits','pass':all(x['pass']for x in pads+keepouts+paste+silk),'pad_checks':pads,'paste_global':paste,'alps_keepouts':keepouts,'native_silk':silk,'self_touch_repairs':repairs,'native_file_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in(F/'native-gerber').iterdir()if p.is_file()}}
for p in[C,D]:(p/'E20-native-cam-audit-initial.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in report.items()if k not in['pad_checks','native_file_sha256','self_touch_repairs']},ensure_ascii=False,indent=2));print('pad failures',[x for x in pads if not x['pass']]);print('repairs',len(repairs))
