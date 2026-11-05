from pathlib import Path
import sys,json,hashlib,shutil,zipfile
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part
P=Path(__file__).resolve().parent
inp=P/'inputs';inp.mkdir(exist_ok=True)
files={
 'pcb.step':Path('/Users/linxiansheng/Downloads/3D_01-E24-R7电池直焊-候选勿打板_2026-11-05.step'),
 'gerber.zip':Path('/Users/linxiansheng/Downloads/Gerber_01-E24-R7电池直焊-候选勿打板_2026-11-05.zip'),
 'approved.png':Path('/var/folders/bw/xbf2cw9s1bz8_nc3h2wlz6yc0000gn/T/codex-clipboard-cbc51b74-5706-447d-bc9e-ad6d2a83226f.png')}
base=P.parent/'20261105-采购物料3D模型'/'外设-订单SO26110434557'
files.update({'switch.step':base/'C262419-SKHLAJA010-外形占位.step','motor.step':base/'C2682305-LD0832AA-外形占位.step','speaker.step':base/'C49246984-1510-外形占位.step'})
manifest=[]
for name,path in files.items():
 raw=path.read_bytes();dst=inp/name
 if not dst.exists():shutil.copy2(path,dst)
 assert hashlib.sha256(dst.read_bytes()).digest()==hashlib.sha256(raw).digest()
 manifest.append({'file':name,'source':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
(inp/'sources.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
def stats(s):
 b=s.BoundBox
 return {'valid':s.isValid(),'volume':s.Volume,'solids':len(s.Solids),'bbox':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],'size':[b.XLength,b.YLength,b.ZLength]}
report={}
for file in ['pcb.step','switch.step','motor.step','speaker.step']:
 s=Part.read(str(inp/file))
 report[file]={'overall':stats(s),'items':[dict(index=i,**stats(q)) for i,q in enumerate(s.Solids)]}
 print(file,report[file]['overall'],flush=True)
(P/'input-geometry.json').write_text(json.dumps(report,indent=2))
with zipfile.ZipFile(inp/'gerber.zip') as z:
 names=z.namelist();(P/'gerber-list.json').write_text(json.dumps(names,ensure_ascii=False,indent=2))
 for n in names:
  if any(x in n.lower() for x in ['outline','boardoutline','npth','pth']):
   text=z.read(n).decode(errors='replace');(inp/Path(n).name).write_text(text)
   print(n,text[:3000],flush=True)
