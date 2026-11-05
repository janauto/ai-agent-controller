from pathlib import Path
import json,ast,sys,zipfile,io,base64
from shapely.geometry import Polygon,LineString
from shapely import make_valid
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');D=P/'closure/20261102-independent-fixes';F=P/'manufacturing/20261102-main-r9-e20-candidate';sys.path.insert(0,str(P/'scripts'));from finish_silkscreen_cam import GerberFile,shape as primitive_shape,MM
repairs=[]
for node in ast.parse(Path('/tmp/e20_cam_audit.py').read_text()).body:
 if isinstance(node,ast.FunctionDef)and node.name=='geom':exec(compile(ast.Module(body=[node],type_ignores=[]),'<geom>','exec'))
def read(n):return json.loads((C/(n+'.json')).read_text())['result']
def parse(s):
 m={}
 for l in s.splitlines():
  h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))if b.rstrip('|')else None;m[(h['type'],h.get('id',h['type']))]=b
 return{k:v for k,v in m.items()if v}
a=read('E20C-clean-main-reopened-final');b=read('E20C-marker-reopened-final');assert b['drc']==[] and a['components']==b['components']and a['pins']==b['pins'];x=parse(a['source']);y=parse(b['source']);diff=[k for k in x.keys()|y.keys()if x.get(k)!=y.get(k)];core=[k for k in diff if k[0]not in['DOCHEAD','POURED']];assert len(core)==1 and core[0][0]=='POLY'and y[core[0]]['layerId']==4
cmp=json.loads((C/'E20C-reimport-cam-geometry-delta.json').read_text());assert len(cmp)==6 and all(v['symmetric_difference_mm2']==0 for v in cmp)
q=y[core[0]];p=q['path'];expected=LineString([(p[0]*.0254,p[1]*.0254),(p[3]*.0254,p[4]*.0254)]).buffer(q['width']*.0254/2,64);g=geom(F/'cam-gerber/Gerber_BottomSilkscreenLayer.GBO');missing=expected.difference(g.buffer(.00002)).area;assert missing<1e-6
old=F/'history/02-before-polarity-mark/native-gerber';new=F/'native-gerber';drills={}
for p in old.glob('*.DRL'):
 normalize=lambda f:'\n'.join(l for l in f.read_text().splitlines()if not l.startswith(';EasyEDA Pro '));assert normalize(p)==normalize(new/p.name);drills[p.name]='equal after removing export timestamp comment only'
out={'pass':True,'native_drc':b['drc'],'components_pins_unchanged':True,'editable_source_change':{'type':core[0][0],'id':core[0][1],'body':q},'regenerated_source_records':[str(k)for k in diff if k[0]in['DOCHEAD','POURED']],'six_manufacturing_layers_geometrically_identical':True,'drill_comparison':drills,'final_CAM_cathode_marker_missing_mm2':missing,'cathode_pin':'D1.1','net':'VBUS_FUSED','save_close_reopen':True,'no_cross_export_byte_equality_claim':True}
for p in[C,D]:(p/'E20C-polarity-only-delta.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print({'pass':True,'marker_missing_mm2':missing})
