"""Check saved R3 preserves every device and pin net, plus compact page and labels."""
from pathlib import Path
import json
R=Path(__file__).resolve().parent
b=json.loads((R/'before.json').read_text())['result'];d=json.loads((R/'final-verified.json').read_text())['result']
e=json.loads((R/'expected-nets.json').read_text());cs=d['netlist']['components']
a={c['props']['Designator']:{k:v['net'] for k,v in c['pinInfoMap'].items()} for c in cs.values()}
assert a==e,'Pin/net map changed'
assert len(cs)==56 and sum(map(len,a.values()))==244
assert d['passed'] is True and not d['drc']
assert len(d['texts'])==12 and len(d['rectangles'])==8
bp={c['props']['Designator']:c['props'] for c in b['netlist']['components'].values()}
pdiff=[]
for c in cs.values():
 ref=c['props']['Designator']
 for k in set(bp[ref])|set(c['props']):
  if bp[ref].get(k)!=c['props'].get(k):pdiff.append((ref,k,bp[ref].get(k),c['props'].get(k)))
assert not pdiff,pdiff
sheet={}
for l in d['source'].splitlines():
 if '||' not in l:continue
 h,v=l.split('||',1);h=json.loads(h);v=json.loads(v.rstrip('|'))
 if h['type']=='ATTR' and v.get('parentId')=='877ccf3afc4a6ca6':sheet[v.get('key')]=v.get('value')
print('Sheet:',sheet)
assert abs(float(sheet['Width'])*.254-560)<.01
assert abs(float(sheet['Height'])*.254-520)<.01
result={'devices':56,'pins':244,'pin_net_map_unchanged':True,'device_properties_unchanged':True,'drc_passed':True,'drc_findings':0,'frames':8,'text_objects':12,'sheet_mm':[560,520],'verified_after_browser_reload':True}
(R/'验收结果.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2))
