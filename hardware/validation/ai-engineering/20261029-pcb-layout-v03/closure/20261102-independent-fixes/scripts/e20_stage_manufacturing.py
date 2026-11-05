from pathlib import Path
import json,base64,zipfile,hashlib,io
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');F=P/'manufacturing/20261102-main-r9-e20-candidate';F.mkdir(exist_ok=True);manifest={}
for name,key in [('E20-export-native-gerber',None),('E20-export-native-assembly','files'),('E20-export-native-footprints','footprintFile')]:
 r=json.loads((C/(name+'.json')).read_text())['result'];fs=r[key]if key else r;fs=fs if isinstance(fs,list)else[fs]
 for f in fs:
  data=base64.b64decode(f['base64']);assert len(data)==f['size'];filename=Path(f['name']).name;assert filename==f['name'];dest=F/filename;dest.write_bytes(data);manifest[filename]={'sha256':hashlib.sha256(data).hexdigest(),'size':len(data),'source':name}
  if name=='E20-export-native-gerber':
   z=zipfile.ZipFile(io.BytesIO(data));assert z.testzip()is None;target=F/'native-gerber';target.mkdir(exist_ok=True)
   for n in z.namelist():
    p=Path(n);assert not p.is_absolute()and'..'not in p.parts
    if not n.endswith('/'):(target/p.name).write_bytes(z.read(n))
  if name=='E20-export-native-footprints':assert zipfile.ZipFile(io.BytesIO(data)).testzip()is None
(F/'NATIVE-EXPORT-MANIFEST.json').write_text(json.dumps({'release_approved':False,'physical_tests_performed':False,'files':manifest},ensure_ascii=False,indent=2));print({k:v['size']for k,v in manifest.items()})
