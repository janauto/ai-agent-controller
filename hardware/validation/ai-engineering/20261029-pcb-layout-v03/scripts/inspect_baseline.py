#!/usr/bin/env python3
"""Extract native baseline libraries without changing the source project."""
import hashlib,json,pathlib,zipfile,collections
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=ROOT.parent
def records(source):
    for ln in source.splitlines():
        try:
            header,body=ln.rstrip('|').split('||')
            yield json.loads(header),json.loads(body)
        except (ValueError,TypeError):
            continue
def main():
    with zipfile.ZipFile(ROOT/'checkpoints/00-baseline.epro2') as z:
        name=next(n for n in z.namelist() if n.endswith('.epru'))
        src=z.read(name).decode()
    docs={}; current=None
    for h,b in records(src):
        if h['type']=='DOCHEAD':
            current=b.get('uuid');docs[current]={'header':b,'records':[]}
        if current:docs[current]['records'].append([h,b])
    (ROOT/'snapshots/native-documents.json').write_text(json.dumps(docs,ensure_ascii=False,indent=2))
    pcb=json.loads((ROOT/'snapshots/pcb-before.json').read_text())['result']
    for d in pcb['devices']:
        c=d['component'];fp=c['footprint']['uuid'];doc=docs.get(fp)
        if doc:
            (ROOT/'sources'/('footprint-'+c['designator']+'.json')).write_text(json.dumps(doc,ensure_ascii=False,indent=2))
        if c['designator'] in ['U1','U3','U8','J1','SW1']:
            print(c['designator'],fp,'present',bool(doc))
            if doc:
                for h,b in doc['records']:
                    if h['type'] in ('POLY','LINE','FILL','REGION','POLYLINE','CIRCLE','ARC'):
                        print(h['type'],str(b)[:500])
    manifest=[]
    for path in [ROOT/'checkpoints/00-baseline.epro2',BASE/'20261029-readable-schematic/final-verified.json',BASE/'20261029-pack-v03-printable/layout-v03.json',*sorted((BASE/'20261029-pack-v03-printable/layout').iterdir())]:
        manifest.append({'path':str(path),'size':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    (ROOT/'snapshots/input-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
