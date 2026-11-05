"""Audit fresh EDA snapshots without overwriting the previous release evidence."""
from pathlib import Path
import ast,json,collections,hashlib,zipfile,csv,copy
R=Path(__file__).resolve().parent;OLD=R.parent/'20261029-controller-closeout'
def read(path):
 r=json.loads(path.read_text());assert r.get('type')=='result',r;return r['result']
s=read(R/'snapshots/schematic.json');p=read(R/'snapshots/pcb.json');d=read(R/'snapshots/pcb-drc.json')
assert s['doc']['uuid']=='8c7883d2e7a5118d' and p['doc']['uuid']==d['doc']['uuid']=='9ad23b749a0c2b40'
assert all(x['doc']['parentProjectUuid']=='da0f3deddf6b4ffa81a00b0b085918dd' for x in (s,p,d))
# Reuse only the pure validation function; do not execute the old snapshot loader/writer.
tree=ast.parse((OLD/'scripts/validate-handoff.py').read_text());fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='validate')
ns={'collections':collections};exec(compile(ast.Module(body=[fn],type_ignores=[]),'validate-handoff.py','exec'),ns)
checks=ns['validate'](s,p)
old=read(OLD/'snapshots/06-reopened-schematic.json')
def nc(x):return sorted((c['ref'],str(i['pinNumber']))for c in x['devices']for i in c['pins']if i['noConnected'])
def semantic(x):return {c['props']['Designator']:{'pins':c['pinInfoMap'],'props':c['props']}for c in x['netlist']['components'].values()}
checks.append({'检查':'NC具体位号和引脚集合未漂移','结果':'PASS'if nc(s)==nc(old)else'FAIL','依据或结果':str(nc(s))})
checks.append({'检查':'相对R2网表与器件属性未漂移','结果':'PASS'if semantic(s)==semantic(old)else'FAIL','依据或结果':'比较完整引脚网络及器件属性，不仅比较数量'})
def leaves(x):
 if isinstance(x,list):return sum((leaves(y)for y in x),[])
 if isinstance(x,dict):
  if 'errorType'in x:return [x]
  return leaves(x.get('list',[]))
 return []
errors=leaves(d['drc']);types=collections.Counter(i.get('pinType')for c in s['devices']for i in c['pins']);unknown=[{'ref':c['ref'],'pin':i['pinNumber'],'name':i['pinName'],'net':next(v for v in s['netlist']['components'].values()if v['props']['Designator']==c['ref'])['pinInfoMap'][str(i['pinNumber'])]['net']}for c in s['devices']for i in c['pins']if i.get('pinType')=='Undefined']
bad=copy.deepcopy(s)
for c in bad['netlist']['components'].values():
 if c['props']['Designator']=='U1':c['pinInfoMap']['13']['net']='USB_D_PLUS'
assert any(c['结果']=='FAIL'and c['检查']=='USB数据与ESD'for c in ns['validate'](bad,p))
badp=copy.deepcopy(p);badp['devices'][0]['pads'][0]['net']='INTENTIONALLY_WRONG'
assert any(c['结果']=='FAIL'and c['检查']=='所有焊盘与原理图网络一致'for c in ns['validate'](s,badp))
f=OLD/'AI控制器-R2-原理图与PCB起点.epro2'
with zipfile.ZipFile(f)as z:integrity=z.testzip()is None;chinese=any('升降压电源'in z.read(n).decode('utf8',errors='ignore')for n in z.namelist()if not n.endswith('/'))
report={'scope':'fresh web schematic and PCB snapshots; review only, no circuit changes','schematic_drc':s['passed'],'connection_and_transfer_checks':checks,'negative_tests':2,'pin_types':dict(types),'undefined_chip_pins':sum(x['ref'].startswith('U')for x in unknown),'pcb_drc_passed':d['passed'],'pcb_error_count':len(errors),'pcb_error_types':dict(collections.Counter(e['errorType']for e in errors)),'differential_pairs':d['pairs'],'native_zip_integrity':integrity,'native_chinese_heading':chinese,'full_electrical_acceptance':'NOT_PASSED','formal_product_layout_admission':'NOT_PASSED','manufacturing_release':'NOT_READY','sha256':{str(x.relative_to(R)):hashlib.sha256(x.read_bytes()).hexdigest()for x in (R/'snapshots').glob('*.json')}}
(R/'复验结果.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
for filename,rows,fields in [('连接与转板复验.csv',checks,['检查','结果','依据或结果']),('未定义电气属性.csv',unknown,['ref','pin','name','net'])]:
 with (R/filename).open('w',encoding='utf-8-sig',newline='')as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
print(json.dumps({k:v for k,v in report.items()if k not in ('connection_and_transfer_checks','sha256')},ensure_ascii=False,indent=2));print('Connection checks',collections.Counter(c['结果']for c in checks))
