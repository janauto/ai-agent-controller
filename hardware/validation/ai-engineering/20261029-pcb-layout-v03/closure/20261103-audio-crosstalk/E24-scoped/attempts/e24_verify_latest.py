from pathlib import Path
import json,datetime,hashlib,zipfile,re
c=Path('/tmp/pack-v03-e21-cache');e=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261103-audio-crosstalk/E24-scoped');v=json.loads((c/'E24-amp-improved-reopen.json').read_text())['result'];assert v['drc']==[] and v['saved'] and v['closed']
def sem(s,ex):return{(h['type'],h.get('id')):b for h,b in (map(json.loads,x.split('||',1))for x in s.split('|\n')if x.strip())if h['type']not in ex}
assert sem(v['source'],{'DOCHEAD','POURED'})==sem(v['before'],{'DOCHEAD','POURED'})
b=json.loads((c/'E24-baseline-readback.json').read_text())['result'];aa=sem(b['source'],{'DOCHEAD','POURED','LINE','VIA'});bb=sem(v['source'],{'DOCHEAD','POURED','LINE','VIA'});diff=[k for k in aa.keys()|bb.keys()if aa.get(k)!=bb.get(k)];assert diff==[('LAYER','["LAYER",57]')],diff
native=e.parent/'E24-amp-improved-recovery.epro2';z=zipfile.ZipFile(native);assert z.testzip()is None
verify={'time':datetime.datetime.now().astimezone().isoformat(),'native_drc':[],'saved_reopened':True,'reopen_semantic_equal':True,'nonrouting_diff_only':diff,'native_zip_crc':'pass','native_sha256':hashlib.sha256(native.read_bytes()).hexdigest(),'native_entry_count':len(z.namelist()),'release':'HOLD','physical_test':'NOT_RUN','fabrication_CAM_updated':False};(e/'checks/E24-latest-verification.json').write_text(json.dumps(verify,ensure_ascii=False,indent=2))
bad=[]
for f in [e/'README.md',e/'Fable阶段反馈处置.md']:
 for link in re.findall(r'\]\(([^)]+)\)',f.read_text()):
  if not link.startswith(('http','#'))and not(f.parent/link.split('#')[0]).exists():bad.append((str(f),link))
assert not bad,bad
(e/'checks/E24-document-link-check.json').write_text(json.dumps({'checked':['README.md','Fable阶段反馈处置.md'],'missing':bad},ensure_ascii=False,indent=2))
with(e/'milestones.jsonl').open('a')as f:
 for name,status in [('E24-amp-replacement-repour','试改重铺，2项GND连接错误'),('E24-amp-ground-bridge-repour','一条短地连接恢复完整DRC0'),('E24-amp-improved-reopen','最新保存重开完整DRC0，HOLD')]:
  fp=c/(name+'.json');f.write(json.dumps({'id':name,'recorded_at':datetime.datetime.now().astimezone().isoformat(),'artifact_mtime':datetime.datetime.fromtimestamp(fp.stat().st_mtime).astimezone().isoformat(),'result':status,'evidence':'checks/'+fp.name,'release':'HOLD'},ensure_ascii=False)+'\n')
print('latest source scope, reopen, ZIP CRC and archive links passed; HOLD')
