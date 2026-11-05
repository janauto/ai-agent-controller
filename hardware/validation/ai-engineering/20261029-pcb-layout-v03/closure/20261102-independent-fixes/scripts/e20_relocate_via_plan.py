from pathlib import Path
import json,sys,ast,math
from shapely.geometry import Point,box,Polygon,LineString
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');sys.path.insert(0,str(P/'scripts'));import check_geometry as g
for node in ast.parse(Path('/tmp/e20_cam_audit.py').read_text()).body:
 if isinstance(node,ast.FunctionDef)and node.name in['padshape','pathshape']:exec(compile(ast.Module(body=[node],type_ignores=[]),'<shape>','exec'))
r=json.loads((C/'E20-main-linked-allocation-reopened-check.json').read_text())['result'];docs=json.loads((C/'E20-final-embedded-library.json').read_text());source=json.loads((C/'E20-R15-label-fix.json').read_text())['result']['source'];obstacles=[]
for l in source.splitlines():
 h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'));t=h['type']
 if t=='LINE'and b.get('layerId')in[1,2]and b.get('netName')!='GND':obstacles.append(LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2+.457))
 if t=='VIA'and h.get('id')!='dbb24dd0704116c4':obstacles.append(Point(b['centerX']*.0254,b['centerY']*.0254).buffer((b['viaDiameter']*.0254/2+.457)if b['netName']!='GND'else(b['holeDiameter']*.0254/2+.15+.18)))
for c in r['components']:
 for h,b in docs[c['footprint']['uuid']]:
  if h['type']=='PAD':obstacles.append(g.transform(padshape(b),c).buffer(.457))
 if c['designator']in['SW5','SW6','SW7']:obstacles.append(g.transform(unary_union([box(-4,-1.3,-1,1.3),box(1,-1.3,4,1.3)]),c).buffer(.305))
u=unary_union(obstacles);candidates=[]
for xi in range(25,71):
 for yi in range(549,576):
  x=xi/10;y=yi/10;p=Point(x,y)
  if not u.covers(p):candidates.append({'x_mm':x,'y_mm':y,'move_mm':p.distance(Point(4.48,54.5)),'extra_margin_mm':p.distance(u)})
candidates.sort(key=lambda p:p['move_mm']);print(candidates[:12]);assert candidates;(C/'E20-SW5-via-relocation-plan.json').write_text(json.dumps(candidates[:30],indent=2))
