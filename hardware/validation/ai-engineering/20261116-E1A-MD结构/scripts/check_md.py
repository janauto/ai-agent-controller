"""独立重开 FCStd 核对（只读）：有效性、装配静态干涉、键行程、后盖+PCB 插入路径、键座装入路径、壁厚抽样、与 ID 外形的偏差。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python check_md.py [--bt 1.2]
只读保存后的原生文件和 build_meta.json；不重建几何。
"""
import sys, json, time, math
sys.path.insert(0, __import__('os').path.dirname(__file__))
from md_common import *   # noqa

BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else P['BT']
TAG = f'BT{BT:.1f}'
OUTD = OUT / TAG
meta = json.loads((OUTD / 'build_meta.json').read_text())
t0 = time.time()
doc = App.openDocument(str(OUTD / f'ZHDM_E1A_MD_R1_{TAG}.FCStd'))
S = {o.Label: o.Shape.copy() for o in doc.Objects if hasattr(o, 'Shape') and not o.Shape.isNull() and o.TypeId == 'Part::Feature'}
ROLE = {o.Label: o.Role for o in doc.Objects if hasattr(o, 'Role')}
App.closeDocument(doc.Name)
rep = dict(generated=time.strftime('%Y-%m-%d %H:%M'), BT=BT, source=str(OUTD / f'ZHDM_E1A_MD_R1_{TAG}.FCStd'))


def say(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ 1 有效性
inv = {}
for k, s in S.items():
    inv[k] = dict(role=ROLE.get(k), valid=s.isValid(), solids=len(s.Solids), volume=round(s.Volume, 2))
rep['inventory'] = inv
bad = [k for k, v in inv.items() if v['role'] == 'print' and (not v['valid'] or v['solids'] != 1)]
say('1 有效性', '自制件不合格:', bad, f'{time.time() - t0:.1f}s')

PCB = S['PCB_E24R7']; PCB_SOL = PCB.Solids
MADE = [k for k in S if ROLE.get(k) == 'print']
BUY = [k for k in S if ROLE.get(k) == 'buy']
SCREW = [k for k in BUY if k.startswith('M2')]

# 预期接触/啮合：螺纹进底孔、开关在键座板上、泡棉胶垫贴合等
EXPECT = {
    ('M2x5_键座前_1', 'ZHDM_E1A_001_前壳'), ('M2x5_键座前_2', 'ZHDM_E1A_001_前壳'),
    ('M2x5_键座后_1', 'ZHDM_E1A_002_后盖'), ('M2x5_键座后_2', 'ZHDM_E1A_002_后盖'),
    ('M2x6_PCB_1', 'ZHDM_E1A_002_后盖'), ('M2x6_PCB_2', 'ZHDM_E1A_002_后盖'), ('M2x6_PCB_3', 'ZHDM_E1A_002_后盖'),
    ('M2x6_底锁', 'ZHDM_E1A_002_后盖'),
    ('ZHDM_E1A_001_前壳', '扬声器泡棉'),     # 导声道背墙压泡棉下沿 0.1，密封
}


def vol_common(a, b):
    if not a.BoundBox.intersect(b.BoundBox):
        return 0.0
    try:
        return a.common(b).Volume
    except Exception:
        return -1.0


# ------------------------------------------------------------------ 2 装配静态干涉
names = MADE + BUY
pairs = []
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        a, b = names[i], names[j]
        v = vol_common(S[a], S[b])
        if abs(v) > 1e-4:
            pairs.append(dict(a=a, b=b, vol=round(v, 4), expected=(a, b) in EXPECT or (b, a) in EXPECT))
pcb_hits = []
for k in names:
    s = S[k]
    tot = 0.0; n = 0
    for ps in PCB_SOL:
        v = vol_common(s, ps)
        if abs(v) > 1e-4:
            tot += v; n += 1
    if n:
        pcb_hits.append(dict(part=k, vol=round(tot, 4), solids=n, expected=k.startswith('M2x6_PCB')))
rep['static_interference'] = dict(pairs=pairs, pcb=pcb_hits)
say('2 静态干涉', '非预期:', [(p['a'], p['b'], p['vol']) for p in pairs if not p['expected']],
    '| 与 PCB 非预期:', [(p['part'], p['vol']) for p in pcb_hits if not p['expected']], f'{time.time() - t0:.1f}s')

# ------------------------------------------------------------------ 3 键行程：0.05 接触，0.30 止挡（开关走完 0.25）
fr = {k: meta['frames'][k] for k in ('L', 'R', 'V', 'S')}
CAPN = {'L': 'ZHDM_E1A_010_键帽L', 'R': 'ZHDM_E1A_011_键帽R', 'V': 'ZHDM_E1A_012_键帽V', 'S': 'ZHDM_E1A_013_键帽S'}
SEAT = {'L': 'ZHDM_E1A_020_前键座', 'R': 'ZHDM_E1A_020_前键座', 'V': 'ZHDM_E1A_021_后键座', 'S': 'ZHDM_E1A_021_后键座'}
SHELL = {'L': 'ZHDM_E1A_001_前壳', 'R': 'ZHDM_E1A_001_前壳', 'V': 'ZHDM_E1A_002_后盖', 'S': 'ZHDM_E1A_002_后盖'}
SWN = {k: f'SW_{k}_SKHLAJA010' for k in 'LRVS'}


def depth_along(a, b, n, lo=0.0, hi=1.0, it=22):
    """a 沿 −n 平移多少开始碰 b（二分），在 [lo, hi] 内找不到返回 None。"""
    def hit(t):
        q = a.copy(); q.translate(V(*(-np.asarray(n) * t)))
        return vol_common(q, b) > 1e-5
    if hit(lo):
        return lo
    if not hit(hi):
        return None
    for _ in range(it):
        m = (lo + hi) / 2
        if hit(m):
            hi = m
        else:
            lo = m
    return round(hi, 4)


keys = {}
for k in 'LRVS':
    n = np.asarray(fr[k]['n'])
    cap = S[CAPN[k]]
    t_sw = depth_along(cap, S[SWN[k]], n, 0, 1.0)
    t_seat = depth_along(cap, S[SEAT[k]], n, 0, 1.0)
    t_shell = depth_along(cap, S[SHELL[k]], n, 0, 2.0)
    q = cap.copy(); q.translate(V(*(-n * (t_seat or 0))))
    others = [x for x in names if x not in (CAPN[k], SWN[k], SEAT[k])]
    clash = [x for x in others if vol_common(q, S[x]) > 1e-4]
    keys[k] = dict(contact_switch=t_sw, stop_on_seat=t_seat, first_shell_contact=t_shell,
                   switch_travel_at_stop=None if (t_sw is None or t_seat is None) else round(t_seat - t_sw, 4), clash_at_stop=clash)
rep['key_travel'] = keys
say('3 键行程', {k: (v['contact_switch'], v['stop_on_seat'], v['switch_travel_at_stop'], v['first_shell_contact'], v['clash_at_stop']) for k, v in keys.items()}, f'{time.time() - t0:.1f}s')

# ------------------------------------------------------------------ 4 后盖组件插入路径（沿 +bz 拔出 = 沿 −bz 插入）
LIDG = ['ZHDM_E1A_002_后盖', 'ZHDM_E1A_012_键帽V', 'ZHDM_E1A_013_键帽S', 'ZHDM_E1A_021_后键座', 'SW_V_SKHLAJA010', 'SW_S_SKHLAJA010', '马达LD0832AA', '马达胶垫',
        'M2x5_键座后_1', 'M2x5_键座后_2', 'M2x6_PCB_1', 'M2x6_PCB_2', 'M2x6_PCB_3']
TUBG = [x for x in names if x not in LIDG and x != 'M2x6_底锁']
bz = np.asarray(meta['board_axes']['bz'])
moving = [(k, S[k]) for k in LIDG] + [('PCB', PCB)]
steps = [0.02, 0.1, 0.25, 0.5, 1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 18, 20]
sweep = []
for t in steps:
    for km, sm in moving:
        q = sm.copy(); q.translate(V(*(bz * t)))
        for kf in TUBG:
            v = vol_common(q, S[kf]) if km != 'PCB' else sum(max(0, vol_common(ps, S[kf])) for ps in q.Solids if ps.BoundBox.intersect(S[kf].BoundBox))
            if v > 1e-4:
                sweep.append(dict(t=t, moving=km, fixed=kf, vol=round(v, 4)))
snap_zone = lambda r: r['moving'] == 'ZHDM_E1A_002_后盖' and r['fixed'] == 'ZHDM_E1A_001_前壳'
rep['lid_insertion'] = dict(direction=(-bz).tolist(), steps=steps, hits=sweep)
say('4 后盖插入', '非后盖-前壳接触:', [(r['t'], r['moving'], r['fixed'], r['vol']) for r in sweep if not snap_zone(r)][:12],
    '| 后盖-前壳（应只在卡扣弹性区）:', [(r['t'], r['vol']) for r in sweep if snap_zone(r)], f'{time.time() - t0:.1f}s')

# 后盖-前壳接触位置：是否都在卡扣凸点附近
snap_pts = [np.asarray(s['origin']) for s in meta['snaps']]
loc = []
for t in steps:
    q = S['ZHDM_E1A_002_后盖'].copy(); q.translate(V(*(bz * t)))
    c = q.common(S['ZHDM_E1A_001_前壳'])
    for sol in c.Solids:
        if sol.Volume > 1e-4:
            cm = np.array([sol.CenterOfMass.x, sol.CenterOfMass.y, sol.CenterOfMass.z])
            dmin = min(float(np.linalg.norm(cm - p)) for p in snap_pts)
            loc.append(dict(t=t, vol=round(sol.Volume, 4), center=[round(float(x), 2) for x in cm], dist_to_snap=round(dmin, 2)))
rep['lid_tub_contact_locations'] = loc
say('  后盖-前壳接触离卡扣原点距离', [(l['t'], l['dist_to_snap']) for l in loc])

# ------------------------------------------------------------------ 5 前键座装入路径（键帽先从内侧放进开口，再装键座：沿 −n 退出 12 mm 后沿 +y 退出）
nF = np.asarray(fr['R']['n'])
seatg = ['ZHDM_E1A_020_前键座', 'SW_L_SKHLAJA010', 'SW_R_SKHLAJA010']
fixedF = ['ZHDM_E1A_001_前壳', '扬声器1510', '电池602030占位', '电池泡棉', '麦克风硅胶套', '扬声器泡棉']
seat_hits = []
for t in [0.1, 0.5, 1, 2, 3, 4, 5, 6, 8, 10, 12]:
    for km in seatg:
        q = S[km].copy(); q.translate(V(*(-nF * t)))
        for kf in fixedF:
            v = vol_common(q, S[kf])
            if v > 1e-4:
                seat_hits.append(dict(t=t, moving=km, fixed=kf, vol=round(v, 4)))
rep['front_seat_insertion'] = seat_hits
say('5 前键座装入', seat_hits[:10], f'{time.time() - t0:.1f}s')

# ------------------------------------------------------------------ 6 最小间隙（关键对）
def gap(a, b):
    try:
        return round(a.distToShape(b)[0], 3)
    except Exception:
        return None


def gap_pcb(a):
    best = 1e9; who = None
    for i, ps in enumerate(PCB_SOL):
        bb = ps.BoundBox; ab = a.BoundBox
        if bb.XMin > ab.XMax + 3 or bb.XMax < ab.XMin - 3 or bb.YMin > ab.YMax + 3 or bb.YMax < ab.YMin - 3 or bb.ZMin > ab.ZMax + 3 or bb.ZMax < ab.ZMin - 3:
            continue
        d = gap(a, ps)
        if d is not None and d < best:
            best, who = d, i
    return (round(best, 3) if best < 1e8 else None), who


crit = {}
for k in ['ZHDM_E1A_020_前键座', 'ZHDM_E1A_021_后键座', 'SW_L_SKHLAJA010', 'SW_R_SKHLAJA010', 'SW_V_SKHLAJA010', 'SW_S_SKHLAJA010',
          '电池602030占位', '扬声器1510', '马达LD0832AA', 'ZHDM_E1A_001_前壳', 'M2x5_键座前_1', 'M2x5_键座前_2', 'M2x5_键座后_1', 'M2x5_键座后_2']:
    d, who = gap_pcb(S[k])
    crit[k + ' ↔ PCB'] = dict(gap=d, pcb_solid=who)
crit['电池 ↔ 前键座'] = dict(gap=gap(S['电池602030占位'], S['ZHDM_E1A_020_前键座']))
crit['马达 ↔ 前键座'] = dict(gap=gap(S['马达LD0832AA'], S['ZHDM_E1A_020_前键座']))
crit['硅胶套 ↔ 前键座'] = dict(gap=gap(S['麦克风硅胶套'], S['ZHDM_E1A_020_前键座']))
rep['clearances'] = crit
say('6 间隙', {k: v['gap'] for k, v in crit.items()}, f'{time.time() - t0:.1f}s')

# ------------------------------------------------------------------ 7 与 ID 外形的偏差、基础壁厚
F = form()
outer = S['外形_ID']
rng = np.random.default_rng(1)


def area_samples(shape, n, tol=0.2):
    v, t = shape.tessellate(tol)
    Vv = np.array([[p.x, p.y, p.z] for p in v]); T = np.array(t)
    a, b, c = Vv[T[:, 0]], Vv[T[:, 1]], Vv[T[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    idx = rng.choice(len(T), size=n, p=ar / ar.sum())
    r1, r2 = rng.random(n), rng.random(n); sq = np.sqrt(r1)
    return (1 - sq)[:, None] * a[idx] + (sq * (1 - r2))[:, None] * b[idx] + (sq * r2)[:, None] * c[idx]


pv = area_samples(outer, 4000).astype(np.float32)
fv = np.abs(F.field(pv[:, 0], pv[:, 1], pv[:, 2]))
edges = Part.makeCompound(outer.Edges)
de = np.array([edges.distToShape(Part.Vertex(V(*map(float, p))))[0] for p in pv[:600]])
flat = de > 1.5
rep['id_fidelity'] = dict(samples=int(len(pv)), p50=round(float(np.percentile(fv, 50)), 4), p95=round(float(np.percentile(fv, 95)), 4),
                          max=round(float(fv.max()), 3),
                          flat_faces=dict(n=int(flat.sum()), p95=round(float(np.percentile(fv[:600][flat], 95)), 4), max=round(float(fv[:600][flat].max()), 4)),
                          near_edges=dict(n=int((~flat).sum()), p95=round(float(np.percentile(fv[:600][~flat], 95)), 4), max=round(float(fv[:600][~flat].max()), 4)),
                          note='按面积均匀取点；|ID 隐式场|≈到 ID 表面的距离。离棱 >1.5 mm 的平面区应接近 0；棱边差异来自 B-rep 圆角 0.6 对 ID smax k=1.1，凹鞍处来自 ID 的 k=5 融合')
say('7 ID 偏差', rep['id_fidelity'])
PL = world_planes(F)
inner = polytope(PL, P['WALL']).cut(saddle_cutter(F, extra=P['WALL'] * float(PL['B'][0][1] + F.t * PL['B'][0][2])))
iv = area_samples(inner, 500, 0.5)
th = np.array([outer.distToShape(Part.Vertex(V(*map(float, p))))[0] for p in iv])
rep['base_wall'] = dict(samples=int(len(th)), min=round(float(th.min()), 3), p05=round(float(np.percentile(th, 5)), 3), median=round(float(np.median(th)), 3),
                        frac_lt_1_7=round(float((th < 1.7).mean()), 4), note='基础壳（未计止口、卡扣槽、键开口等局部特征）；按面积均匀取点')
say('  基础壁厚', rep['base_wall'], f'{time.time() - t0:.1f}s')

# ------------------------------------------------------------------ 8 外表面完整性：ID 外形表面上的点都要被前壳/后盖/键帽盖住
skin = [S[k] for k in ('ZHDM_E1A_001_前壳', 'ZHDM_E1A_002_后盖', 'ZHDM_E1A_010_键帽L', 'ZHDM_E1A_011_键帽R', 'ZHDM_E1A_012_键帽V', 'ZHDM_E1A_013_键帽S')]
sp = area_samples(outer, 3000)
holes_expected = []
miss = []
for p_ in sp:
    vx = Part.Vertex(V(*map(float, p_)))
    dmin = min(s_.distToShape(vx)[0] for s_ in skin)
    if dmin > 0.05:
        miss.append([round(float(x), 2) for x in p_] + [round(dmin, 3)])
# 预期的外表面开口：4 个键缝（0.15）、USB 通道、出声缝、麦克风孔、底锁沉孔
def expected_hole(q):
    q = np.asarray(q[:3])
    for k in 'LRVS':
        f_ = meta['frames'][k]; o_ = np.asarray(f_['o'])
        if np.linalg.norm(q - o_) < 9.0:
            return '键缝'
    if q[2] < 0.05:
        return '底面开孔（USB/出声缝/底锁）'
    if np.linalg.norm(q - np.asarray(meta['mic']['crease'])) < 1.0:
        return '麦克风孔'
    return None
cls = {}
for m_ in miss:
    c_ = expected_hole(m_) or '非预期'
    cls.setdefault(c_, []).append(m_)
rep['outer_skin'] = dict(samples=len(sp), uncovered=len(miss), by_class={k: len(v) for k, v in cls.items()}, unexpected=cls.get('非预期', [])[:20])
say('8 外表面完整性', rep['outer_skin']['by_class'], '非预期样例', rep['outer_skin']['unexpected'][:5], f'{time.time() - t0:.1f}s')

(OUTD / 'check_report.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=float))
say('写出', OUTD / 'check_report.json', f'{time.time() - t0:.1f}s')
