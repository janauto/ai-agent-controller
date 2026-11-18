"""独立重开 build_v03k.py 保存的 FCStd 做核对：零件两两干涉、按下行程、天线距离、背键脚尾余量、走线槽剩余壁厚。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python check_v03k.py [--bt 1.6|1.2] → out/md/BT*/check_report.json
"""
from pathlib import Path
import sys, json, itertools
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part   # noqa: E402

HERE = Path(__file__).resolve().parent; TASK = HERE.parent
P0 = TASK.parent / '20261029-pack-v03-printable'
BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else 1.6
TAG = f'BT{BT:.1f}'; OUTD = TASK / 'out' / 'md' / TAG
rep0 = json.loads((OUTD / 'build_report.json').read_text())
doc = A.openDocument(str(OUTD / f'PACK_V03K_{TAG}.FCStd'))
S = {o.Name: o.Shape.copy() for o in doc.Objects if o.TypeId == 'Part::Feature'}
A.closeDocument(doc.Name)
V = A.Vector
TOL = 0.001
out = dict(tag=TAG, valid={k: s.isValid() for k, s in S.items()}, interference=[], travel=[], antenna={}, tails={}, wall_at_wires={})

# 允许的重叠：螺钉进柱/先导孔、线束末端进焊点、开关按杆被压时、外购件之间的包络
SCREW = [k for k in S if k.startswith(('M2x5_', 'PCB_SCREW', 'CASE_SCREW'))]
ALLOW = set()
for s_ in SCREW:
    for h in ('REAR_SHELL', 'FRONT_SHELL', 'SEAT_V', 'SEAT_S', 'MAIN_PCB'):
        ALLOW.add(frozenset((s_, h)))
for w, t in (('WIRE_L', 'TAIL_L'), ('WIRE_R', 'TAIL_R'), ('WIRE_V', 'TAIL_V'), ('WIRE_S', 'TAIL_S')):
    ALLOW.add(frozenset((w, t))); ALLOW.add(frozenset(('SW_' + t[-1] + '_SKHLAJA010', t)))   # 脚尾包络里本来就含脚
    ALLOW.add(frozenset((w, 'SW_' + t[-1] + '_SKHLAJA010')))                                 # 线焊在脚上
    for j in ('PAD_JOINTS', 'MAIN_PCB', 'MAIN_PARTS'):
        ALLOW.add(frozenset((w, j)))
for a, b in (('WIRE_BAT', 'BAT'), ('WIRE_SPK', 'SPK'), ('WIRE_MOTOR', 'MOTOR'), ('WIRE_BAT', 'BAT_TRAY'), ('MAIN_PCB', 'MAIN_PARTS'), ('MAIN_PCB', 'PAD_JOINTS'),
             ('MAIN_PARTS', 'PAD_JOINTS'), ('SPK', 'SPK_GASKET'), ('WIRE_BAT', 'MAIN_PARTS'), ('WIRE_SPK', 'MAIN_PARTS'), ('WIRE_MOTOR', 'MAIN_PARTS'),
             ('WIRE_BAT', 'MAIN_PCB'), ('WIRE_SPK', 'MAIN_PCB'), ('WIRE_MOTOR', 'MAIN_PCB')):
    ALLOW.add(frozenset((a, b)))
SKIP = {'RF_ANTENNA', 'TAIL_V_RAW'}


def vol(a, b):
    try:
        c = a.common(b)
        return c.Volume if not c.isNull() else 0.0
    except Exception:
        return -1.0


names = [k for k in S if k not in SKIP]
for a, b in itertools.combinations(names, 2):
    if frozenset((a, b)) in ALLOW:
        continue
    sa, sb = S[a], S[b]
    if not sa.BoundBox.intersect(sb.BoundBox):
        continue
    v = vol(sa, sb)
    if v > 0.01 or v < 0:
        out['interference'].append(dict(a=a, b=b, vol=round(v, 4)))
    elif v > TOL:
        out.setdefault('contact', []).append(dict(a=a, b=b, vol=round(v, 4)))   # ≤0.01 mm³ 记为贴靠
print('干涉', out['interference'], flush=True)

# 按下行程：背键沿 −n 走 0.30（到止挡），顶键传力件沿 −Y 走 0.35；不和开关比（压开关本来就是要的）
for nm in ('V', 'S'):
    n = rep0['back_keys'][nm]['n']; cap = S['KEY_' + nm + '_BACK']
    for ph in (0.15, 0.30):
        mv = cap.copy(); mv.translate(V(-n[0] * ph, -n[1] * ph, -n[2] * ph))
        for k in names:
            if k in ('KEY_' + nm + '_BACK', 'SW_' + nm + '_SKHLAJA010') or not mv.BoundBox.intersect(S[k].BoundBox):
                continue
            v = vol(mv, S[k])
            if v > TOL:
                out['travel'].append(dict(key=nm, press=ph, hit=k, vol=round(v, 4)))
for nm, sw in (('KEY_LEFT_LINK', 'SW_L_SKHLAJA010'), ('KEY_RIGHT_LINK', 'SW_R_SKHLAJA010')):
    for ph in (0.15, 0.35):
        mv = S[nm].copy(); mv.translate(V(0, -ph, 0))
        for k in names:
            if k in (nm, sw) or not mv.BoundBox.intersect(S[k].BoundBox):
                continue
            v = vol(mv, S[k])
            if v > TOL:
                out['travel'].append(dict(key=nm, press=ph, hit=k, vol=round(v, 4)))
# 按杆接触：静止时压柱/压脚离按杆的间隙
for nm in ('V', 'S'):
    out.setdefault('rest_gap', {})[nm] = round(S['KEY_' + nm + '_BACK'].distToShape(S['SW_' + nm + '_SKHLAJA010'])[0], 3)
for nm, sw in (('L', 'KEY_LEFT_LINK'), ('R', 'KEY_RIGHT_LINK')):
    out.setdefault('rest_gap', {})[nm] = round(S[sw].distToShape(S['SW_' + nm + '_SKHLAJA010'])[0], 3)
print('行程', out['travel'], '静止间隙', out['rest_gap'], flush=True)

# 天线：金属件和线到天线保守体
ant = S['RF_ANTENNA']
for k in names:
    if k.startswith(('SW_', 'TAIL_', 'WIRE_', 'M2x5_', 'PCB_SCREW', 'CASE_SCREW')):
        out['antenna'][k] = round(ant.distToShape(S[k])[0], 2)
out['antenna_min'] = min(out['antenna'].items(), key=lambda kv: kv[1])
print('天线最近', out['antenna_min'], flush=True)

# 脚尾余量：按没剪脚的包络到主板 / 器件 / 焊点的距离（负 = 重叠）；剪过脚多 1.1
board = Part.makeCompound([S['MAIN_PCB'], S['MAIN_PARTS'], S['PAD_JOINTS']])
for nm in ('L', 'R', 'V', 'S'):
    t = S['TAIL_' + nm]; d = t.distToShape(board)[0]; ov = vol(t, board)
    if nm == 'V':
        raw = S['TAIL_V_RAW']; dr = raw.distToShape(board)[0]; ovr = vol(raw, board)
        out['tails'][nm] = dict(gap_trimmed=round(d, 3), gap_untrimmed=round(dr if ovr <= TOL else -ovr, 3), fits_untrimmed=ovr <= TOL)
    else:
        out['tails'][nm] = dict(gap_untrimmed=round(d if ov <= TOL else -ov, 3), gap_trimmed=round((d if ov <= TOL else 0) + 1.1, 3), fits_untrimmed=ov <= TOL)
print('脚尾', out['tails'], flush=True)

# 走线槽处剩余壁厚：线束包络 + 0.3 到外表面
src = json.loads((P0 / 'source-rings.json').read_text())


def bwire(points):
    c = Part.BSplineCurve(); c.interpolate(Points=[V(*p) for p in points], PeriodicFlag=True); return Part.Wire(c.toShape())


outer = Part.makeLoft([bwire(r) for r in src['rings']], True, True)
skin = Part.makeCompound(outer.Faces)
for k in ('WIRE_L', 'WIRE_R', 'WIRE_V', 'WIRE_S'):
    out['wall_at_wires'][k] = round(skin.distToShape(S[k])[0] - 0.3, 2)
print('线槽剩余壁厚', out['wall_at_wires'], flush=True)
out['pass'] = dict(interference=not out['interference'], travel=not out['travel'], antenna=out['antenna_min'][1] >= 15.0,
                   rest_gap_ok=all(abs(v - 0.05) < 0.02 for v in out['rest_gap'].values()), wall_ok=all(v >= 0.8 for v in out['wall_at_wires'].values()))
(OUTD / 'check_report.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))
print('pass', out['pass'])
