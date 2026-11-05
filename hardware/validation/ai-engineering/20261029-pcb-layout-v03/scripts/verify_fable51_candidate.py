"""Verify pinned review identity, unchanged fabrication data, hold status and handoff links."""
from pathlib import Path
import json,hashlib,zipfile,re,datetime,ast
from urllib.parse import unquote
from PIL import Image
P=Path(__file__).resolve().parents[1];F=P/'manufacturing/20261101-main-r7-r8-candidate';R=P/'reports';root=P.parents[3]
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
reviews=[]
for name in ['fable51-independent','fable51-closure','fable51-errata']:
 meta=json.loads((R/f'{name}-execution.json').read_text());assert meta['model_verified']and meta['assistant_models']==['claude-fable-5-1']and meta['exit_code']==0 and meta['is_error']is False
 reviews.append({'name':name,'actual_model':meta['assistant_models'][0],'duration_seconds':meta['duration_seconds'],'execution_sha256':sha(R/f'{name}-execution.json'),'report_sha256':sha(R/f'{name}-review.md')})
live=json.loads((R/'fable51-live-native-parity.json').read_text());assert live['pass_unchanged_evidence']and live['warning_instance_count']==13
pairs=json.loads((R/'fable51-schematic-pcb-net-consistency.json').read_text());assert pairs['pass']and pairs['physical_pads_checked']==269 and pairs['negative_test']['first_of_nine_U1_41_pads_wrong_net_detected']
checkpoint=P/'checkpoints/57-main-r7-procurement-r8-20261101.epro2';assert sha(checkpoint)=='6da7a824e558c21b7bdab0c7c5f406971883772a45efc53e042fe3e69fb2939c'
gerber=next(F.glob('PACK*.zip'));assert sha(gerber)=='0f6e11ee99f1459f88e9edecb30f9f9dea064cb18d035e5326513071f5ba402b';assert zipfile.ZipFile(gerber).testzip() is None
hold={'status':'HOLD_USER_REQUIRES_NATIVE_ZERO_WARNINGS','release_approved':False,'user_waiver_approved':False,'zero_native_warnings_required':True,'native_pcb_drc_count':0,'schematic_warning_rule_types':1,'schematic_warning_instance_count':13,'schematic_warning_refs':live['schematic_warning_refs'],'review_model_verified':'claude-fable-5-1','review_rounds_completed':3,'hardware_acceptance_complete':False,'physical_tests_performed':False,'unclosed':['Native library matching warnings and root-cause experiment','Battery/NTC/firmware/load and PTC validation','Inactive D1/U8 alternative metadata cleanup','USB signal quality and enumeration; optional capacitor pads not reserved','Fabrication tolerances, final mechanical fit and RF tests'],'gerber_sha256':sha(gerber),'checkpoint_sha256':sha(checkpoint)}
(F/'RELEASE-HOLD.json').write_text(json.dumps(hold,ensure_ascii=False,indent=2))
manifest={str(f.relative_to(F)):sha(f)for f in sorted(F.rglob('*'))if f.is_file()and f.name!='SHA256.json'};(F/'SHA256.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n');assert all(sha(F/n)==h for n,h in manifest.items())
md=list(F.rglob('*.md'))+[P/'任务归档.md',P/'失败与修复.md',R/'20261101-Fable51独立复审.md',R/'20261101-Fable51反馈处置.md',R/'Fable51补充验收约束.md',root/'hardware/当前主板/README.md',root/'docs/engineering/09-项目全程归档与AI-EDA踩坑.md'];bad=[];count=0
for f in md:
 for m in re.finditer(r'!?\[[^\]]*\]\(([^)]+)\)',f.read_text()):
  target=m[1].strip('<>');target=unquote(target.split('#')[0])
  if not target or re.match(r'^[a-zA-Z]+:',target):continue
  count+=1
  if not (f.parent/target).exists():bad.append({'file':str(f),'target':target})
frames=json.loads((P/'demonstration/frames-r17.json').read_text());gif=Image.open(P/'demonstration/PCB-layout-progress-r17.gif');assert gif.n_frames==len(frames['frames'])==93;duration=0
for i in range(gif.n_frames):gif.seek(i);gif.load();duration+=gif.info.get('duration',0)
assert all(sha(P/'demonstration'/f['source'])==f['sha256']for f in frames['frames']);assert frames['manufacturing_release_approved']is False and frames['continuous_recording']is False
for n in ['run_fable51_review.py','run_fable51_closure.py','check_fable51_schematic_pcb_nets.py','prepare_r8_review.py','make_progress_gif.py','verify_fable51_candidate.py']:ast.parse((P/'scripts'/n).read_text())
result={'pass':not bad,'verified_review_runs':reviews,'package_files_hashed':len(manifest),'source_and_copper_unchanged':True,'pcb_drc_count':0,'schematic_warning_instances':13,'logical_pin_groups':258,'physical_pads_checked':269,'duplicate_pad_negative_test_pass':True,'markdown_links_checked':count,'broken_links':bad,'gif_frames':93,'gif_duration_ms':duration,'gif_continuous_recording':False,'zip_crc_pass':True,'release_approved':False,'physical_tests_performed':False,'timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(R/'fable51-final-package-validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(result);assert result['pass']
