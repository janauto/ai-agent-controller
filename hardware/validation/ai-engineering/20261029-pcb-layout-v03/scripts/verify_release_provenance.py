"""Bind final native snapshot, unchanged metadata, and fresh Gerber export."""
import base64,hashlib,io,json,shutil,zipfile
from pathlib import Path
P=Path(__file__).resolve().parents[1]
s=P/'snapshots/main-r7-20261101-usb-guard-final-reopened.json'
old=P/'snapshots/main-r7-20261101-supplier-fixed-reopened.json'
e=P/'snapshots/main-r7-20261101-provenanced-gerber.json'
d=json.loads(s.read_text())['result'];o=json.loads(old.read_text())['result'];ex=json.loads(e.read_text())['result']
assert d['devices']==o['devices'] and d['netlist']==o['netlist'] and d['rules']==o['rules']
def digest(source):
    rows=[]
    for line in source.splitlines():
        if '||'not in line:continue
        h,b=line.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))
        if h['type']in ['DOCHEAD','CANVAS']:continue
        # These records only control the chosen visible face, not geometry.
        if h['type']=='PRIMITIVE' and set(b)=={'display'}:continue
        if h['type']=='LAYER':b={k:v for k,v in b.items()if k!='show'}
        rows.append([h['type'],h.get('id'),b])
    return hashlib.sha256(json.dumps(sorted(rows,key=lambda r:(r[0],str(r[1]))),sort_keys=True,separators=(',',':')).encode()).hexdigest()
hashes=[digest(x)for x in [d['source'],ex['sourceBefore'],ex['sourceAfter']]]
assert len(set(hashes))==1,hashes
def pad_digest(data):
    value={v['component']['designator']:v['component']['pads']for v in data['devices']}
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
pad_hashes=[pad_digest(o),pad_digest(d)];assert len(set(pad_hashes))==1
f=P/'manufacturing/20261101-main-r7-release';f.mkdir(exist_ok=True)
raw=base64.b64decode(ex['base64']);(f/'native-gerber.zip').write_bytes(raw)
z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip()is None;z.extractall(f/'native-gerber')
shutil.copytree(P/'manufacturing/20261101-main-r7-prototype/assembly',f/'assembly',dirs_exist_ok=True)
r={'pass':True,'source_snapshot':str(s.relative_to(P)),'source_snapshot_sha256':hashlib.sha256(s.read_bytes()).hexdigest(),
   'older_metadata_snapshot':str(old.relative_to(P)),'older_metadata_sha256':hashlib.sha256(old.read_bytes()).hexdigest(),
   'all_component_objects_identical':True,'netlist_identical':True,'design_rules_identical':True,
   'export_evidence':str(e.relative_to(P)),'export_evidence_sha256':hashlib.sha256(e.read_bytes()).hexdigest(),
   'export_before_after_physical_source_sha256':hashes[0],
   'final_snapshot_normalized_sha256':hashes[0],'export_source_before_normalized_sha256':hashes[1],
   'export_source_after_normalized_sha256':hashes[2],'three_normalized_hashes_equal':True,
   'older_pad_nets_sha256':pad_hashes[0],'final_pad_nets_sha256':pad_hashes[1],'pad_nets_identical':True,
   'view_exclusions':['DOCHEAD timestamps','CANVAS','PRIMITIVE with only display field','LAYER.show (layer use/type and all other fields retained)'],
   'zip_sha256':hashlib.sha256(raw).hexdigest(),
   'native_file_sha256':{a.name:hashlib.sha256(a.read_bytes()).hexdigest()for a in(f/'native-gerber').iterdir()},'identity':d['identity']}
(P/'reports/main-r7-20261101-release-provenance.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
print('Final metadata/netlist/rules/export provenance PASS',hashes[0])
