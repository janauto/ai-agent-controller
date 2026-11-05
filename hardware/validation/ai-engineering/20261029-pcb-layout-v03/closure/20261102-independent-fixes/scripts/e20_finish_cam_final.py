from pathlib import Path
import json,base64,zipfile,io,hashlib,shutil,sys
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');D=P/'closure/20261102-independent-fixes';F=P/'manufacturing/20261102-main-r9-e20-candidate';sys.path.insert(0,str(P/'scripts'))
from finish_silkscreen_cam import geometry,GerberFile,Region,MM,polygons,g,box,set_precision,unary_union
r=json.loads((C/'E20C-export-native-gerber-final.json').read_text())['result'];raw=base64.b64decode(r['base64']);assert len(raw)==r['size'];z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip()is None
old=F/'history/02-before-polarity-mark';old.mkdir(parents=True,exist_ok=True)
if(F/'native-gerber').exists():assert not(old/'native-gerber').exists();shutil.move(str(F/'native-gerber'),str(old/'native-gerber'))
source=F/'native-gerber';source.mkdir();(F/(r['name']+'.zip')).write_bytes(raw)
for n in z.namelist():
 if n.endswith('/'):continue
 assert Path(n).name==n;(source/n).write_bytes(z.read(n))
dest=F/'cam-gerber';
if dest.exists():shutil.move(str(dest),str(old/'cam-gerber'))
dest.mkdir()
for p in source.iterdir():shutil.copyfile(p,dest/p.name)
plan=json.loads((C/'E20-final-silkscreen-envelopes.json').read_text());report={'scope':'Silkscreen-only manufacturing trim; all other file bytes preserved','pass':True,'layers':{},'unchanged_files':{},'native_zip_sha256':hashlib.sha256(raw).hexdigest(),'refs_checked':len(plan)}
for side,name,ext,mext in[(1,'Top','GTO','GTS'),(2,'Bottom','GBO','GBS')]:
 fn=f'Gerber_{name}SilkscreenLayer.{ext}';ink=geometry(GerberFile.open(source/fn));mask=geometry(GerberFile.open(source/f'Gerber_{name}SolderMaskLayer.{mext}'));expected=set_precision(ink.intersection(g.OUTLINE.buffer(-.3)).difference(mask.buffer(.15002,resolution=128)),.00001);expected=unary_union([p for p in polygons(expected)if p.area>=.0025]);objects=[]
 for p in sorted(polygons(expected),key=lambda p:-p.area):
  objects.append(Region(list(p.exterior.coords),[None]*(len(p.exterior.coords)-1),unit=MM,polarity_dark=True));objects.extend(Region(list(r.coords),[None]*(len(r.coords)-1),unit=MM,polarity_dark=False)for r in p.interiors)
 GerberFile(objects=objects).save(dest/fn);actual=geometry(GerberFile.open(dest/fn));dif={q['ref']:ink.intersection(box(*q['bounds_mm']).buffer(.03)).symmetric_difference(actual.intersection(box(*q['bounds_mm']).buffer(.03))).area for q in plan if q['side']==side};row={'removed_ink_mm2':ink.difference(expected).area,'roundtrip_difference_mm2':actual.symmetric_difference(expected).area,'mask_gap_mm':actual.distance(mask),'outside_board_mm2':actual.difference(g.OUTLINE).area,'reference_differences_mm2':dif,'max_reference_difference_mm2':max(dif.values())};row['pass']=row['mask_gap_mm']>=.15 and row['outside_board_mm2']<1e-7 and row['roundtrip_difference_mm2']<.001 and row['max_reference_difference_mm2']<.001;report['layers'][name]=row;report['pass']&=row['pass'];print(name,row,flush=True)
for p in source.iterdir():
 if p.suffix in['.GTO','.GBO']:continue
 assert p.read_bytes()==(dest/p.name).read_bytes();report['unchanged_files'][p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
for p in[C,D]:(p/'E20C-final-silkscreen-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('PASS',report['pass']);assert report['pass']
