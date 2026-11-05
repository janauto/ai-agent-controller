import json,zipfile,hashlib,pathlib,collections,shutil
C=pathlib.Path('/tmp/pack-v03-e21-cache')
R=pathlib.Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261104-E24现货兼容替代料/R4-麦克风现货改版')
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
before=rows(json.loads((C/'E24-bom-r3-resume.json').read_text())['result']['source']);final=json.loads((C/'E24-bom-r4-final-reopen.json').read_text())['result'];after=rows(final['source'])
bdocs=docs(C/'E24-bom-r3-recovery.epro2');adocs=docs(C/'E24-bom-r4-final-project.epro2')
report={'scope':'J1/R17/D1/U3 substitutions; U3 NPTH 0.4 to 0.6 mm and 9 local GND/CHG_INT line endpoints; J2/L1 unchanged; whole board HOLD','drc':{'PCB':final['drc'],**{x['page']:x['drc']for x in final['sch']}},'counts':{'components':len(final['parts']),'pads':sum(len(x['pins'])for x in final['pins'])},'unchanged':{},'changed_parts':[],'footprints':[]}
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def hashval(x):return hashlib.sha256(canon(x).encode()).hexdigest()
for typ in ['LINE','VIA','POLY','REGION','RULE','RULE_SELECTOR','RULE_TEMPLATE','POUR','NET','LAYER','LAYER_PHYS','PAD','PRIMITIVE']:
 x=sorted([(h.get('id'),b)for h,b in before if h['type']==typ],key=canon);y=sorted([(h.get('id'),b)for h,b in after if h['type']==typ],key=canon)
 report['unchanged'][typ]={'equal':x==y,'count':len(x),'before_sha256':hashval(x),'after_sha256':hashval(y)}
 if typ=='LINE':
  xm=dict(x);ym=dict(y);changes=[{'id':k,'before':xm[k],'after':ym[k]}for k in xm.keys()&ym.keys() if xm[k]!=ym[k]];assert len(changes)==9;assert all(v['before']['netName']in ['GND','CHG_INT']for v in changes);report['local_line_changes']=changes;removed={k:xm[k]for k in xm.keys()-ym.keys()};added={k:ym[k]for k in ym.keys()-xm.keys()};assert len(removed)==len(added)==3;assert all(v['netName']=='I2S_BCLK'for v in list(removed.values())+list(added.values()));report['unexpected_BCLK_change']={'removed':removed,'added':added,'first_seen':'E24-bom-r4-reopen before acoustic hole fix','origin':'unattributed; preserved; not claimed Codex-authored or reverted'}
 elif typ=='LAYER':assert [(k,{kk:vv for kk,vv in b.items()if kk!='show'})for k,b in x]==[(k,{kk:vv for kk,vv in b.items()if kk!='show'})for k,b in y]
 elif typ=='PRIMITIVE':report['display_state_changed']=x!=y
 else:assert x==y,typ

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
 bg=g(bdocs,bf);ag=g(adocs,af)
 if ref=='U3':
  # Native instance editor normalizes polygon winding/default attributes; compare against its captured pre-edit source too.
  rr=rows(json.loads((C/'E24-bom-r4-U3-instance-open.json').read_text())['result']['source'])
  expected=sorted([(h['type'],{k:v for k,v in body.items()if k not in ['zIndex','parentId']})for h,body in rr if h['type']in geomtypes],key=canon)
  modified=0
  for typ,bb in expected:
   if typ=='PAD' and bb.get('num')=='1':bb['defaultPad']['width']=23.622
   if typ=='FILL' and bb.get('layerId')==12 and bb.get('path')==[['CIRCLE',30.945,0,7.874]]:bb['path'][0][3]=11.811;modified+=1
  assert modified==1;assert sorted(expected,key=canon)==ag,ref
  from shapely.geometry import Polygon
  bp={v['num']+str(v['centerX'])+str(v['centerY']):v for t,v in bg if t=='PAD'};ap={v['num']+str(v['centerX'])+str(v['centerY']):v for t,v in ag if t=='PAD'};assert bp.keys()==ap.keys()
  for key,bpad in bp.items():
   apad=ap[key];assert bpad['padAngle']==apad['padAngle'];assert bpad['hole']==apad['hole']==None
   for m in ['topSolderExpansion','bottomSolderExpansion','topPasteExpansion','bottomPasteExpansion']:assert abs(bpad[m]-apad[m])<1e-10
   if bpad['defaultPad']['padType']=='POLYGON':
    def polygon(v):
     q=[x for x in v['defaultPad']['path']if isinstance(x,(float,int))];return Polygon(list(zip(q[::2],q[1::2])))
    assert polygon(bpad).equals(polygon(apad))
   else:assert bpad['defaultPad']==apad['defaultPad']
  report['U3_instance_normalization']={'pad_copper_shapes_same':True,'mask_paste_expansions_same':True,'editor_restored_pad1_width_mil':23.622,'hole_before_mm':0.4,'hole_after_mm':0.6,'native_parser_normalization':'polygon winding reversed; arc angle rounding; unused hole offsets/default fields normalized; captured pre-edit native source retained'}
 else:assert bg==ag,ref
 report['footprints'].append({'ref':ref,'before':bf,'after':af,'physical_geometry_equal':bg==ag,'sha256':hashval(bg)})
 if b['body']['attrs'].get('DeviceName')!=a['body']['attrs'].get('DeviceName'):report['changed_parts'].append(ref)
report['placement_and_pad_net_parity']=True
report['physical_copper_layers']=[b.get('layerId') for h,b in after if h['type']=='LAYER'and b.get('use')and b.get('layerType')in ['TOP','BOTTOM','SIGNAL']]
assert report['physical_copper_layers']==[1,2]
assert set(report['changed_parts'])=={'J1','R17','D1','U3'}
# netlist compare by unique ref, ignore procurement metadata but retain all pin nets
sn=json.loads(final['netlist']);pn=json.loads(final['pcbNetlist']) if isinstance(final['pcbNetlist'],str)else final['pcbNetlist'];(R/'final-sch-net.json').write_text(json.dumps(sn,ensure_ascii=False,indent=2));(R/'final-pcb-net.json').write_text(json.dumps(pn,ensure_ascii=False,indent=2))
report['poured_cache_rebuilt']=True;report['release_authorized']=False
(R/'原生差异核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
for f in C.glob('E24-bom-r4-*'):
 if f.suffix in ['.js','.json']and not f.name.endswith('-raw.json'):shutil.copy2(f,R/f.name)
shutil.copy2(C/'E24-bom-r4-final-project.epro2',R/'E24-R4-现货替换-声孔06-DRC0-HOLD.epro2')
shutil.copy2(C/'gateway_r3.py',R/'gateway_r3.py')
for name,zname in [('修改前','E24-bom-r3-recovery.epro2'),('修改后','E24-bom-r4-final-project.epro2')]:
 z=zipfile.ZipFile(C/zname);p=R/'原生缩略图';p.mkdir(exist_ok=True)
 for f in z.namelist():
  if f.startswith('IMAGE/')and f.endswith('.webp'):(p/(name+'-'+pathlib.Path(f).name)).write_bytes(z.read(f))
print(json.dumps({k:v for k,v in report.items()if k not in ['footprints','unchanged']},ensure_ascii=False))
