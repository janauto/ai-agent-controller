from pathlib import Path
import json,hashlib
C=Path('/tmp/pack-v03-e20-cache');D=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes')
def read(n):return json.loads((C/(n+'.json')).read_text())['result']
def rec(s):
 m={}
 for l in s.splitlines():
  h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))if b.rstrip('|')else None;m[(h['type'],h.get('id',h['type']))]=b
 return {k:v for k,v in m.items()if v is not None}
a=read('E20C-final-reopened-check');b=read('E20C-clean-main-reopened-final');assert b['drc']==[];assert len(b['components'])==65
for c in a['components']:
 other=next(x for x in b['components']if x['designator']==c['designator']);assert other['primitiveId']==c['primitiveId']
 for k in ['x','y','rotation','layer','manufacturerId','supplierId','uniqueId','addIntoBom']:assert c.get(k)==other.get(k),(c['designator'],k)
 assert c['footprint']['uuid']==other['footprint']['uuid'];assert a['pins'][c['primitiveId']]==b['pins'][c['primitiveId']],c['designator']
s=read('E20C-final-schematic-reopened');t=read('E20C-clean-SCH-reopened-final');assert t['drc']==[] and len(t['netlist']['components'])==73
S=lambda n:{c['props']['Designator']:{'pins':c['pinInfoMap'],'props':{k:c['props'].get(k)for k in ['Manufacturer Part','Supplier Part','Convert to PCB','Add into BOM','Footprint','Unique ID']}}for c in n['netlist']['components'].values()}
u=S(s);v=S(t);remap=read('E20C-reimport-library-remap');oldrows=json.loads((C/'E20-schematic-current-library.json').read_text())['c0f1b40a5d830827'];geomtypes={'PAD','FILL','POLY','ATTR','LINE','ARC','REGION','STRING'};old={(h['type'],h.get('id',h['type'])):b for h,b in oldrows if h['type']in geomtypes};fresh={k:v for k,v in rec(remap['fresh']).items()if k[0]in geomtypes};assert old==fresh
for ref in ['SW3','SW4']:
 assert u[ref]['props']['Footprint']=='c0f1b40a5d830827'and v[ref]['props']['Footprint']=='13ce094341c5e3a5';v[ref]['props']['Footprint']=u[ref]['props']['Footprint']
assert u==v
rules=lambda x:{str(k):v for k,v in rec(x['source']).items()if k[0]in{'RULE','RULE_SELECTOR','RULE_TEMPLATE'}};assert rules(a)==rules(b)
out={'pass':True,'source_project':a['identity']['parentProjectUuid'],'independent_project':b['identity']['parentProjectUuid'],'main_drc':b['drc'],'schematic_drc':t['drc'],'component_count':65,'system_components':73,'physical_pads':sum(len(x)for x in b['pins'].values()),'all_main_component_pose_mpn_supplier_footprint_uuid_equal':True,'all_physical_pad_fields_equal':True,'rules_unchanged':True,'schematic_pin_nets_scope_and_procurement_equal':True,'offboard_catalog_remap':{'refs':['SW3','SW4'],'from':'c0f1b40a5d830827','to':'13ce094341c5e3a5','all_geometry_equal':True},'actual_save_close_reopen_verified':True,'native_instance_provenance':'Original META.source retained; imported instance geometry remains unchanged and embedded. Do not interpret project UUID retention as rewritten global catalog.','document_export_scope_caveat':'getDocumentFile exported one schematic page; imported P1 and P2 separately, native copied P2 after loading its editor, associated main board; full project export required for bundled delivery.'}
for p in[C,D]:(p/'E20C-independent-reimport-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(out)
