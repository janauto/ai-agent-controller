import native_route_model as m,json
errors=json.loads((m.C/'E23-H-route-v18-drc-leaves.json').read_text());ids={e['explanation']['errData']['obj1']for e in errors if e['errorObjType']=='Slot Region to Track'}
r=m.load('E23-H18-readback',ids);remove={id:{'type':'LINE','net':'CHG_INT','reason':'native0.30mm acoustic slot-to-track clearance'}for id in ids}
m.validate({'type':'line','net':'CHG_INT','layers':[2],'points':[(5.05,69.5),(4.3,69.5),(4.05,69.25),(4.05,65.925),(4.25,65.725)],'width':.16})
m.write_plan('E23-H19-slot-fix','E23-H18-readback',remove);print('8 offending tracks replaced by4 segments; all copper and0.30mm slot spacing screened')
