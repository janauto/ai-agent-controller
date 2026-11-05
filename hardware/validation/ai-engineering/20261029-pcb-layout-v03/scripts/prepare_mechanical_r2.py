"""Preserve MCAD R1 and derive R2 from the actual reopened electrical layout."""
import hashlib
import json
import math
import pathlib
import re
import zipfile

P = pathlib.Path(__file__).resolve().parents[1]
old, new = P/'mechanical-r1', P/'mechanical-r2'
new.mkdir(exist_ok=False)
d = json.loads((old/'layout-v03.json').read_text())
pcb_path = P/'snapshots/radius-r2-pcb-reopened-readback.json'
pcb = json.loads(pcb_path.read_text())['result']
parts = {v['component']['designator']:v['component'] for v in pcb['devices']}
for item in d['components']:
    ref = item['ref']
    if ref not in ('C11', 'U5'): continue
    c = parts[ref]
    assert c['layer'] == 1
    if ref == 'U5':
        item['body_mm'] = [1.61, 1.06, .5]
        item['note'] = 'TI BQ25180YBGR Rev C，YBG0008-C01 最大封装外形；非实物测量'
    x, y = c['x']*.0254-12, c['y']*.0254+2.5
    item['center'] = [x, y, -6.2+item['body_mm'][2]/2]
    item['local_xy'] = [x, y-49.75]
    a = math.radians(c['rotation']);co,si = math.cos(a),math.sin(a)
    item['matrix'] = [[co,-si,0],[si,co,0],[0,0,1]]

# Read the real NPTH diameter and centre from the latest diagnostic export.
archive = P/'reports/power-footprints-radius-r2-fabrication-probe/WIP-NOT-FOR-FAB.zip'
text = zipfile.ZipFile(archive).read('Drill_NPTH_Through.DRL').decode()
sizes = {k:float(v) for k,v in re.findall(r'^T(\d+)C([\d.]+)$', text, re.M)}
holes=[];tool=None
for line in text.splitlines():
    match=re.fullmatch(r'T(\d+)',line)
    if match:tool=match[1]
    match=re.fullmatch(r'X([\d.]+)Y([\d.]+)',line)
    if match and abs(sizes[tool]-.4)<1e-6:holes.append([float(match[1]),float(match[2])])
assert len(holes)==1 and math.dist(holes[0],[4.71032,68.50001])<.00001
d['microphone_port'] = {'center':[holes[0][0]-12,holes[0][1]+2.5], 'diameter':.4,
                        'note':'同步当前实际 NPTH；仅几何一致性，孔径的声学性能及钻孔公差仍需验证'}
d['revision']='PACK-V0.3-PCB-R2'
d['revision_note']='C11 follows the saved PCB position; U5 uses manufacturer maximum body dimensions; microphone CAD/DXF hole matches the actual 0.4 mm NPTH. Approved external interfaces retained; no physical validation claimed.'
d['sources'].update(pcb_snapshot='../snapshots/radius-r2-pcb-reopened-readback.json',
                    schematic_snapshot='../snapshots/radius-r2-r4-reopened-readback.json',
                    predecessor='../mechanical-r1/layout-v03.json')
(new/'layout-v03.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
for name in ('outer-reference.brep','inner-cavity.brep','shell-blank.brep','key-contours.json','source-rings.json'):
    (new/name).symlink_to(pathlib.Path('../mechanical-r1')/name)
for name in ('build_assembly.py','check_assembly.py','check_handoff.py','export_layout.py','draw_layout.py'):
    s=(old/name).read_text()
    s=s.replace("A.newDocument('PACK_V03_PCB_R1')","A.newDocument('PACK_V03_PCB_R2')")
    s=s.replace("mic_port=[-7.29,71];pcb=pcb.cut(Part.makeCylinder(.4,3,V(*mic_port,-8)))",
                "mic_port=D['microphone_port']['center'];pcb=pcb.cut(Part.makeCylinder(D['microphone_port']['diameter']/2,3,V(*mic_port,-8)))")
    s=s.replace("D['microphone_port']={'center':mic_port,'diameter':.8,'note':'封装长轴+0.71mm的候选声孔；需与EDA焊盘中心复核'};",'')
    s=s.replace('snapshots/r4-erc-reopened-readback.json','snapshots/radius-r2-r4-reopened-readback.json')
    s=s.replace('PACK V0.3 / PCB-R1','PACK V0.3 / PCB-R2')
    s=s.replace('U1 上移 0.4mm；L/R/V 键板宽 9mm。图示仍为名义包络，局部布线未代表投板或实板验收。',
                'PCB-R2：C11、U5及 Ø0.4 声孔同步；图示为名义包络，尚未完成发板及实板验收。')
    if name=='check_handoff.py':
        anchor="print('Authority / containment / zones complete',flush=True)"
        extra="""
mp=d['microphone_port'];mx,my=mp['center'];mr=mp['diameter']/2
report['microphone_PCB_hole']={'center_mm':mp['center'],'diameter_mm':mp['diameter'],
 'center_void':not ss['MAIN_PCB'].isInside(v(mx,my,-6.8),1e-6,False),
 'inner_radial_void':not ss['MAIN_PCB'].isInside(v(mx+mr-.01,my,-6.8),1e-6,False),
 'outer_radial_solid':ss['MAIN_PCB'].isInside(v(mx+mr+.01,my,-6.8),1e-6,False),
 'scope':'Nominal CAD geometry only; not acoustic or drill tolerance validation'}
assert all(report['microphone_PCB_hole'][k]for k in ['center_void','inner_radial_void','outer_radial_solid'])
"""
        assert s.count(anchor)==1
        s=s.replace(anchor,anchor+extra.rstrip())
    s=s.replace("'MIC_NPTH_D0P8_VERIFY_FOOTPRINT'","'MIC_NPTH_D0P4_ACTUAL_PCB'")
    if name=='export_layout.py':
        old_radius="str(y-2.5),'30','0','40','.4'])"
        assert s.count(old_radius)==1
        s=s.replace(old_radius,"str(y-2.5),'30','0','40',str(d['microphone_port']['diameter']/2)])")
    (new/name).write_text(s)
manifest={str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest() for f in new.iterdir() if f.is_file()}
(new/'input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Prepared R2 in a new directory; R1 unchanged')
