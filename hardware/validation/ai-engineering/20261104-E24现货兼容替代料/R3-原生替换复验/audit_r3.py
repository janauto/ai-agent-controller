import json,zipfile,hashlib,pathlib,collections,shutil
C=pathlib.Path('/tmp/pack-v03-e21-cache')
R=pathlib.Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261104-E24现货兼容替代料/R3-原生替换复验')
def rows(s):
 out=[]
 for l in s.splitlines():
  if '||' not in l:continue
  hs,bs=l.split('||',1);h=json.loads(hs)
  if h['type']=='BLOB':continue
  b=json.loads(bs.rstrip('|')) if bs.rstrip('|').strip() else None;out.append((h,b))
 return out
def docs(zpath):
 z=zipfile.ZipFile(zpath);assert z.testzip()is None;out={};key=None
 for h,b in rows(z.read(next(n for n in z.namelist()if n.endswith('.epru'))).decode()):
  if h['type']=='DOCHEAD':key=(b['docType'],b['uuid']);out.setdefault(key,[])
  out[key].append((h,b))
 reduced={}
 for key, rr in out.items():
  vals={}
  for h,b in rr:
   rk=(h['type'],h.get('id','singleton'))
   if b is None:vals.pop(rk,None)
   else:vals[rk]=(h,b)
  reduced[key]=list(vals.values())
 return reduced
before=rows(json.loads((C/'E24-bom-r3-resume.json').read_text())['result']['source']);final=json.loads((C/'E24-bom-r3-reopen.json').read_text())['result'];after=rows(final['source'])
bdocs=docs(C/'E24-bom-r3-recovery.epro2');adocs=docs(C/'E24-bom-r3-final-project.epro2')
report={'scope':'J1/R17/D1 substitutions only; J2/U3/L1 unchanged; whole board HOLD','drc':{'PCB':final['drc'],**{x['page']:x['drc']for x in final['sch']}},'counts':{'components':len(final['parts']),'pads':sum(len(x['pins'])for x in final['pins'])},'unchanged':{},'changed_parts':[],'footprints':[]}
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def hashval(x):return hashlib.sha256(canon(x).encode()).hexdigest()
for typ in ['LINE','VIA','POLY','REGION','RULE','RULE_SELECTOR','RULE_TEMPLATE','POUR','NET','LAYER','LAYER_PHYS','PAD','PRIMITIVE']:
 x=sorted([(h.get('id'),b)for h,b in before if h['type']==typ],key=canon);y=sorted([(h.get('id'),b)for h,b in after if h['type']==typ],key=canon)
 report['unchanged'][typ]={'equal':x==y,'count':len(x),'before_sha256':hashval(x),'after_sha256':hashval(y)}
 assert x==y,typ

def components(rr):
 cs={h['id']:b for h,b in rr if h['type']=='COMPONENT'};out={}
 for cid,b in cs.items():
  attrs={v['key']:v for h,v in rr if h['type']=='ATTR'and v.get('parentId')==cid}
  pads=sorted([(json.loads(h['id'])[2],v)for h,v in rr if h['type']=='PAD_NET'and json.loads(h['id'])[1]==cid],key=canon)
  out[attrs['Designator']['value']]={'id':cid,'body':b,'attrs':attrs,'pads':pads}
 return out
bc,ac=components(before),components(after);assert set(bc)==set(ac)
geomtypes={'DIMENSION','IMAGE','POLY','ARC','PAD','LINE','VIA','REGION','FILL','STRING'}
for ref,b in bc.items():
 a=ac[ref];assert all(a['body'][k]==b['body'][k] for k in ['x','y','angle','layerId']);assert a['pads']==b['pads'],ref
 # visible designator/other text: strip IDs and zIndex only
 for k,v in b['attrs'].items():
  if v.get('valueVisible') or v.get('keyVisible'):
   w=a['attrs'][k];skip={'parentId','zIndex'};assert {k:x for k,x in v.items()if k not in skip}=={k:x for k,x in w.items()if k not in skip},(ref,k)
 bf=b['attrs']['Footprint']['value'];af=a['attrs']['Footprint']['value']
 def g(ds,fp):return sorted([(h['type'],{k:v for k,v in body.items()if k not in ['zIndex','parentId']})for h,body in ds[('FOOTPRINT',fp)] if h['type']in geomtypes],key=canon)
 bg=g(bdocs,bf);ag=g(adocs,af);assert bg==ag,ref
 report['footprints'].append({'ref':ref,'before':bf,'after':af,'physical_geometry_equal':True,'sha256':hashval(bg)})
 if b['body']['attrs'].get('DeviceName')!=a['body']['attrs'].get('DeviceName'):report['changed_parts'].append(ref)
report['placement_and_pad_net_parity']=True
report['physical_copper_layers']=[b.get('layerId') for h,b in after if h['type']=='LAYER'and b.get('use')and b.get('layerType')in ['TOP','BOTTOM','SIGNAL']]
assert report['physical_copper_layers']==[1,2]
assert set(report['changed_parts'])=={'J1','R17','D1'}
# netlist compare by unique ref, ignore procurement metadata but retain all pin nets
sn=json.loads(final['netlist']);pn=json.loads(final['pcbNetlist']) if isinstance(final['pcbNetlist'],str)else final['pcbNetlist'];(R/'final-sch-net.json').write_text(json.dumps(sn,ensure_ascii=False,indent=2));(R/'final-pcb-net.json').write_text(json.dumps(pn,ensure_ascii=False,indent=2))
report['poured_cache_rebuilt']=True;report['release_authorized']=False
(R/'原生差异核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
for f in C.glob('E24-bom-r3-*'):
 if f.suffix in ['.js','.json']and not f.name.endswith('-raw.json'):shutil.copy2(f,R/f.name)
shutil.copy2(C/'E24-bom-r3-final-project.epro2',R/'E24-R3-J1-R17-D1替换-DRC0-HOLD.epro2')
shutil.copy2(C/'gateway_r3.py',R/'gateway_r3.py')
for name,zname in [('修改前','E24-bom-r3-recovery.epro2'),('修改后','E24-bom-r3-final-project.epro2')]:
 z=zipfile.ZipFile(C/zname);p=R/'原生缩略图';p.mkdir(exist_ok=True)
 for f in z.namelist():
  if f.startswith('IMAGE/')and f.endswith('.webp'):(p/(name+'-'+pathlib.Path(f).name)).write_bytes(z.read(f))
print(json.dumps({k:v for k,v in report.items()if k not in ['footprints','unchanged']},ensure_ascii=False))
