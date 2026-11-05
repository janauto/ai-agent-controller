from pathlib import Path
import ast,sys,json
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261102-independent-fixes';F=P/'manufacturing/20261102-main-r9-e20-candidate';sys.path.insert(0,str(P/'scripts'))
import check_geometry as g
from finish_silkscreen_cam import GerberFile,shape as primitive_shape,MM
from shapely.geometry import Polygon
from shapely import make_valid
from shapely.geometry.polygon import orient
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch
repairs=[]
for node in ast.parse(Path('/tmp/e20_cam_audit.py').read_text()).body:
 if isinstance(node,ast.FunctionDef)and node.name=='geom':exec(compile(ast.Module(body=[node],type_ignores=[]),'<geom>','exec'))
def draw(ax,geometry,color):
 if geometry.is_empty:return
 if geometry.geom_type=='Polygon':
  q=orient(geometry,1);verts=[];codes=[]
  for ring in [q.exterior,*q.interiors]:
   pts=list(ring.coords);verts.extend(pts);codes.extend([MPath.MOVETO]+[MPath.LINETO]*(len(pts)-2)+[MPath.CLOSEPOLY])
  ax.add_patch(PathPatch(MPath(verts,codes),facecolor=color,edgecolor='none'))
 elif hasattr(geometry,'geoms'):
  for q in geometry.geoms:draw(ax,q,color)
fig,axs=plt.subplots(1,2,figsize=(9,16));fig.patch.set_facecolor('#edf2f1');layers={}
for ax,side,pre,exts in zip(axs,[1,2],['Top','Bottom'],[('GTL','GTS','GTO'),('GBL','GBS','GBO')]):
 ax.set_facecolor('#edf2f1');draw(ax,g.OUTLINE,'#124b3d')
 for key,suffix,ext,color in zip(['copper','mask','silk'],['Layer','SolderMaskLayer','SilkscreenLayer'],exts,['#216651','#d6b97b','#f5f4dc']):
  q=geom(F/'cam-gerber'/f'Gerber_{pre}{suffix}.{ext}');layers[side,key]=q;draw(ax,q.intersection(g.OUTLINE),color)
 ax.set(xlim=(-1,25),ylim=(-1,96),title=pre+' - actual final CAM\nCommon XY projection',xlabel='mm',ylabel='mm');ax.set_aspect('equal')
fig.suptitle('E20C manufacturing preview | CAM-derived, not a photograph',fontsize=15);fig.tight_layout(rect=(0,0,1,.97));fig.savefig(D/'E20C-final-CAM-preview.png',dpi=200);plt.close(fig)
cs=json.loads(Path('/tmp/pack-v03-e20-cache/E20C-final-reopened-check.json').read_text())['result']['components'];fig,axs=plt.subplots(2,4,figsize=(16,8))
for ax,ref in zip(axs.flat,['U4','U5','U6','U10','D1','J2','J3','U8']):
 c=next(x for x in cs if x['designator']==ref);x=c['x']*.0254;y=c['y']*.0254;side=c['layer'];draw(ax,g.OUTLINE,'#124b3d')
 for key,color in [('copper','#216651'),('mask','#d6b97b'),('silk','#f5f4dc')]:draw(ax,layers[side,key],color)
 ax.set(xlim=(x-4,x+4),ylim=(y-4,y+4),title=ref+' / '+('Top'if side==1 else'Bottom'));ax.set_aspect('equal');ax.grid(alpha=.1)
fig.suptitle('Polarity / assembly visual check - final CAM, common XY');fig.tight_layout(rect=(0,0,1,.94));fig.savefig(D/'E20C-final-CAM-details.png',dpi=150);plt.close(fig)
print('CAM previews generated')
