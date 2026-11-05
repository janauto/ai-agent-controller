import json,zipfile
from pathlib import Path
C=Path('/tmp/pack-v03-e20-cache');z=zipfile.ZipFile(C/'E20-main-USB-save-close.epro2');s=z.read(next(n for n in z.namelist()if n.endswith('.epru'))).decode();docs={};cur=None
for l in s.splitlines():
 if not l.strip('|'):continue
 h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))if b.rstrip('|')else None
 if h['type']=='DOCHEAD':cur=b['uuid'];docs.setdefault(cur,{})
 key=h.get('id','__'+h['type']);docs[cur][key]=[h,b]
docs={k:[v for v in d.values()if v[1] is not None]for k,d in docs.items()};(C/'E20-main-embedded-library.json').write_text(json.dumps(docs));r=json.loads((C/'E20-main-reopened-read.json').read_text())['result'];out={}
for c in r['components']:
 if c['designator']not in['D1','U4','U5','U8','SW5','SW6','SW7']:continue
 dev=c['component']['uuid']['uuid'];meta=next(b for h,b in docs[dev]if h['type']=='META');att=meta['attributes'];out[c['designator']]={'componentId':c['primitiveId'],'deviceId':dev,'deviceSource':meta['source'],'baseFootprint':att['Footprint'],'baseName':json.loads(att['FootprintName'])['name'],'privateFootprint':c['footprint']['uuid'],'basePresent':att['Footprint'] in docs}
print(out);(C/'E20-instance-binding-plan.json').write_text(json.dumps(out,indent=2))
