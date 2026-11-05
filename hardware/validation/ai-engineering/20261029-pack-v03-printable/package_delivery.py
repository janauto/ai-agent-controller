from pathlib import Path
import json,hashlib,zipfile,csv,datetime,tempfile,shutil,os
P=Path(__file__).resolve().parent;m=json.loads((P/'part-metadata.json').read_text())
with (P/'打印清单.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f);w.writerow(['STL','零件','尺寸X_mm','尺寸Y_mm','尺寸Z_mm','说明','导入方式'])
 for name,a in m.items():
  if not a['printable']:continue
  b=a['bbox'];w.writerow(['print/'+name+'.stl',a['label'],*[round(b[j+3]-b[j],4)for j in range(3)],a['note'],'分件导入/自动放平台；不要保持整机装配坐标一起打印；不缩放'])
files=['布局与打印说明.md','任务归档.md','设计决策与失败.md','打印清单.csv','PACK_V03.FCStd','PACK_V03_assembly.step','PACK_V03_交互装配.html','PACK_V03_装配爆炸动画.mp4','板框与限高.png','preview_assembled.png','preview_xray.png','preview_exploded.png','preview_mobile.png','layout-v03.json','part-metadata.json','assembly-check.json','handoff-check.json','dxf-check.json','viewer-check.json','交付验证摘要.json','source-rings.json','key-contours.json','outer-reference.brep','inner-cavity.brep','shell-blank.brep','shell-report.json','prepare_layout.py','build_shell.py','build_assembly.py','check_assembly.py','check_handoff.py','export_layout.py','draw_layout.py','viewer.js','build_viewer.mjs','verify_viewer.mjs','capture_animation.mjs','package_delivery.py']
files += [str(f.relative_to(P))for folder in ['layout','print','step']for f in(P/folder).iterdir()if f.is_file()]
files.extend(['video-check.json','交付恢复记录.json']);files=sorted(set(files));assert all((P/f).is_file()and(P/f).stat().st_size>0 for f in files)
stage=Path(tempfile.mkdtemp(prefix='pack-v03-delivery-'));cache={}
for name in files:
 print('stage',name,flush=True);raw=(P/name).read_bytes();cache[name]=raw;dest=stage/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
shots={name:{'captured_at':datetime.datetime.fromtimestamp((P/name).stat().st_mtime).astimezone().isoformat(),'action':action}for name,action in [('preview_assembled.png','浏览器载入同版本108对象'),('preview_xray.png','开启壳体透视'),('preview_exploded.png','爆炸100%，镜头退让后复验'),('preview_mobile.png','390px宽页面无横向溢出') ]}
manifest={'revision':'PACK V0.3 FDM fit study','generated_at':datetime.datetime.now().astimezone().isoformat(),'not_manufacturing_release':True,'units':'mm','source_netlist_sha256':json.loads((P/'handoff-check.json').read_text())['authority']['source_sha256'],'screenshots':shots,'video':'144 native-geometry frames, 12fps, 12s; not continuous operation recording or physical assembly simulation','files':{name:{'bytes':len(cache[name]),'sha256':hashlib.sha256(cache[name]).hexdigest()}for name in files}}
(P/'交付清单.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n');shutil.copyfile(P/'交付清单.json',stage/'交付清单.json');files.append('交付清单.json');target=stage/'PACK_V03_FDM试装与布局机械输入.zip'
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
 for name in files:z.write(stage/name,'PACK_V03/'+name)
with zipfile.ZipFile(target)as z:assert z.testzip()is None
temp=P/('.'+target.name+'.tmp');shutil.copyfile(target,temp);assert hashlib.sha256(temp.read_bytes()).digest()==hashlib.sha256(target.read_bytes()).digest();os.replace(temp,P/target.name)
print(json.dumps({'staging':str(stage),'zip':target.name,'files':len(files),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()},ensure_ascii=False))
