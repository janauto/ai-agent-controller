from pathlib import Path
import csv,json,io,hashlib
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');D=P/'closure/20261102-independent-fixes';F=P/'manufacturing/20261102-main-r9-e20-candidate'
b=json.loads((C/'E20C-final-reopened-check.json').read_text())['result'];cs={x['designator']:x for x in b['components']};bf=F/'PACK-V03-R9E20-CANDIDATE-BOM.csv';cf=F/'PACK-V03-R9E20-CANDIDATE-CPL';bom=list(csv.DictReader(io.StringIO(bf.read_text('utf-16')),delimiter='\t'));cpl=list(csv.DictReader(io.StringIO(cf.read_text('utf-16')),delimiter='\t'));seen=[];checks=[]
for r in bom:
 refs=r['Designator'].split(',');assert int(r['Quantity'])==len(refs)
 for ref in refs:
  c=cs[ref];ok=r['Manufacturer Part']==c['manufacturerId'] and r['Supplier Part']==c['supplierId'] and r['Footprint']==c['footprint']['name'];assert ok,(ref,r,c);seen.append(ref);checks.append({'ref':ref,'mpn':r['Manufacturer Part'],'lcsc':r['Supplier Part'],'footprint':r['Footprint'],'pass':ok})
expected_bom={r for r,c in cs.items()if c['addIntoBom']};assert set(cs)-expected_bom=={'J5','J6','J7','J8'};assert sorted(seen)==sorted(expected_bom)and len(set(seen))==61
poses=[]
for r in cpl:
 c=cs[r['Designator']];x=float(r['Mid X'].removesuffix('mm'));y=float(r['Mid Y'].removesuffix('mm'));ok=abs(x-c['x']*.0254)<=.000501 and abs(y-c['y']*.0254)<=.000501 and abs((float(r['Rotation'])-c['rotation'])%360)<1e-6 and r['Layer']=={1:'T',2:'B'}[c['layer']] and r['Footprint']==c['footprint']['name'];assert ok,r
 poses.append({'ref':r['Designator'],'x_mm':x,'y_mm':y,'rotation':float(r['Rotation']),'side':r['Layer'],'pass':ok})
assert sorted(x['ref']for x in poses)==sorted(cs)
for name,rows in [('BOM-UTF8.csv',bom),('CPL-ALL-NATIVE-UTF8.csv',cpl),('CPL-PURCHASED-PARTS-UTF8.csv',[r for r in cpl if r['Designator'] in expected_bom])]:
 with(F/name).open('w',encoding='utf-8-sig',newline='')as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
out={'pass':True,'cpl_coordinate_rounding_tolerance_mm':0.000501,'bom_groups':len(bom),'main_quantity':len(seen),'cpl_quantity':len(cpl),'nonpurchased_wire_lands':['J5','J6','J7','J8'],'system_offboard_parts_excluded_from_main_bom':['SW1','SW2','SW3','SW4','J9','J10','J11','J12'],'checks':checks,'placements':poses,'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in[bf,cf]}}
for p in[C,D]:(p/'E20C-final-BOM-CPL-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print({'pass':True,'cpl_coordinate_rounding_tolerance_mm':0.000501,'bom_groups':len(bom),'main_quantity':len(seen),'cpl_quantity':len(cpl)})
