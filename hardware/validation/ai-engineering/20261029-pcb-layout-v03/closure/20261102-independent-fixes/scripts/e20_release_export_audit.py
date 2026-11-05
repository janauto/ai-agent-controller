from pathlib import Path
import zipfile,json,base64,hashlib,collections
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261102-independent-fixes';C=Path('/tmp/pack-v03-e20-cache')
def parse(s,default=None):
 docs={};cur=default
 for l in s.split('|\n'):
  if not l.strip():continue
  h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))if b.rstrip('|')else None
  if h['type']=='DOCHEAD':cur=b['uuid']
  docs.setdefault(cur,{})[(h['type'],h.get('id',h['type']))]=b
 return{k:{a:b for a,b in v.items()if b is not None}for k,v in docs.items()}
p=C/'E20C-release-full-project-import.epro2';z=zipfile.ZipFile(p);assert z.testzip()is None;docs=parse(z.read(next(n for n in z.namelist()if n.endswith('.epru'))).decode());pcb=docs['fee77b071a08564b'];before=json.loads((C/'E20C-marker-reopened-final.json').read_text())['result'];old=next(iter(parse(before['source'],'fee77b071a08564b').values()));types={'COMPONENT','PAD_NET','LINE','VIA','POLY','PAD','REGION','POUR','RULE','RULE_SELECTOR','RULE_TEMPLATE'}
a={k:v for k,v in old.items()if k[0]in types};b={k:v for k,v in pcb.items()if k[0]in types};serialization_delta=[{'key':k,'editor':a.get(k),'serialized':b.get(k)}for k in set(a)|set(b)if a.get(k)!=b.get(k)]
actual=json.loads((C/'E20D-full-package-main-readback.json').read_text())['result'];readback=next(iter(parse(actual['source'],'fee77b071a08564b').values()));assert {k:v for k,v in old.items()if k[0]!='DOCHEAD'}=={k:v for k,v in readback.items()if k[0]!='DOCHEAD'};assert before['pins']==actual['pins'];assert actual['drc']==[]
schactual=json.loads((C/'E20D-full-package-SCH-readback.json').read_text())['result'];assert schactual['drc']==[]

assert docs['616bf5662e49badb'][('META','META')]['schematic']=='e818a706e231756a';assert docs['88935316f2530796'][('META','META')]['schematic']=='e818a706e231756a';assert docs['e818a706e231756a'][('META','META')]['board']==pcb[('META','META')]['board'];refs={}
for page in['616bf5662e49badb','88935316f2530796']:
 for (t,i),b in docs[page].items():
  if t=='ATTR'and b.get('key')=='Designator'and b.get('value'):refs[b['value']]=page
net=json.loads((C/'E20C-clean-SCH-reopened-final.json').read_text())['result']['netlist'];expected={v['props']['Designator']for v in net['components'].values()};assert expected<=set(refs),(expected-set(refs));assert len(expected)==73
fr=json.loads((C/'E20C-release-footprints.json').read_text())['result'];raw=base64.b64decode(fr['footprintFile']['base64']);lp=C/'PACK-V03-R9E20C-main-footprints.elibz2';lp.write_bytes(raw);lz=zipfile.ZipFile(lp);assert lz.testzip()is None;libdocs={}
for name in lz.namelist():
 if name.endswith(('.epru','.epfu','.elibu')):libdocs.update(parse(lz.read(name).decode()))
# library format uses individual JSON records inside archive when not epru
if not libdocs:
 for name in lz.namelist():
  if name.endswith('.json'):print('library JSON',name)
allids=set(libdocs);assert set(fr['active'])<=allids,(len(allids),lz.namelist())
geomtypes={'PAD','FILL','REGION','LINE','POLY','ARC','CIRCLE','RECT','TEXT','VIA','STRING'}
for uuid in fr['active']+fr['bases']:
 assert uuid in docs and uuid in libdocs
 a={k:v for k,v in docs[uuid].items()if k[0]in geomtypes};b={k:v for k,v in libdocs[uuid].items()if k[0]in geomtypes};assert a==b,uuid
report={'pass':True,'project_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'footprint_library_sha256':hashlib.sha256(raw).hexdigest(),'full_project_crc':'pass','library_crc':'pass','full_schematic_pages':['616bf5662e49badb','88935316f2530796'],'system_designators':sorted(expected),'main_entities':sum(k[0]=='COMPONENT'for k in pcb),'physical_pad_nets':sum(k[0]=='PAD_NET'for k in pcb),'main_geometry_and_rules_equal_to_reopened_final':True,'active_footprint_count':len(fr['active']),'including_base_footprint_count':len(allids),'all_exported_library_geometry_equal':True,'native_board_association':pcb[('META','META')]['board'],'archive_only_schematic':'73b0d3d6ee3a8334','native_package_reimport_project':'e2219daca505415e9a0e0d57bbb42d32','native_package_reimport_drc':actual['drc'],'native_package_schematic_drc':schactual['drc'],'serialized_representation_delta':serialization_delta,'serialized_representation_explanation':'Full EPRU retains five sub-micron historical line records and default rule records omitted/normalized by native loading. Reimported native source equals final editor source in every field except DOCHEAD; all native rules and pins identical. Raw serialized records are not claimed byte-equal.','note':'Archive P2 fragment retained and labelled 99; only associated complete two-page schematic is release schematic. No fabrication data taken from archive.'}
for out in[D,C]:(out/'E20C-final-project-export-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in report.items()if k!='system_designators'},ensure_ascii=False,indent=2))
