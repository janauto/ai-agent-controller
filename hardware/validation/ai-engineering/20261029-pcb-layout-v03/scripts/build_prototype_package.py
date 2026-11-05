"""Normalize native assembly exports and package verified CAM without changing copper."""
import csv,hashlib,io,json,shutil,zipfile
from pathlib import Path
from parse_native_excellon import read_drills
P=Path(__file__).resolve().parents[1];F=P/'manufacturing/20261101-main-r7-release';A=F/'assembly'
snapshot=P/'snapshots/main-r7-20261101-usb-guard-final-reopened.json'
d=json.loads(snapshot.read_text())['result'];parts={v['component']['designator']:v['component']for v in d['devices']}
assert len(parts)==65 and not d['drc']
assert json.loads((P/'reports/main-r7-20261101-usb-guard-final-connectivity.json').read_text())['connectivity_release_pass']
assert json.loads((P/'reports/main-r7-20261101-usb-guard-final-copper-audit.json').read_text())['pass']
assert json.loads((P/'reports/main-r7-20261101-release-cam-audit.json').read_text())['pass']
def read_native(name):return list(csv.DictReader((A/name).read_text(encoding='utf-16').splitlines(),delimiter='\t'))
bom=read_native('PACK-V03-R7-BOM.csv');cpl=read_native('PACK-V03-R7-CPL');seen=set()
for row in bom:
    refs=row['Designator'].split(',');assert len(refs)==int(row['Quantity'])
    for ref in refs:
        assert ref not in seen;seen.add(ref);c=parts[ref]
        assert row['Manufacturer Part']==c['manufacturerId'],ref
        assert row['Supplier Part']==c['supplierId'],ref
        assert row['Value']==c['otherProperty'].get('Value',''),ref
purchase={ref for ref,c in parts.items()if c.get('addIntoBom',True)}
assert seen==purchase and set(parts)-purchase=={'J5','J6','J7','J8'}
assert len(cpl)==65 and {r['Designator']for r in cpl}==set(parts)
normalized=[];differences=[]
for row in cpl:
    ref=row['Designator'];c=parts[ref]
    x=float(row['Mid X'].removesuffix('mm'));y=float(row['Mid Y'].removesuffix('mm'))
    assert abs(x-c['x']*.0254)<=.00051 and abs(y-c['y']*.0254)<=.00051,ref
    angle=float(row['Rotation']);assert abs((angle-c['rotation']+180)%360-180)<1e-6,ref
    assert row['Layer']==('T'if c['layer']==1 else'B'),ref
    if ref in purchase:normalized.append({'Designator':ref,'Mid X':x,'Mid Y':y,'Layer':row['Layer'],'Rotation':angle})
    if row['Device']!=c['manufacturerId']:differences.append({'ref':ref,'native_device_library_title':row['Device'],'fitted_mpn':c['manufacturerId']})
def write_csv(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write_csv(A/'BOM-采购清单-UTF8.csv',bom);write_csv(A/'CPL-mm-UTF8.csv',normalized)
# CPL library titles are not purchasing MPNs: keep the raw export as evidence,
# deliver a minimal placement table and authoritative BOM together.
notes={'native_component_objects':65,'purchased_parts':len(purchase),'bom_groups':len(bom),'native_bom_mpn_supplier_value_all_match':True,
       'excluded_from_machine_placement':['J5','J6','J7','J8'],'exclusion_reason':'Native addIntoBom=false; these are exposed wire solder pads, no component to purchase/place.',
       'native_cpl_coordinates_layers_angles_all_match':True,'coordinate_rounding_tolerance_mm':.00051,
       'native_device_titles_differ_from_mpn':differences,
       'scope':'Native files are UTF-16 tab-separated. Normalized files are UTF-8 BOM comma-separated, coordinates mm, original native rotation convention unchanged. Factory must review machine pin-1 orientation. No populated-board test claimed.'}
(P/'reports/main-r7-20261101-assembly-export-audit.json').write_text(json.dumps(notes,ensure_ascii=False,indent=2))
extensions={'.GTL','.GBL','.GTO','.GBO','.GTS','.GBS','.GTP','.GBP','.GKO','.DRL'}
pth=read_drills(F/'cam-gerber/Drill_PTH_Through.DRL')
via=read_drills(F/'cam-gerber/Drill_PTH_Through_Via.DRL')
npth=read_drills(F/'cam-gerber/Drill_NPTH_Through.DRL')
assert len(via)==170 and len(pth)==174 and len(npth)==6
assert all(item in pth for item in via)
assert len([f for f in pth if f['kind']=='slot'])==4
(P/'reports/main-r7-20261101-drill-export-audit.json').write_text(json.dumps({'pass':True,'pth_features':174,'npth_features':6,'round_plated_vias':170,'plated_slots':4,'redundant_file':'Drill_PTH_Through_Via.DRL','redundant_file_is_exact_subset':True,'excluded_from_fabrication_zip_to_avoid_duplicate_drill_instructions':True,'npth':npth},indent=2))
fab=F/'PACK-V03-R7-双层主板-打样Gerber.zip'
with zipfile.ZipFile(fab,'w',zipfile.ZIP_DEFLATED)as z:
    for file in sorted((F/'cam-gerber').iterdir()):
        if file.suffix.upper() in extensions and file.name!='Drill_PTH_Through_Via.DRL':z.write(file,file.name)
    z.write(A/'PACK-V03-R7-NETTEST.356a','PACK-V03-R7-NETTEST.356a')
assert zipfile.ZipFile(fab).testzip()is None
names=zipfile.ZipFile(fab).namelist();assert 'Drill_PTH_Through_Via.DRL'not in names
drill_report=P/'reports/main-r7-20261101-drill-export-audit.json'
drill_data=json.loads(drill_report.read_text());drill_data.update(fabrication_zip=str(fab.relative_to(P)),fabrication_zip_sha256=hashlib.sha256(fab.read_bytes()).hexdigest(),zip_entries=names,zip_crc_pass=True)
drill_report.write_text(json.dumps(drill_data,indent=2))
manifest={str(f.relative_to(F)):hashlib.sha256(f.read_bytes()).hexdigest()for f in sorted(F.rglob('*'))if f.is_file()and f.name not in ['SHA256.json']}
(F/'SHA256.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
print('Native objects',len(parts),'purchased BOM/CPL',len(purchase),'PASS; fabrication ZIP',fab.stat().st_size,'bytes; hash',manifest[fab.name])
