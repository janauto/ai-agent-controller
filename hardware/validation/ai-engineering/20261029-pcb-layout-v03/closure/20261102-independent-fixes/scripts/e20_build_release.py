from pathlib import Path
import json,zipfile,shutil,hashlib,re,datetime
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261102-independent-fixes';C=Path('/tmp/pack-v03-e20-cache');F=P/'manufacturing/20261103-main-r9-e20c-bare-prototype';PRE=P/'manufacturing/20261102-main-r9-e20-candidate';F.mkdir(exist_ok=True)
for x in ['01-native','02-assembly','03-validation/claude','04-audit-native-gerber']:(F/x).mkdir(parents=True,exist_ok=True)
for name in ['E20C-final-project-export-verification.json','E20C-final-BOM-CPL-verification.json','E20C-final-electrical-verification.json','E20C-v4193-verification.json','E20C-final-silkscreen-validation.json','E20C-polarity-only-delta.json']:assert json.loads((D/name).read_text())['pass'],name
for pre in ['fable51-e20c-final','fable51-e20c-release-closure-r2','fable51-e20c-mask-addendum']:
 e=json.loads((P/'reports'/f'{pre}-execution.json').read_text());assert e['model_verified']and e['exit_code']==0 and not e['is_error'];
 for suf in ['review.md','execution.json']:shutil.copy2(P/'reports'/f'{pre}-{suf}',F/'03-validation/claude'/f'{pre}-{suf}')
shutil.copy2(C/'E20C-release-full-project-import.epro2',F/'01-native/PACK-V03-R9E20C-FULL-PROJECT.epro2');shutil.copy2(C/'PACK-V03-R9E20C-main-footprints.elibz2',F/'01-native/PACK-V03-R9E20C-main-footprints.elibz2')
shutil.copy2(PRE/'PACK-V03-R9E20C-2L-NATIVE-POLARITY.zip',F/'04-audit-native-gerber/NATIVE-UNCROPPED-SILK-NOT-FOR-UPLOAD.zip')
cam=F/'PACK-V03-R9E20C-2L-FAB-CAM.zip'
with zipfile.ZipFile(cam,'w',zipfile.ZIP_DEFLATED)as z:
 for p in sorted((PRE/'cam-gerber').iterdir()):
  if p.is_file():z.write(p,p.name)
for n in ['BOM-UTF8.csv','CPL-ALL-NATIVE-UTF8.csv','CPL-PURCHASED-PARTS-UTF8.csv']:shutil.copy2(PRE/n,F/'02-assembly'/n)
shutil.copy2(D/'E20C-手工装配与样板验收.md',F/'02-assembly/E20C-手工装配与样板验收.md');shutil.copy2(D/'E20C-assembly-pad-numbering.png',F/'02-assembly/E20C-assembly-pad-numbering.png')
# self-contained validation report and its direct evidence links
src=(D/'E20C-修改前后对比与打样验收.md').read_text();src=src.replace('../../manufacturing/20261103-main-r9-e20c-bare-prototype/README.md','../README.md').replace('../../reports/','claude/');seen=set()
def copy_local(n):
 if n in seen or n.startswith(('http:','https:','#','../','claude/')):return
 q=D/n
 if not q.is_file():raise ValueError('missing evidence '+n)
 seen.add(n);shutil.copy2(q,F/'03-validation'/n)
 if q.suffix=='.md':
  for link in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',q.read_text()):copy_local(link)
for n in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',src):copy_local(n)
(F/'03-validation/验收报告.md').write_text(src)
for n in ['E20C-GIF-frames.json','E20C-v4193-verification.json']:shutil.copy2(D/n,F/'03-validation'/n)
readme='''# PACK V0.3 / R9E20C 唯一主板打样交付包

**状态：可用于裸板原型试制。整机产品仍待实体测试；尚未下单或焊接。**

只向板厂上传 **[PACK-V03-R9E20C-2L-FAB-CAM.zip](PACK-V03-R9E20C-2L-FAB-CAM.zip)**。本包使用最终CAM，已做丝印避让；不要上传04目录中的原始未裁剪丝印包或旧R7/R8/R9E19候选包。

|用途|文件|
|---|---|
|裸板生产|[唯一工厂CAM ZIP](PACK-V03-R9E20C-2L-FAB-CAM.zip)|
|可维护完整源工程|[完整EPRO2](01-native/PACK-V03-R9E20C-FULL-PROJECT.epro2)，包含主板、完整P1/P2和嵌入库；99归档P2片段仅留作迁移恢复|
|主板相关封装|[31个封装库](01-native/PACK-V03-R9E20C-main-footprints.elibz2)：26个活动封装加5个原生实例继承底库|
|采购|[BOM](02-assembly/BOM-UTF8.csv)：32行、61颗；J5–8是焊线铜盘，不购买连接器|
|位置/方向|[65实体CPL](02-assembly/CPL-ALL-NATIVE-UTF8.csv)、[61采购件CPL](02-assembly/CPL-PURCHASED-PARTS-UTF8.csv)，不等于已完成SMT装配工艺审核|
|手工装配|[焊盘编号、接口网络、极性及测试顺序](02-assembly/E20C-手工装配与样板验收.md)|
|验收与前后对比|[验收报告](03-validation/验收报告.md)，含真实Fable 5.1审查、原生双零和CAM检查|
|过程回放|[本轮12帧GIF，非连续录屏](03-validation/E20C-真实阶段截图-非连续录屏.gif)|
|完整性|[机器可读清单](RELEASE-MANIFEST.json)、[SHA256](SHA256SUMS.txt)|

## 制板参数与交付边界

- FR4、**2层、24×94.5mm、标称1.2mm**；轮廓、孔位、铜、阻焊、锡膏和字符按CAM。不要使用V-cut裁切此轮廓。
- 打样建议外层1oz、沉金、绿油白字，以支持0.4mm间距U5及手工热风焊接；这些是下单工艺选择，不是声称已下单的结果。孔/过孔是否盖油按Gerber，不让通用选项覆盖细间距焊盘。
- U10实际阻焊是1:1铜边开窗；U6外扩约0.051mm。已披露并经Fable复核支持裸板试制。板厂若提出工艺外扩调整，应给出反馈供复核，不授权未经检查改铜、改网络或改U5锡膏开口。
- 裁剪仅作用两面丝印；相对于本次native输出，其余15个文件字节不变。最终丝印距阻焊≥0.150012mm，板外墨0，65位号及D1阴极条保留。
- 上传后仍核对板厂识别为2层/24×94.5mm/1.2mm、PTH/NPTH和两面方向。报价页的价格不是本项目已支付/已投板证明。
- 本次不交付按键小板layout。完整原理图73件，主板65实体；外置SW1–4/J9–12不在主板BOM和CPL内。
- 真实采购按BOM：特别是L1为XFL4020-222MEC、2.2µH，不按旧相容封装名称误购3.3µH。

## 当前工程和已通过项目

[嘉立创原生交付工程](https://pro.lceda.cn/editor#id=99387c22eda1480dbc72a11b2276c97f)：`01交付-E20C主板-仅裸板试制`内的`01打样PCB-E20C-双层-DRC0`。

原生13项库匹配已消除，完整原理图/主板检查为0。规则不放宽、不屏蔽。269物理焊盘、采购、BOM/CPL、原生实例、CAM和关闭重开/独立导入检查通过；刷新到V4.1.93再次通过。最终完整EPRO2实际再次导入，未丢P2页。

实体装配、USB枚举/边沿、充电/电池NTC、扬声器/马达负载、温升/EMC和装壳公差未实测，不在本次“裸板试制”放行范围。此包不证明整机焊接后必然一次成功。
'''
(F/'README.md').write_text(readme)
manifest={'revision':'PACK-V03-R9E20C','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'bare_pcb_prototype_release_approved':True,'assembled_product_release_approved':False,'order_placed':False,'physical_tests_performed':False,'project_uuid':'99387c22eda1480dbc72a11b2276c97f','pcb_uuid':'fee77b071a08564b','schematic_uuid':'e818a706e231756a','sch_native_warnings':0,'pcb_native_drc_count':0,'rules_relaxed':False,'warnings_suppressed':False,'stackup':{'copper_layers':2,'nominal_thickness_mm':1.2,'outline_envelope_mm':[24,94.5]},'bom_purchased_quantity':61,'cpl_entities':65,'model':'claude-fable-5-1','model_identity_verified':True,'native_editor_versions_checked':['4.1.78','4.1.93'],'factory_upload':cam.name,'files':{}}
for p in sorted(F.rglob('*')):
 if p.is_file()and p.name not in['SHA256SUMS.txt','RELEASE-MANIFEST.json']:manifest['files'][p.relative_to(F).as_posix()]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
(F/'RELEASE-MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));hashes={p.relative_to(F).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(F.rglob('*'))if p.is_file()and p.name!='SHA256SUMS.txt'};(F/'SHA256SUMS.txt').write_text(''.join(h+'  '+n+'\n'for n,h in hashes.items()))
# link and ZIP integrity verification
broken=[]
for p in F.rglob('*.md'):
 for link in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',p.read_text()):
  if link.startswith(('http:','https:','#')):continue
  if not(p.parent/link).exists():broken.append([str(p.relative_to(F)),link])
assert not broken,broken
for p in F.rglob('*'):
 if p.is_file()and p.suffix in['.zip','.epro2','.elibz2']:assert zipfile.ZipFile(p).testzip()is None,p
bundle=F.parent/'PACK-V03-R9E20C-裸板试制交付包.zip'
with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED)as z:
 for p in sorted(F.rglob('*')):
  if p.is_file():z.write(p,Path(F.name)/p.relative_to(F))
assert zipfile.ZipFile(bundle).testzip()is None
result={'pass':True,'file_count':len(hashes)+1,'broken_links':broken,'factory_zip_sha256':hashlib.sha256(cam.read_bytes()).hexdigest(),'bundle_sha256':hashlib.sha256(bundle.read_bytes()).hexdigest(),'bundle_bytes':bundle.stat().st_size};(D/'E20C-delivery-package-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
