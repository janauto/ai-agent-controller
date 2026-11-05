"""Compare checkpoint pages with reopened source, excluding serialization/display bookkeeping."""
import json,zipfile,hashlib
from pathlib import Path
P=Path(__file__).resolve().parents[1]
def parse(text):
 for l in text.splitlines():
  try:h,b=l.split('||',1);yield json.loads(h),json.loads(b.rstrip('|'))
  except (ValueError,json.JSONDecodeError):continue
def records(items):
 items=list(items);components={h['id']:b for h,b in items if h['type']=='COMPONENT'}
 out={}
 for h,b in items:
  if h['type']in ['DOCHEAD','CANVAS','META','ELE_PLACEHOLDER']:continue
  b=dict(b);b.pop('zIndex',None)
  if h['type']=='ATTR' and b.get('key')=='Footprint' and b.get('value') is None:
   fp=components.get(b.get('parentId'),{}).get('attrs',{}).get('FootprintName')
   if fp:b['value']=json.loads(fp).get('uuid')
  if b.get('strikeout') is False:b.pop('strikeout')
  out[(h['type'],str(h.get('id')))]=b
 return out
z=zipfile.ZipFile(P/'checkpoints/57-main-r7-procurement-r8-20261101.epro2');native=z.read(next(n for n in z.namelist() if n.endswith('.epru'))).decode();docs={};cur=None
for h,b in parse(native):
 if h['type']=='DOCHEAD':cur=b.get('uuid');docs[cur]=[]
 if cur:docs[cur].append((h,b))
r=[]
for pg in json.loads((P/'snapshots/r5-r8-final-reopened.json').read_text())['result']['pages']:
 a,b=records(docs[pg['page']]),records(parse(pg['source']));diff=[{'key':list(k),'checkpoint':a.get(k),'reopened':b.get(k)} for k in a.keys()|b.keys() if a.get(k)!=b.get(k)]
 r.append({'page':pg['page'],'pass':not diff,'record_count':len(b),'differences':diff})
out={'pass':all(x['pass'] for x in r),'pages':r,'excluded':'DOCHEAD/CANVAS/META packaging, ELE_PLACEHOLDER serialization, display order zIndex, explicit strikeout=false vs absent default; null Footprint ATTR resolved from its explicit COMPONENT.FootprintName UUID; all effective attribute values, geometry, model bindings and wire records checked'}
(P/'reports/r8-checkpoint-schematic-parity-final.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print([(x['page'],x['pass'],len(x['differences'])) for x in r]);assert out['pass']
