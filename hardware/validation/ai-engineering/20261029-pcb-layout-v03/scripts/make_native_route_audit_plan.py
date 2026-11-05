"""Extract every saved line/via for a whole-route clearance audit; never execute."""
import argparse,json,pathlib
from audit_copper_connectivity import native_records
from pcb_validation_rules import fresh_skqg_keepouts
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--snapshot',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
d=json.loads((P/a.snapshot).read_text())['result'];r={'audit_only':True,'units':'mm','source_snapshot':a.snapshot,'lines':[],'vias':[],'remove_primitive_ids':[],'keepouts':fresh_skqg_keepouts(d),'removal_field_semantics':'EXCLUDE these existing routes from duplicate comparisons only. This audit-only plan must never be executed.'}
for h,b in native_records(d):
    if h['type']=='LINE':r['lines'].append({'net':b['netName'],'layer':b['layerId'],'a':[b['startX']*.0254,b['startY']*.0254],'b':[b['endX']*.0254,b['endY']*.0254],'width':b['width']*.0254});r['remove_primitive_ids'].append(h['id'])
    elif h['type']=='VIA':r['vias'].append({'net':b['netName'],'xy':[b['centerX']*.0254,b['centerY']*.0254],'drill':b['holeDiameter']*.0254,'diameter':b['viaDiameter']*.0254});r['remove_primitive_ids'].append(h['id'])
(P/a.output).write_text(json.dumps(r,indent=2));print(json.dumps({'lines':len(r['lines']),'vias':len(r['vias']),'native_drc':{x['name']:x['count']for x in d['drc']},'audit_only':True}))
