#!/usr/bin/env python3
"""Create a derivative MCAD revision from approved PACK V0.3 and actual PCB poses."""
import hashlib,json,math,pathlib,shutil,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=ROOT.parent/'20261029-pack-v03-printable'
OUT=ROOT/'mechanical-r1';OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/'scripts'))
from prepare_placement import footprint_bbox
d=json.loads((BASE/'layout-v03.json').read_text())
pcb=json.loads((ROOT/'snapshots/fit-r2-readback.json').read_text())['result']
schematic=json.loads((ROOT/'snapshots/r4-erc-reopened-readback.json').read_text())['result']
pcbs={x['component']['designator']:x['component'] for x in pcb['devices']}
bom={c['props']['Designator']:c['props'] for c in schematic['netlist']['components'].values()}
for p in d['components']:
    p['mpn']=bom[p['ref']].get('Manufacturer Part',p['mpn']);p['value']=bom[p['ref']].get('Value',p['value'])
    if p['board']!='MAIN':continue
    c=pcbs[p['ref']];a,b,e,f=footprint_bbox(p['ref']);ox=(a+e)/2*.0254;oy=(b+f)/2*.0254
    bottom=c['layer']==2
    if bottom:oy=-oy
    th=math.radians(c['rotation']);co,si=math.cos(th),math.sin(th)
    x=c['x']*.0254+ox*co-oy*si-12;y=c['y']*.0254+ox*si+oy*co+2.5
    p['body_mm'][:2]=[max(p['body_mm'][0],(e-a)*.0254),max(p['body_mm'][1],(f-b)*.0254)]
    p['center']=[x,y,-6.8+(-1 if bottom else 1)*(.6+p['body_mm'][2]/2)]
    p['local_xy']=[x,y-49.75];p['side']='B' if bottom else 'A'
    p['matrix']=[[co,si if bottom else -si,0],[si,-co if bottom else co,0],[0,0,-1 if bottom else 1]]
for name in ['KEY_L','KEY_R','KEY_V']:d['boards'][name]['size'][0]=9
d['antenna']['center'][1]+=.4
d['revision']='PACK-V0.3-PCB-R1'
d['revision_note']='User approved U1 upshift and KEY_L/R/V widths 9 mm. +0.5 mm was refined to +0.4 mm to satisfy both mounting keepout and existing 0.3mm copper-to-edge clearance. Main poses synchronized from actual PCB; nominal envelopes and load placeholders remain unvalidated.'
d['sources']={'baseline':str(BASE),'pcb_snapshot':'../snapshots/fit-r2-readback.json'}
d['fit_iteration']=2
(OUT/'layout-v03.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
for name in ['outer-reference.brep','inner-cavity.brep','shell-blank.brep','key-contours.json']:
    shutil.copy2(BASE/name,OUT/name)
src=(BASE/'build_assembly.py').read_text()
old="shape=union([box(18,25.5,.8,-9,77.8,-6.2),box(18,19.5,2.3,-9,77.8,-5.4)])"
new="shape=union([box(18,25.5,.8,p['center'][0]-9,p['center'][1]-12.75,-6.2),box(18,19.5,2.3,p['center'][0]-9,p['center'][1]-12.75,-5.4)])"
assert src.count(old)==1
src=src.replace(old,new).replace("A.newDocument('PACK_V03')","A.newDocument('PACK_V03_PCB_R1')")
for old,new in [("'WIRE_L':[[-2.0,102,14]","'WIRE_L':[[-1.2,102,14]"),("'WIRE_R':[[2.0,102,14]","'WIRE_R':[[1.2,102,14]"),("'WIRE_V':[[-4.6,77.8,3.4],[-4.6,73,2]","'WIRE_V':[[-5.3,77.8,3.4],[-5.3,73,2]")]:
    assert src.count(old)==1;src=src.replace(old,new)
# The enlarged voice-board cup leaves a detached, non-functional Boolean chip.
# Remove only this measured fragment; any other disconnected solid is an error.
anchor="add('FRONT_SHELL',front,"
fix="""removed_fragments=[]
if len(front.Solids)>1:
 remaining=[]
 for s in front.Solids:
  bb=s.BoundBox
  if s.Volume<.06 and bb.XMin>5.9 and bb.XMax<6.31 and bb.YMin>76 and bb.YMax<80 and bb.ZMin>1.5 and bb.ZMax<1.8:
   removed_fragments.append({'volume_mm3':s.Volume,'bbox':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]})
  else:remaining.append(s)
 if len(remaining)!=1:raise RuntimeError('Unexpected disconnected front-shell solid')
 front=remaining[0]
D['mechanical']['removed_isolated_boolean_fragments']=removed_fragments
"""
assert src.count(anchor)==1;src=src.replace(anchor,fix+anchor)
(OUT/'build_assembly.py').write_text(src)
for name in ['check_assembly.py','check_handoff.py']:
    src=(BASE/name).read_text()
    if name=='check_handoff.py':
        src=src.replace("P.parent/'20261029-readable-schematic/final-verified.json'","P.parent/'snapshots/r4-erc-reopened-readback.json'")
    (OUT/name).write_text(src)
manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in OUT.iterdir() if p.is_file()}
(OUT/'input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Prepared derivative MCAD revision with',len(d['components']),'component envelopes')
