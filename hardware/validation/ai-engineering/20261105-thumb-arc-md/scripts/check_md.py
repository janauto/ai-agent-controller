"""独立复验：重新打开已保存的 FCStd，检查实体有效性、两两干涉、出模（拔模/倒扣）、天线净空、壁厚抽样。
用法: FreeCAD python scripts/check_md.py <任务目录>"""
import sys, os, json, math, itertools, time
TASK = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(TASK, 'scripts'))
from md_common import *

t0 = time.time()
fc = os.path.join(TASK, 'out', 'ThumbArc_MD_R1.FCStd')
doc = App.openDocument(fc)
objs = {o.Name: o for o in doc.Objects if o.TypeId == 'Part::Feature'}
rep = {'source': fc, 'parts': {}, 'interference': [], 'notes': []}

# 1 有效性 / 体积 / 质量
DENS = {'A_': 1.15, 'B_': 1.15, 'C_': 1.25, 'D_': 1.15, 'E_': 1.15, 'F_': 1.41, 'G_': 1.15, 'H_': 0.30}
mass = 0.0
for n, o in objs.items():
    s = o.Shape
    b = s.optimalBoundingBox() if hasattr(s, 'optimalBoundingBox') else s.BoundBox
    d = {'label': o.Label, 'valid': s.isValid(), 'solids': len(s.Solids), 'volume_mm3': round(s.Volume, 2),
         'size_mm': [round(b.XLength, 2), round(b.YLength, 2), round(b.ZLength, 2)]}
    if n[:2] in DENS:
        d['mass_g_est'] = round(s.Volume * DENS[n[:2]] / 1000, 2); mass += d['mass_g_est']
    rep['parts'][n] = d
rep['plastic_mass_g_est'] = round(mass, 1)

# 2 两两干涉（导线与焊盘/器件端点接触不计为装配干涉，单列）
names = sorted(objs)
INTENDED = {  # 设计意图内的接触/压缩
    ('G_MIC_BOOT', 'R_PCB_R7'): '硅胶套贴合板背面（名义 0 压缩，实际 0.15 预压）',
}
for a, b in itertools.combinations(names, 2):
    sa, sb = objs[a].Shape, objs[b].Shape
    ba = sa.optimalBoundingBox(); bb_ = sb.optimalBoundingBox()
    if not ba.intersect(bb_):
        continue
    try:
        v = sa.common(sb).Volume
    except Exception as e:
        v = -1; rep['notes'].append(f'common 失败 {a}×{b}: {e}')
    if abs(v) > 0.01:
        kind = 'wire' if (a.startswith('W_') or b.startswith('W_')) else 'solid'
        rep['interference'].append({'a': a, 'b': b, 'volume_mm3': round(v, 3), 'kind': kind,
                                    'intended': INTENDED.get((a, b)) or INTENDED.get((b, a))})
solid_hits = [i for i in rep['interference'] if i['kind'] == 'solid' and not i['intended']]
rep['interference_solid_unintended_count'] = len(solid_hits)

# 3 出模检查：在外表面/内表面采样法线，按所属零件的出模方向计算 n·d
outer = body_solid(0.0); inner = body_solid(WALL); tool, _ = parting_tool()
def sample_faces(solid, n_u=90, n_v=60):
    pts = []
    for f in solid.Faces:
        u0, u1, v0, v1 = f.ParameterRange
        for i in range(n_u):
            for j in range(n_v):
                u = u0 + (u1 - u0) * (i + 0.5) / n_u; v = v0 + (v1 - v0) * (j + 0.5) / n_v
                p = f.valueAt(u, v); nn = f.normalAt(u, v)
                pts.append((p, nn))
    return pts
def draft_eval(pts, cavity_side=True):
    res = {'white': [], 'grey': []}
    for p, nn in pts:
        side = 'white' if tool.isInside(p, 1e-6, True) else 'grey'
        d = D_WHITE if side == 'white' else D_GREY
        if not cavity_side:
            d = -d   # 型芯沿反向抽出；内表面外法线指向腔内
            nn = -nn
        res[side].append(nn.dot(d))
    out = {}
    for k, vals in res.items():
        vals.sort()
        out[k] = {'samples': len(vals), 'min_n_dot_d': round(vals[0], 4),
                  'undercut_pct(n·d<-0.02)': round(100 * sum(1 for x in vals if x < -0.02) / len(vals), 3),
                  'lt_1deg_pct(n·d<sin1°)': round(100 * sum(1 for x in vals if x < math.sin(math.radians(1))) / len(vals), 2),
                  'lt_3deg_pct': round(100 * sum(1 for x in vals if x < math.sin(math.radians(3))) / len(vals), 2)}
    return out
rep['draft_outer_cavity'] = draft_eval(sample_faces(outer), True)
rep['draft_inner_core'] = draft_eval(sample_faces(inner), False)

# 4 天线净空：金属/导线件到净空盒的最小距离
ko = Part.makeBox(18, 11.5, 13, V(3, 94.5, -4))
rep['antenna_keepout'] = {}
for n in names:
    if n.startswith(('R_SW', 'R_MOTOR', 'W_', 'R_SPEAKER', 'R_BATTERY')):
        rep['antenna_keepout'][n] = round(objs[n].Shape.distToShape(ko)[0], 2)

# 5 壁厚抽样：外表面点沿内法线到内表面距离
th = []
for p, nn in sample_faces(outer, 40, 24)[::3]:
    if p.y < 1 or p.y > 114:
        continue
    d = inner.distToShape(Part.Vertex(p))[0]
    th.append(d)
th.sort()
rep['wall_thickness_sample'] = {'n': len(th), 'min': round(th[0], 3), 'p05': round(th[len(th) // 20], 3), 'median': round(th[len(th) // 2], 3), 'max': round(th[-1], 3)}

# 6 关键间隙
def gap(a, b):
    return round(objs[a].Shape.distToShape(objs[b].Shape)[0], 3)
rep['gaps_mm'] = {
    '电池-后盖': gap('R_BATTERY', 'B_REAR_COVER'), '电池-内支架': gap('R_BATTERY', 'C_CARRIER'),
    '主板-白壳': gap('R_PCB_R7', 'A_FRONT_SHELL'), '主板-后盖': gap('R_PCB_R7', 'B_REAR_COVER'),
    '喇叭-白壳': gap('R_SPEAKER', 'A_FRONT_SHELL'), '马达-主板': gap('R_MOTOR', 'R_PCB_R7'),
    'USB-白壳': gap('R_USB_C', 'A_FRONT_SHELL'), 'USB-后盖': gap('R_USB_C', 'B_REAR_COVER'),
    'L开关-主板': gap('R_SW_L', 'R_PCB_R7'), 'R开关-主板': gap('R_SW_R', 'R_PCB_R7'),
    'VOICE开关-主板': gap('R_SW_VOICE', 'R_PCB_R7'), 'DRAW开关-电池': gap('R_SW_DRAW', 'R_BATTERY'),
    '复位顶杆-SW7': round(objs['F_RESET_PUSHER'].Shape.distToShape(Part.Vertex(V(19, 50.5, -1.55)))[0], 3),
    '白壳-后盖(非合模区)': gap('A_FRONT_SHELL', 'B_REAR_COVER'),
}
rep['seconds'] = round(time.time() - t0, 1)
json.dump(rep, open(os.path.join(TASK, 'out', 'check-report.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: rep[k] for k in ('plastic_mass_g_est', 'interference_solid_unintended_count', 'draft_outer_cavity', 'draft_inner_core', 'antenna_keepout', 'wall_thickness_sample', 'gaps_mm', 'seconds')}, ensure_ascii=False, indent=1))
for i in rep['interference']:
    print('INTF', i)
for n, d in rep['parts'].items():
    if not d['valid'] or d['solids'] != 1:
        print('PART', n, d)
