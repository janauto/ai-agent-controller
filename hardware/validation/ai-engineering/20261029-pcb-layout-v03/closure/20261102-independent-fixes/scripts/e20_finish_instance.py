import json,subprocess,sys,math
from pathlib import Path
C=Path('/tmp/pack-v03-e20-cache');D=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes');ref=sys.argv[1];plan=json.loads((C/f'E20-{ref}-instance-geometry-plan.json').read_text());uuid=plan['instance'];name=f'E20-{ref}-native-instance-editor-fix'
if '--verify-only'not in sys.argv:subprocess.run(['python3','/tmp/e20_foot_gateway.py',name,uuid],check=True)
r=json.loads((C/(name+'.json')).read_text())['result'];assert r['saved'] is True
record_map={}
for l in r['after'].splitlines():
 if not l.strip('|'):continue
 h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))if b.rstrip('|')else None;record_map[h.get('id','__'+h['type'])]=[h,b]
rows=[v for v in record_map.values()if v[1]is not None]
meta=next(b for h,b in rows if h['type']=='META');assert meta['source']==plan['baseFootprint']+'|bc7a57808c7f42a395cfb9b79722e494'
actual={b['num']:b for h,b in rows if h['type']=='PAD'};wanted={b['num']:b for h,b in plan['geometry']if h['type']=='PAD'};assert actual.keys()==wanted.keys()
for num,b in wanted.items():
 for k in ['centerX','centerY','defaultPad','topSolderExpansion','bottomSolderExpansion','topPasteExpansion','bottomPasteExpansion']:
  assert actual[num].get(k)==b.get(k),(ref,num,k,actual[num].get(k),b.get(k))
out={'ref':ref,'native_instance':uuid,'source':meta['source'],'saved':r['saved'],'pad_count':len(actual),'pad_xy_shape_mask_paste_equal':True,'main_reopen_and_cam_pending':True};(C/f'E20-{ref}-instance-physical-check.json').write_text(json.dumps(out,indent=2));(D/f'E20-{ref}-instance-physical-check.json').write_text(json.dumps(out,indent=2));print(out)
subprocess.run(['python3','/tmp/e20_foot_gateway.py',f'E20-{ref}-instance-editor-close',uuid],check=True)
if len(sys.argv)>2 and sys.argv[2]!='--verify-only':subprocess.run(['python3','/tmp/e20_gateway.py',f'E20-{sys.argv[2]}-select-instance-pad','bc7a57808c7f42a395cfb9b79722e494'],check=True)
