"""Read-only candidate diagnosis for the remaining isolated ground pins."""
import sys,json,math
from pathlib import Path
from shapely.geometry import LineString,Point,Polygon
from shapely.ops import unary_union
import shapely,numpy as np
P=Path(__file__).resolve().parents[1]
sys.argv=['diag','--snapshot','/tmp/main-r7-20261101-controls-usb-reopened.json','--seed-plan','snapshots/main-r7-20261101-ground-complete-proposal.json','--nets','GND','--out','/tmp/nothing','--grid','.05','--include-ground-pours']
c={'__name__':'diag','__file__':str(P/'scripts/plan_grid_routes_v3.py')};exec(compile((P/'scripts/plan_grid_routes_v3.py').read_text().split('for net in args.nets:',1)[0],c['__file__'],'exec'),c)
obs=c['obstacles'];rules=c['rules'];regions=c['regions']
allowed={'I2S_BCLK','I2S_WS','MIC_DOUT','SPK_DIN','IMU_INT','KEY_LEFT','KEY_RIGHT','KEY_VOICE','KEY_DRAW','CHG_INT','AMP_EN','MCU_EN','USB_VBUS_PRESENT'}
out={}
for ref in ['SW6.3','J7.2','C21.2','J5.2']:
 o=next(v for v in obs if v[0]==ref);origin=list(o[3].centroid.coords)[0];layer=next(iter(o[2]));results=[]
 hard=[v[3].buffer(.303)for v in obs if v[4]in('pad','th_pad','via')]
 hard += [v[3].buffer(rules.get('via',v[4])+.303)for v in obs if v[1]!='GND' and v[1]not in allowed]
 hard += [v['shape'].buffer(.303)for v in regions if any(k in v['prohibit']for k in('TRACK','VIA'))]
 bad=unary_union(hard);shapely.prepare(bad)
 for dx in np.arange(-2.5,2.501,.1):
  for dy in np.arange(-2.5,2.501,.1):
   b=[round(origin[0]+dx,3),round(origin[1]+dy,3)]
   if not .7<math.dist(origin,b)<2.5 or bad.intersects(Point(*b)):continue
   via=Point(*b).buffer(.3,32)
   if not c['outline'].buffer(-.3).covers(via):continue
   line=LineString([origin,b]).buffer(.125,32)
   if any(layer in r['layers'] and 'TRACK'in r['prohibit']and line.intersects(r['shape'])for r in regions):continue
   hits=set();failed=False
   for oid,net,layers,s,kind in obs:
    if net=='GND':continue
    if (layer in layers and line.distance(s)<rules.get('line',kind)+.003)or via.distance(s)<rules.get('via',kind)+.003:
     if net not in allowed or kind not in('line','via'):failed=True;break
     hits.add((oid,net))
   if not failed:results.append((len(hits),math.dist(origin,b),b,sorted(hits)))
 out[ref]=sorted(results)[:8]
 print(ref,out[ref],flush=True)
(P/'reports/main-r7-20261101-ground-escape-candidates.json').write_text(json.dumps(out,indent=2))
