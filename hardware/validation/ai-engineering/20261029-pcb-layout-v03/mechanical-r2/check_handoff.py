from pathlib import Path
import json,sys,itertools,hashlib
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part
P=Path(__file__).resolve().parent;doc=A.openDocument(str(P/'PACK_V03.FCStd'));d=json.loads((P/'layout-v03.json').read_text());m=json.loads((P/'part-metadata.json').read_text());ss={k:doc.getObject(k).Shape for k in m};v=A.Vector
report={'authority':{},'outside_shell':[],'mount_keepout':[],'B_support_keepout':[],'height_violations':[],'key_motion':[],'step':{}}
q=json.loads((P.parent/'snapshots/radius-r2-r4-reopened-readback.json').read_text());authority={c['props']['Designator']:c['props'].get('Manufacturer Part', '')for c in q['result']['netlist']['components'].values()};actual={c['ref']:c['mpn']for c in d['components']};report['authority']={'source_sha256':hashlib.sha256((P.parent/'snapshots/radius-r2-r4-reopened-readback.json').read_bytes()).hexdigest(),'count':len(actual),'refs_match':set(authority)==set(actual),'mpn_mismatch':[{k:[authority[k],actual[k]]}for k in actual if authority.get(k)!=actual[k]]}
outer=Part.read(str(P/'outer-reference.brep'))
for k,s in ss.items():
 if m[k]['group'] in ['electronics','pcb','loads','wires','fasteners','gaskets']:
  vol=s.cut(outer,1e-5).Volume
  if vol>.001:report['outside_shell'].append({'ref':k,'outside_mm3':vol})
for h in d['mounting_holes']:
 keep=Part.makeCylinder(2.5,10,v(*h['center'],-11))
 for c in d['components']:
  if c['board']=='MAIN' and ss[c['ref']].common(keep).Volume>.001:report['mount_keepout'].append({'ref':c['ref'],'mount':h['center']})
for c in d['components']:
 if c['board']!='MAIN':continue
 y=c['center'][1];height=c['body_mm'][2];limit=(1.5 if y<53 else 4.5) if c['side']=='A' else (4 if y<16 else 1.5)
 if height>limit+1e-6:report['height_violations'].append({'ref':c['ref'],'height':height,'limit':limit})
 if c['side']=='B':
  for sy in [17,47,75.0]:
   band=Part.makeBox(24,2.4,10,v(-12,sy-1.2,-17.4))
   if ss[c['ref']].common(band).Volume>.001:report['B_support_keepout'].append({'ref':c['ref'],'support_y':sy})
print('Authority / containment / zones complete',flush=True)
mp=d['microphone_port'];mx,my=mp['center'];mr=mp['diameter']/2
report['microphone_PCB_hole']={'center_mm':mp['center'],'diameter_mm':mp['diameter'],
 'center_void':not ss['MAIN_PCB'].isInside(v(mx,my,-6.8),1e-6,False),
 'inner_radial_void':not ss['MAIN_PCB'].isInside(v(mx+mr-.01,my,-6.8),1e-6,False),
 'outer_radial_solid':ss['MAIN_PCB'].isInside(v(mx+mr+.01,my,-6.8),1e-6,False),
 'scope':'Nominal CAD geometry only; not acoustic or drill tolerance validation'}
assert all(report['microphone_PCB_hole'][k]for k in ['center_void','inner_radial_void','outer_radial_solid'])
for name,sw in [('KEY_LEFT_LINK','SW1'),('KEY_RIGHT_LINK','SW2'),('KEY_V_CAP','SW3'),('KEY_S_CAP','SW4')]:
 for phase in [.25,.5,.75,1]:
  moving=ss[name].copy()
  if name=='KEY_V_CAP':moving.rotate(v(0,70,2.4),v(1,0,0),-1.5*phase)
  elif name=='KEY_S_CAP':moving.translate(v(0,0,-.3*phase))
  else:moving.translate(v(0,-.3*phase,0))
  for k,fixed in ss.items():
   if k==name or m[k]['group'] in ['rf','reference'] or not fixed.BoundBox.intersect(moving.BoundBox):continue
   vol=moving.common(fixed,1e-6).Volume
   if vol>.001:report['key_motion'].append({'moving':name,'phase':phase,'other':k,'volume':vol,'status':'actuator-contact-envelope-not-force-or-travel-validation'if k==sw else'unresolved'})
 print(name,'motion checked',flush=True)
part=Part.read(str(P/'PACK_V03_assembly.step'));expected=sum(s.Volume for k,s in ss.items()if m[k]['group']not in ['rf','reference']);report['step']={'valid':part.isValid(),'solid_count':len(part.Solids),'volume_mm3':part.Volume,'native_sum_volume_mm3':expected,'volume_error_mm3':part.Volume-expected}
(P/'handoff-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
