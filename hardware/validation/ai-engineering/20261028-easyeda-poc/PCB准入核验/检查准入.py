#!/usr/bin/env python3
"""Read-only, evidence-based gate for this schematic revision. Not a simulator."""
import collections
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
raw_bytes = (ROOT / '嘉立创实时回读.json').read_bytes()
response = json.loads(raw_bytes)
if response.get('type') != 'result':
    raise SystemExit('原理图回读失败，不得形成准入结论')
r = response['result']
if r['doc']['uuid'] != '8c7883d2e7a5118d' or r['doc']['parentProjectUuid'] != 'da0f3deddf6b4ffa81a00b0b085918dd':
    raise SystemExit('工程身份不匹配')
components = list(r['netlist']['components'].values())
refs = [c['props']['Designator'] for c in components]
by_ref = {c['props']['Designator']: c for c in components}
net_members = collections.defaultdict(list)
for c in components:
    for pin, v in c['pinInfoMap'].items():
        if v.get('net'):
            net_members[v['net']].append(f"{c['props']['Designator']}.{pin}")
pin_types = collections.Counter(p.get('pinType', 'MISSING') for d in r['devices'] for p in d['pins'])
no_connect_count = sum(bool(p.get('noConnected')) for d in r['devices'] for p in d['pins'])
counts = collections.Counter()
drc_by_ref = collections.defaultdict(list)
for group in r['drc']:
    counts[group['rule']] += len(group.get('primitives', []))
    for p in group.get('primitives', []):
        drc_by_ref[group['rule'] + '/' + p.get('designator', '无位号')].append(p.get('name'))
source_refs = {p.split('.')[0] for p in net_members.get('USB_VBUS_RAW', [])}
usb_has_any_outgoing_device = bool(source_refs - {'J1'})
j2 = by_ref.get('J2', {}).get('pinInfoMap', {})
battery_signal_pins_connected = all(j2.get(p, {}).get('net') for p in ['1', '2', '3'])
footprints_missing = [c['props']['Designator'] for c in components if not c['props'].get('Footprint')]
excluded = [c['props']['Designator'] for c in components if c['props'].get('Add into BOM') != 'yes' or c['props'].get('Convert to PCB') != 'yes']
pcb_response = json.loads((ROOT / '产品PCB实时回读.json').read_text())
if pcb_response.get('type') != 'result' or pcb_response['result']['doc']['uuid'] != '9ad23b749a0c2b40':
    raise SystemExit('产品 PCB 回读失败')
summary = {
    'verdict': 'NO_GO',
    'scope': '正式 PCB Layout 输入准入；不是实物/法规/可靠性认证',
    'live_read_timestamp_utc': r['timestamp'],
    'source_sha256': hashlib.sha256(raw_bytes).hexdigest(),
    'component_count': len(components),
    'unique_designators': len(refs) == len(set(refs)),
    'footprint_reference_missing': footprints_missing,
    'excluded_from_bom_or_pcb': excluded,
    'pin_type_counts': dict(pin_types),
    'explicit_no_connect_count': no_connect_count,
    'strict_drc_passed': r['passed'],
    'drc_counts': dict(counts),
    'drc_by_reference': dict(drc_by_ref),
    'usb_source_has_outgoing_device': usb_has_any_outgoing_device,
    'battery_connector_signal_pins_all_connected': battery_signal_pins_connected,
    'critical_nets': {k: net_members.get(k, []) for k in ['USB_VBUS_RAW','VBUS_FUSED','VBAT','BAT_NTC','VSYS','3V3','USB_D_PLUS','USB_D_MINUS']},
    'battery_connector_pins': {k: v.get('net') for k,v in j2.items()},
    'product_pcb_component_count': len(pcb_response['result']['componentIds']),
    'unresolved_engineering_requirements': [
        '电源拓扑与最坏负载、输入电压范围、压差及热裕量尚未验收',
        '电池/NTC/充电参数与 LRA 负载规格未冻结',
        '机械按键与恢复下载接口未完成',
        'USB 输入保护/限流及数据线 ESD 未完成',
        '所有器件的符号—焊盘—原厂封装尺寸未逐项验收',
        '板框、接口定位、叠层、天线禁布区与布线约束尚未冻结',
        '原生工程关闭重开、完整导入PCB后的网表一致性尚未验证'
    ]
}
# A failure verdict is mandatory for the observed defects. This checker cannot
# auto-promote a later design: unresolved requirements require evidence review.
summary['observed_hard_failures'] = [name for ok, name in [
    (r['passed'], '原理图严格 DRC 未通过'),
    (usb_has_any_outgoing_device, 'USB 电源源网络没有连接到任何其他器件'),
    (battery_signal_pins_connected, '电池连接器信号针未全部接入'),
] if not ok]
(ROOT/'准入结果.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
normalized = {'type':'result','result':{'components':[{'ref':c['props']['Designator'],'part':c['props'].get('Manufacturer Part'),'pins':{p:{'name':v.get('name'),'net':v.get('net')} for p,v in c['pinInfoMap'].items()}} for c in components],'drc':r['drc'],'passed':r['passed']}}
(ROOT/'实时网表兼容快照.json').write_text(json.dumps(normalized,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:summary[k] for k in ['verdict','component_count','strict_drc_passed','drc_counts','pin_type_counts','observed_hard_failures','product_pcb_component_count']},ensure_ascii=False,indent=2))
