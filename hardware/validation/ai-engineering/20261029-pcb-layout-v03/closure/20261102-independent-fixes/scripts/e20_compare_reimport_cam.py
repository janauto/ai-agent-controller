from pathlib import Path
import json,sys,ast,base64,zipfile,io
from shapely.geometry import Polygon
from shapely import make_valid
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');D=P/'closure/20261102-independent-fixes';F=P/'manufacturing/20261102-main-r9-e20-candidate';sys.path.insert(0,str(P/'scripts'));from finish_silkscreen_cam import GerberFile,shape as primitive_shape,MM
repairs=[]
for node in ast.parse(Path('/tmp/e20_cam_audit.py').read_text()).body:
 if isinstance(node,ast.FunctionDef)and node.name=='geom':exec(compile(ast.Module(body=[node],type_ignores=[]),'<geom>','exec'))
old=F/'history/02-before-polarity-mark/native-gerber';new=F/'native-gerber';out=[]
for p in old.iterdir():
 if p.suffix not in ['.GTL','.GBL','.GTS','.GBS','.GTP','.GBP']:continue
 a=geom(p);b=geom(new/p.name);d=a.symmetric_difference(b);loss=a.difference(b);gain=b.difference(a);row={'file':p.name,'symmetric_difference_mm2':d.area,'loss_mm2':loss.area,'gain_mm2':gain.area,'diff_bounds_mm':list(d.bounds)if not d.is_empty else[],'loss_parts':[(q.area,list(q.bounds))for q in getattr(loss,'geoms',[loss])if q.area>1e-6],'gain_parts':[(q.area,list(q.bounds))for q in getattr(gain,'geoms',[gain])if q.area>1e-6]};out.append(row);print(row,flush=True)
for p in[C,D]:(p/'E20C-reimport-cam-geometry-delta.json').write_text(json.dumps(out,indent=2))
