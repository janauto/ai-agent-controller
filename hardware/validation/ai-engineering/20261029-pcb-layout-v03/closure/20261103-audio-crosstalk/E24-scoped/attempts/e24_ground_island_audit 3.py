import native_route_model as m,json,math
from scoped_connectivity import groups
from shapely.ops import unary_union
out={}
for name in ['E24-MIC-BCLK-geometry','E24-WS-amp-geometry','E24-BCLK-local-geometry']:
 m.load(name,ground_pours=True);gg=groups('GND');o=[]
 for i,grp in enumerate(gg):
  layers={str(l):round(unary_union([g for n,ll,g,id in grp if l in ll]).area,5)for l in [1,2]}
  o.append({'group':i,'nodes':len(grp),'copper_union_area_mm2':layers,'pads':[id for n,ll,g,id in grp if '.'in id and not id.startswith('pour.')],'pours':[id for n,ll,g,id in grp if id.startswith('pour.')]})
 out[name]={'groups':o,'native_drc':m.r.get('drc'),'note':'offline robust_contact graph is diagnostic; native DRC authoritative for connection counts'}
(m.C/'E24-ground-island-audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
for n,v in out.items():print(n,[(g['group'],g['copper_union_area_mm2'],g['pads']if g['group'] else len(g['pads']))for g in v['groups']])
