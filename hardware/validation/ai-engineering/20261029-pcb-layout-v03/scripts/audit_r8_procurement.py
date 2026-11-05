"""Check final SCH, native PCB, embedded devices and actual purchasing identifiers."""
import json,zipfile,hashlib,csv
from pathlib import Path
P=Path(__file__).resolve().parents[1]
def read(n):return json.loads((P/n).read_text())
sch=read('snapshots/r5-r8-final-reopened.json')['result'];pcb=read('snapshots/main-r7-r8b-final-reopened.json')['result'];S={x['component']['designator']:x['component'] for pg in sch['pages'] for x in pg['parts']}
z=zipfile.ZipFile(P/'checkpoints/57-main-r7-procurement-r8-20261101.epro2');native=z.read(next(n for n in z.namelist() if n.endswith('.epru'))).decode();models={};geometry={};cur=None
for line in native.splitlines():
 try:h,b=line.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))
 except (ValueError,json.JSONDecodeError):continue
 if h.get('type')=='DOCHEAD':cur=b.get('uuid')
 if h.get('type')=='META':models[cur]=b
 if h.get('type') in ['PAD','POLY','FILL','LINE','ARC','REGION']:geometry.setdefault(cur,[]).append([h['type'],b])
rows=[];errors=[];aliases=[];unit_aliases=[]
for d in pcb['devices']:
 c=d['component'];r=c['designator']
 if not c.get('addIntoBom',True):continue
 s=S[r];u=c['component']['uuid']['uuid'];m=models[u];a=m['attributes']
 for field in ['manufacturerId','supplierId']:
  if s[field]!=c[field]:errors.append([r,'SCH-PCB',field,s[field],c[field]])
 for field in ['Value','Tolerance','Voltage Rating','Voltage-Supply(Max)','Operating Temperature','Reset Timeout']:
  if s['otherProperty'].get(field)!=c['otherProperty'].get(field):errors.append([r,'SCH-PCB property',field,s['otherProperty'].get(field),c['otherProperty'].get(field)])
 for k,v in [('Manufacturer Part',c['manufacturerId']),('Supplier Part',c['supplierId'])]:
  if a.get(k)!=v:errors.append([r,'embedded device',k,a.get(k),v])
 if c['otherProperty'].get('Value') is not None and a.get('Value')!=c['otherProperty']['Value']:
  old,new=a.get('Value'),c['otherProperty']['Value']
  if r.startswith('R') and isinstance(old,str) and old+'Ω'==new:unit_aliases.append({'ref':r,'embedded':old,'instance':new,'electrically_identical':True})
  else:errors.append([r,'embedded value',old,new])
 if s['footprint']['uuid']!=c['footprint']['uuid']:
  x,y=s['footprint']['uuid'],c['footprint']['uuid'];gx=sorted(json.dumps(v,sort_keys=True) for v in geometry[x]);gy=sorted(json.dumps(v,sort_keys=True) for v in geometry[y])
  if gx!=gy:errors.append([r,'SCH-PCB footprint geometry',x,y])
  else:aliases.append({'ref':r,'schematic_uuid':x,'pcb_uuid':y,'all_physical_records_exactly_identical':True,'records':len(gx)})
 rows.append({'Designator':r,'ManufacturerPart':c['manufacturerId'],'SupplierPart':c['supplierId'],'Value':c['otherProperty'].get('Value',''),'ActualFootprint':c['footprint']['name'],'FootprintUUID':c['footprint']['uuid'],'EmbeddedDeviceTitle':m['title'],'EmbeddedMPN':a.get('Manufacturer Part'),'EmbeddedSupplierPart':a.get('Supplier Part'),'SupplierPackage':c['otherProperty'].get('Supplier Footprint',''),'TypedSymbolUUID':s['symbol']['uuid']})
assert len(rows)==61
warning=sch['pages'][0]['drc'];assert all(pg['drc']==warning for pg in sch['pages'])
refs=[x['name'].split('(')[0] for w in warning for x in w.get('primitives',[])];assert set(refs)==set(['U4','U5','U6','D1','U8','U10']+['SW'+str(i) for i in range(1,8)])
assert all(w['type']=='warn' and w['rule']=='ATTRMATCHCODE' for w in warning)
u10=next(c for c in pcb['devices'] if c['component']['designator']=='U10')['component'];entity=models[u10['component']['uuid']['uuid']]['attributes'];assert '20ms' in entity['Reset Timeout'] and '20ms' in u10['otherProperty']['Reset Timeout']
d1=next(x for x in pcb['devices'] if x['component']['designator']=='D1');cp=d1['component'];dims=[]
for pad in d1['pads']:
 assert pad['hole'] is None and pad['layer']==2;assert abs(pad['pad'][1]*.0254-1.3)<.002 and abs(pad['pad'][2]*.0254-1.4)<.002
 dims.append({'pin':pad['padNumber'],'net':pad['net'],'center_mm':[pad['x']*.0254,pad['y']*.0254],'size_mm':[pad['pad'][1]*.0254,pad['pad'][2]*.0254]})
assert {p['padNumber']:p['net'] for p in d1['pads']}=={'1':'VBUS_FUSED','2':'GND'}
report={'pass':not errors,'purchased_components':len(rows),'bom_groups':read('reports/main-r7-r8-assembly-export-audit.json')['bom_groups'],'errors':errors,'rows':rows,'electrically_equivalent_unit_strings':unit_aliases,'identical_geometry_uuid_aliases':aliases,'d1_recommended_land_check':{'pass':True,'nominal_pad_mm':[1.3,1.4],'inner_gap_mm':1.6,'native_rounding_tolerance_mm':.002,'pads':dims,'source':'sources/Littelfuse-SMF-R8-package-5.png'},'u10_embedded_reset_timeout_corrected':True,'remaining_native_warning_instances':len(refs),'remaining_warning_refs':refs,'mainboard_warning_refs':[r for r in refs if r not in ['SW1','SW2','SW3','SW4']],'fatal_or_electrical_errors':0,'native_pcb_drc_count':len(pcb['drc']),'supplier_stock_verified':False,'physical_validation_performed':False,'release_status':'CANDIDATE: 13 native library-matching warnings remain; no waivers or rules disabled','snapshots':{n:hashlib.sha256((P/n).read_bytes()).hexdigest() for n in ['snapshots/r5-r8-final-reopened.json','snapshots/main-r7-r8b-final-reopened.json']}}
(P/'reports/r8-procurement-consistency.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
with (P/'manufacturing/20261101-main-r7-r8-candidate/assembly/BOM-footprint-MPN-crosscheck.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('61-part procurement crosscheck',not errors,'errors',errors,'native warnings',len(refs));assert not errors
