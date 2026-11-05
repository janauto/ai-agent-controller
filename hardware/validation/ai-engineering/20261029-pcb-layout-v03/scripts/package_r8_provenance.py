"""Bind R8 candidate CAM to the final reopened native snapshot; do not overwrite R7."""
import base64,hashlib,io,json,zipfile
from pathlib import Path
P=Path(__file__).resolve().parents[1];F=P/'manufacturing/20261101-main-r7-r8-candidate';F.mkdir(exist_ok=True)
def read(name):return json.loads((P/name).read_text())['result']
def sha(raw):return hashlib.sha256(raw).hexdigest()
def digest(source):
 rows=[]
 for line in source.splitlines():
  if '||' not in line:continue
  h,b=line.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))
  if h['type'] in ['DOCHEAD','CANVAS']:continue
  if h['type']=='PRIMITIVE' and set(b)=={'display'}:continue
  if h['type']=='LAYER':b={k:v for k,v in b.items() if k!='show'}
  rows.append([h['type'],h.get('id'),b])
 return sha(json.dumps(sorted(rows,key=lambda r:(r[0],str(r[1]))),sort_keys=True,separators=(',',':')).encode())
s='snapshots/main-r7-r8b-final-reopened.json';e='snapshots/main-r7-r8b-gerber-export.json';a='snapshots/main-r7-r8b-assembly-export.json';d=read(s);ex=read(e);assembly=read(a)
assert not d['drc'] and len(d['devices'])==65
hashes=[digest(x) for x in [d['source'],ex['sourceBefore'],ex['sourceAfter'],assembly['sourceAfter']]]
assert len(set(hashes))==1,hashes
raw=base64.b64decode(ex['base64']);(F/'native-gerber.zip').write_bytes(raw);z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip() is None
assert all('/' not in name and '\\' not in name for name in z.namelist());z.extractall(F/'native-gerber')
(F/'assembly').mkdir(exist_ok=True)
for f in assembly['files']:
 assert Path(f['name']).name==f['name'];(F/'assembly'/f['name']).write_bytes(base64.b64decode(f['base64']))
report={'pass':True,'source_snapshot':s,'source_snapshot_sha256':sha((P/s).read_bytes()),'export_evidence':e,'export_evidence_sha256':sha((P/e).read_bytes()),'assembly_evidence':a,'final_snapshot_normalized_sha256':hashes[0],'export_source_before_normalized_sha256':hashes[1],'export_source_after_normalized_sha256':hashes[2],'assembly_source_normalized_sha256':hashes[3],'four_normalized_hashes_equal':True,'native_file_sha256':{f.name:sha(f.read_bytes()) for f in (F/'native-gerber').iterdir()},'scope':'CAM provenance only; schematic ATTRMATCHCODE deviations remain visible and need disposition; not physical acceptance'}
(P/'reports/main-r7-r8-export-provenance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('R8 native CAM and assembly provenance PASS',hashes[0])
