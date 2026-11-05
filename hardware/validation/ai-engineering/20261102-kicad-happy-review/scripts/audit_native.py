"""Read-only EasyEDA native/netlist checks; not a KiCad format converter."""
import collections
import csv
import hashlib
import json
import math
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT.parent / '20261029-pcb-layout-v03'

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def documents(path):
    docs = collections.defaultdict(list)
    with zipfile.ZipFile(path) as z:
        data = z.read(next(n for n in z.namelist() if n.endswith('.epru'))).decode()
    current = None
    for line in data.splitlines():
        if not line.strip():
            continue
        h, b = line.split('||', 1)
        h = json.loads(h)
        b = json.loads(b.rstrip('|')) if b.rstrip('|') else {}
        if h['type'] == 'DOCHEAD':
            current = (b['docType'], b['uuid'])
        if current:
            docs[current].append((h, b))
    return docs

def canonical(rows):
    # Ignore UI preferences and package headers only; keep electrical rules,
    # copper, fills, all component attributes and geometry exactly.
    skip = {'DOCHEAD', 'CANVAS', 'META', 'ELE_PLACEHOLDER', 'LAYER',
            'ACTIVE_LAYER', 'PREFERENCE'}
    return {(h['type'], str(h.get('id'))): b for h, b in rows if h['type'] not in skip}

def main():
    native = ROOT/'evidence/current-main.epro2'
    docs = documents(native)
    pcb = docs[('PCB', 'fee77b071a08564b')]
    net = json.loads((ROOT/'evidence/current-schematic.enet').read_text())
    assert net['projectId'] == 'fcdb968b44ed42aea16e526ed94a0932'
    cs = {c['props']['Designator']: c for c in net['components'].values()}
    assert len(cs) == len(net['components'])
    attrs = collections.defaultdict(dict)
    comps = {h['id']: b for h,b in pcb if h['type']=='COMPONENT'}
    pads = collections.defaultdict(list)
    overrides = {}
    for h,b in pcb:
        if h['type']=='ATTR':
            attrs[b['parentId']][b['key']] = b.get('value')
        if h['type']=='PAD_NET':
            _, parent, num, primitive = json.loads(h['id'])
            overrides[(parent, num, primitive)] = b
    for i in comps:
        fp = attrs[i]['Footprint']
        for h,b in docs[('FOOTPRINT',fp)]:
            if h['type']=='PAD':
                num=str(b['num']); primitive=h['id']
                override=overrides.get((i,num,primitive),{})
                actual=override.get('padNet',b.get('netName','')) or ''
                pads[i].append((num,actual,primitive))
    refs = {i:attrs[i]['Designator'] for i in comps}
    diffs=[]; checked=0
    for i,c in comps.items():
        ref=refs[i]
        if ref not in cs:
            diffs.append({'ref':ref,'issue':'not in schematic'}); continue
        sc=cs[ref]; pinmap=sc['pinInfoMap']
        for num,actual,primitive in pads[i]:
            expected=pinmap.get(num,{}).get('net','')
            checked+=1
            if num not in pinmap or actual!=expected:
                diffs.append({'ref':ref,'pin':num,'physical_pad':primitive,
                              'expected':expected,'actual':actual})
        missing=set(pinmap)-{n for n,_,_ in pads[i]}
        if missing: diffs.append({'ref':ref,'missing_pads':sorted(missing)})
        if attrs[i].get('Footprint') != sc['props'].get('Footprint'):
            pf=attrs[i]['Footprint']; sf=sc['props']['Footprint']
            page='current-P2.epro2' if ref in ['R17','R18'] else 'current-P1.epro2'
            schdocs=documents(ROOT/'evidence'/page)
            # PRIMITIVE is viewer color/visibility data; the empty NET record
            # declares an unused default net. PAD.netName remains compared.
            def fpgeometry(rows):
                return {k:v for k,v in canonical(rows).items() if k[0] not in ['PRIMITIVE','NET']}
            equivalent=fpgeometry(docs[('FOOTPRINT',pf)])==fpgeometry(schdocs[('FOOTPRINT',sf)])
            diffs.append({'ref':ref,'issue':'footprint uuid mismatch',
                          'pcb':pf,'schematic':sf,'geometry_and_pad_properties_equal':equivalent,
                          'disposition':'namespace alias only' if equivalent else 'review required'})
    previous=documents(PREVIOUS/'checkpoints/57-main-r7-procurement-r8-20261101.epro2')
    old=canonical(previous[('PCB','fee77b071a08564b')]);new=canonical(pcb)
    delta=[{'type':k[0],'id':k[1],'old':old.get(k),'current':new.get(k)}
           for k in old.keys()|new.keys() if old.get(k)!=new.get(k)]
    sch_delta=[]
    for page in ['current-P1.epro2','current-P2.epro2']:
        for key,rs in documents(ROOT/'evidence'/page).items():
            if key[0]!='SCH_PAGE':continue
            x=canonical(rs); y=canonical(previous[key])
            changes=[{'type':k[0],'id':k[1]}for k in x.keys()|y.keys()if x.get(k)!=y.get(k)]
            sch_delta.append({'page':key[1],'effective_changes':changes})
    tracks=collections.defaultdict(lambda:{'segments':0,'length_mm':0,'widths_mm':set()})
    for h,b in pcb:
        if h['type']=='LINE' and b['layerId'] in [1,2]:
            t=tracks[b.get('netName','')];t['segments']+=1
            t['length_mm']+=math.hypot(b['endX']-b['startX'],b['endY']-b['startY'])*.0254
            t['widths_mm'].add(round(b['width']*.0254,6))
    for t in tracks.values(): t['widths_mm']=sorted(t['widths_mm'])
    rules=[{'id':h['id'],'body':b}for h,b in pcb if h['type']in ['RULE','RULE_SELECTOR']]
    regions=[{'id':h['id'],'body':b}for h,b in pcb if h['type']=='REGION']
    footprint_pads={}
    for i,c in comps.items():
        ref=refs[i];fp=attrs[i]['Footprint'];p=[b for h,b in docs[('FOOTPRINT',fp)] if h['type']=='PAD']
        footprint_pads[ref]={'footprint':fp,'pads':p,'position':c}
    report={'scope':'Native pin/net/footprint identity and frozen-checkpoint delta only; not physical continuity or full electrical acceptance',
            'inputs':{str(p.relative_to(ROOT)):digest(p) for p in (ROOT/'evidence').iterdir()if p.suffix in ['.epro2','.enet']},
            'schematic_component_count':len(cs),'main_component_count':len(comps),
            'excluded_schematic_refs':sorted(set(cs)-set(refs.values())),
            'physical_pad_nets_checked':checked,'logical_pin_groups':len({(refs[i],n)for i,v in pads.items()for n,_,_ in v}),
            'parity_differences':diffs,'checkpoint_delta':delta,
            'schematic_checkpoint_delta':sch_delta,
            'network_parity_pass':not any(x.get('issue')!='footprint uuid mismatch' for x in diffs),
            'footprint_identity_pass':not diffs,
            'footprint_geometry_parity_pass':all(x.get('geometry_and_pad_properties_equal',False)for x in diffs),
            'record_counts':dict(collections.Counter(h['type']for h,b in pcb)),
            'tracks':dict(tracks),'regions':regions,'rules':rules}
    (ROOT/'analysis/native-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    (ROOT/'analysis/footprint-pads.json').write_text(json.dumps(footprint_pads,ensure_ascii=False,indent=2))
    with (ROOT/'analysis/components.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['ref','mpn','value','main_pcb','footprint','nets'])
        for ref,c in cs.items():
            p=c['props'];w.writerow([ref,p.get('Manufacturer Part'),p.get('Value'),ref in refs.values(),p.get('Footprint'),json.dumps({k:v.get('net')for k,v in c['pinInfoMap'].items()},ensure_ascii=False)])
    print(json.dumps({k:report[k]for k in ['schematic_component_count','main_component_count','physical_pad_nets_checked','logical_pin_groups','parity_differences','excluded_schematic_refs']}))
    print('checkpoint delta:',len(delta))
    assert not any(x.get('issue')!='footprint uuid mismatch' for x in diffs)
    assert not delta

if __name__=='__main__': main()
