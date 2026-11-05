"""Offline-only fanout reservation; log and remove explicitly permitted conflicts.

Every output still requires the separate complete geometry checker and native DRC.
"""
import json, sys
from pathlib import Path
from shapely.geometry import LineString, Point

P=Path(__file__).resolve().parents[1]
base=P/'snapshots/main-r7-20261101-usb-endpoints-r2.json'
plan=json.loads(base.read_text())
sys.argv=['model','--snapshot','/tmp/main-r7-20261101-routed-reopened.json','--plan',str(base)]
ctx={'__name__':'escape_model','__file__':str(P/'scripts/audit_u8_power_plan.py')}
exec(compile((P/'scripts/audit_u8_power_plan.py').read_text().split('proposed=[',1)[0],ctx['__file__'],'exec'),ctx)
esc_lines=[];esc_vias=[]
def escape(net,a,b,layer):
 esc_lines.append(dict(net=net,a=a,b=b,layer=layer,width=.16))
 esc_vias.append(dict(net=net,xy=b,diameter=.6,drill=.3))
for net,x in [('IMU_INT',8.825),('CHG_INT',10.095),('KEY_LEFT',11.365),('KEY_RIGHT',12.635),('KEY_VOICE',13.905)]:
 escape(net,[x,75.91],[x,77.0],1)
escape('SPK_DIN',[3.25,86.08],[4.95,86.08],1)
escape('SPK_DIN',[9.25,43.425],[9.35,44.15],1)
escape('IMU_INT',[20.17,40.75],[20.9,40.75],2)
escape('KEY_RIGHT',[21.1,66.6],[21.1,68.1],2)
escape('USB_CC1',[13.25,7.478],[13.25,6.5],2)
def shape(v,kind):
 return LineString([v['a'],v['b']]).buffer(v['width']/2,32) if kind=='line' else Point(*v['xy']).buffer(v['diameter']/2,32)
obs=list(ctx['obstacles'])
for kind,key in [('line','lines'),('via','vias')]:
 for i,v in enumerate(plan[key]):obs.append((f'seed.{kind}.{i}',v['net'],{v['layer']} if kind=='line' else {1,2},shape(v,kind),kind))
allowed={'I2S_BCLK','CHG_INT','KEY_RIGHT','USB_VBUS_PRESENT','AMP_EN','MIC_DOUT','USB_VBUS_RAW','I2S_WS','MCU_EN','SPK_OUT_N'}
removed=set(plan.get('remove_primitive_ids',[]));seed_removed=set();conflicts=[];blocked=[]
for kind,vs in [('line',esc_lines),('via',esc_vias)]:
 for v in vs:
  geom=shape(v,kind);layers={v['layer']} if kind=='line' else {1,2}
  for oid,net,ls,s,k in obs:
   if (net!=v['net'] and layers&ls and geom.distance(s)<ctx['rules'].get(kind,k)-1e-5) or (kind=='via' and k in ('pad','th_pad') and geom.intersects(s)):
    row=dict(escape=v,kind=kind,other=oid,other_net=net,other_kind=k,gap=geom.distance(s))
    conflicts.append(row)
    if k not in ('line','via') or net not in allowed:blocked.append(row);continue
    if oid.startswith('seed.'):seed_removed.add(oid)
    else:removed.add(oid)
for kind,key in [('line','lines'),('via','vias')]:
 plan[key]=[v for i,v in enumerate(plan[key]) if f'seed.{kind}.{i}' not in seed_removed]
plan['lines']+=esc_lines;plan['vias']+=esc_vias
plan['remove_primitive_ids']=sorted(removed)
plan['escape_reservation']=dict(conflicts=conflicts,blocked=blocked,seed_removed=sorted(seed_removed))
(P/'snapshots/main-r7-20261101-reserved-escapes.json').write_text(json.dumps(plan,indent=2))
print(json.dumps(dict(conflicts=conflicts,blocked=blocked,removed=sorted(removed),seed_removed=sorted(seed_removed)),indent=2))
