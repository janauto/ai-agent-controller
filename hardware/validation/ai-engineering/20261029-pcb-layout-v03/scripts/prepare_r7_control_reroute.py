"""Offline whole-net rip-up for explicitly selected digital control nets only."""
import json,runpy
from pathlib import Path
P=Path(__file__).resolve().parents[1]
c=runpy.run_path(str(P/'scripts/reserve_r7_control_escapes.py'))
nets={'CHG_INT','AMP_EN','I2S_BCLK','I2S_WS','MCU_EN','USB_VBUS_PRESENT','SPK_DIN','IMU_INT','KEY_LEFT','KEY_RIGHT','KEY_VOICE'}
base=json.loads((P/'snapshots/main-r7-20261101-escapes-base-r6.json').read_text())
base['lines']=[v for v in base['lines']if v['net']not in nets]+[v for v in c['esc_lines']if v['net']in nets]
base['vias']=[v for v in base['vias']if v['net']not in nets]+[v for v in c['esc_vias']if v['net']in nets]
removed=set(base['remove_primitive_ids'])
for h,b in c['ctx']['native_records'](c['ctx']['D']):
 if h['type']in('LINE','VIA')and b.get('netName')in nets:removed.add(h['id'])
# Keep the validated amplifier clock exit; adjacent data fanout stays to its left.
base['lines'] += [dict(net='I2S_BCLK',layer=1,width=.16,a=[9.925,42.75],b=[10.2,42.75]),dict(net='I2S_BCLK',layer=1,width=.16,a=[10.2,42.75],b=[10.2,44])]
base['vias'].append(dict(net='I2S_BCLK',xy=[10.2,44],diameter=.6,drill=.3))
base['remove_primitive_ids']=sorted(removed)
base['rerouted_control_nets']=sorted(nets)
base['scope']='OFFLINE whole control-net reroute; all critical local power/ground copper retained; strict precheck/native DRC required'
(P/'snapshots/main-r7-20261101-control-reroute-base.json').write_text(json.dumps(base,indent=2))
print('Whole control reroute',len(removed),'explicit removals')
