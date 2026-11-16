"""E1-A MD 结构 R1：前壳 + 后盖 + 四键帽 + 前/后键座，外购件按资料尺寸建工程包络，保存原生 FCStd 并导出 STEP/STL。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python build_md.py [--bt 1.2]
装配方案（详见 设计说明.md）：
  - 前壳（含头部）+ 后盖；分模线全部落在既有棱线上：左右后棱（L|CBL、R|CBR）、背面顶棱（B|BT）、底面。
  - PCB 用 3 颗 M2 自攻从 B 面锁在后盖的三根柱上；后盖连板一起沿板法线（−bz）推入前壳。
  - 后盖上端两侧各一个可退卡扣（悬臂自由长约 5.3 mm、凸点 0.4），底面一颗 M2 从下往上锁后盖底柱。
  - 键：SKHLAJA010 卡脚直接卡进键座板的 Ø1.25 孔（孔距 6.5），键帽压柱空程 0.05，止挡柱落在键座板上（行程 0.30 = 0.05 + 0.25）。
"""
import sys, json, time, hashlib
sys.path.insert(0, __import__('os').path.dirname(__file__))
from md_common import *   # noqa
import MeshPart

BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else P['BT']
TAG = f'BT{BT:.1f}'
t0 = time.time()
LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a); LOG.append(s); print(s, flush=True)


# ================================================================== 外形与壳
F = form(); PL = world_planes(F); SAD = saddle(F); W = P['WALL']
po = polytope(PL)
VB = 1.8 * float(PL['B'][0][1] + F.t * PL['B'][0][2])     # 沿 B 面法线 1 mm 对应的 v 变化 ×1.8
OUTER = po.makeFillet(P['FILLET'], po.Edges).cut(saddle_cutter(F))


def off(t):
    return polytope(PL, t).cut(saddle_cutter(F, extra=t * VB / 1.8))


INNER = off(W)
SHELL = OUTER.cut(INNER)
log('外形', OUTER.isValid(), round(OUTER.Volume, 1), '壳', SHELL.isValid(), round(SHELL.Volume, 1), f'{time.time() - t0:.1f}s')

# 分模面：过左右后棱（拟合残差见 log）
pts = np.array([line_of_planes(PL[a], PL[b], z) for a, b in (('L', 'CBL'), ('R', 'CBR')) for z in (8.0, 60.0, 100.0)])
c = pts.mean(0); _, _, vt = np.linalg.svd(pts - c); NP = vt[2] * (1 if vt[2][1] > 0 else -1); DP = -float(NP @ c)
log('分模面 n', np.round(NP, 4), 'd', round(DP, 3), '过棱残差 max', round(float(np.abs(pts @ NP + DP).max()), 3))
nB, _ = PL['B']; nT, _ = PL['BT']; e = np.cross(nB, nT); e /= np.linalg.norm(e)
MT = np.cross(e, nB); MT /= np.linalg.norm(MT); MT *= (1 if MT[2] > 0 else -1)
DT = -float(MT @ line_of_planes(PL['B'], PL['BT'], 110.0))

LID_REGION = halfspace(-NP, -DP).common(halfspace(MT, DT))
BELOW_TOP = halfspace(MT, DT)


def band(depth):
    return halfspace(NP, DP).common(halfspace(-NP, -(DP + depth)))


LIP = off(W - P['lip_t']).cut(INNER).common(band(P['lip_d'])).common(BELOW_TOP)
# 头部左上斜切面 TL 在分模面前方（前壳一侧）：止口在 TL 附近再收 0.3，退出时往 TL 外侧移 0.08·t 也碰不到槽外层
nTL, dTL = PL['TL']
LIP = LIP.common(halfspace(nTL, dTL + (W - P['lip_t']) + 0.3))
# 止口槽：分模面前方的外表面只有 L/R 等面（后倒角 CBL/CBR 都在分模面后方），所以开槽用的偏置多面体不计 CBL/CBR，
# 槽外边界在后棱附近也沿 L/R 的 0.8 偏置走，止口（离 L/R ≥0.9）沿插入方向退出时不会斜着刮到外层。
# 插入方向有 +z 分量（退出 1.7 抬 0.24），槽在顶切面以上多开 0.4。R1 曾用止口平移副本扫掠：0.4 步长留锯齿残片，0.1 步长布尔失败把前壳切成 12 块。
GROOVE_PL = [k for k in PL if k not in ('CBL', 'CBR')]
LIP_CUT = (polytope(PL, W - P['lip_t'] - P['lip_gap'], names=GROOVE_PL).cut(INNER)
           .common(band(P['lip_d'] + P['lip_gap'])).common(halfspace(MT, DT - 0.4)))
tub = SHELL.cut(LID_REGION).cut(LIP_CUT)
lid = SHELL.common(LID_REGION).fuse(LIP)
log('分件', '前壳', round(tub.Volume, 1), '后盖', round(lid.Volume, 1))

# ================================================================== 键位基准与叠层
sw = P['sw']
S_CAP_IN = -W
S_FL = S_CAP_IN - P['flange_t']
S_PL = S_FL - P['plunger']
S_STEM = S_PL - P['gap']
S_MF = S_STEM - sw['H_tot']            # 键座板前面 = 开关安装面
S_PB = S_MF - P['plate_t']
STOP = P['gap'] + sw['travel']          # 0.30：开关走完名义行程时止挡柱落到键座板
S_POST = S_MF + STOP
STACK = dict(S_CAP_IN=S_CAP_IN, S_FL=S_FL, S_PL=S_PL, S_STEM=S_STEM, S_MF=S_MF, S_PB=S_PB, S_POST=S_POST, STOP=STOP)
log('键叠层', {k: round(v, 3) for k, v in STACK.items()})

# 键位直接取 B-rep 平面（F1 / B），不用隐式场梯度：凹鞍的平滑融合会让场梯度在 V 键处偏 1.9°
fR = plane_frame(PL['F1'], *P['keys_front']['R']); fL = plane_frame(PL['F1'], *P['keys_front']['L'])
fS = plane_frame(PL['B'], *P['keys_back']['S']); fV = plane_frame(PL['B'], *P['keys_back']['V'])
fR0 = surface_frame(F.field, *P['keys_front']['R']); fV0 = surface_frame(F.field, *P['keys_back']['V'], back=True)
fL0, fS0 = fR0, fV0
log('平面法线与 ID 场梯度夹角(°)：R', round(float(np.degrees(np.arccos(np.clip(fR0.n @ fR.n, -1, 1)))), 3),
    'V', round(float(np.degrees(np.arccos(np.clip(fV0.n @ fV.n, -1, 1)))), 3), '；位置差 mm：R', round(float(np.linalg.norm(fR0.o - fR.o)), 3), 'V', round(float(np.linalg.norm(fV0.o - fV.o)), 3))


def local_of(fr, p):
    q = np.asarray(p) - fr.o
    return float(q @ fr.u), float(q @ fr.w), float(q @ fr.n)


dwL = local_of(fR, fL.o); dwV = local_of(fS, fV.o)
log('L 相对 R (u,w,s)', np.round(dwL, 3), 'V 相对 S', np.round(dwV, 3))


def cap(fr, spec, rotated):
    """键帽：外表面与壳外形同面（取 OUTER 交集），翻边在壳内，中心压柱，四根止挡柱。"""
    hu, hw = spec['w'] / 2, spec['h'] / 2
    body = rrect_prism(fr, 0, 0, hu, hw, spec['r'], S_FL + 0.05, 1.5).common(OUTER)
    fl = rrect_prism(fr, 0, 0, hu + P['flange'], hw + P['flange'], spec['r'] + 0.6, S_FL, S_CAP_IN)
    fl = fl.common(off(W + 0.05))                      # 翻边不碰壳内壁
    pu, pw = (0.5, 1.2) if rotated else (1.2, 0.5)     # 压柱 2.4×1.0，落在 3×1.5 按杆内
    plg = box_local(fr, -pu, pu, -pw, pw, S_PL, S_FL + 0.01)
    posts = []
    for su in (-1, 1):
        for sw_ in (-1, 1):
            cu, cw = ((2.9 * su, 4.3 * sw_) if rotated else (4.3 * su, 2.9 * sw_))
            posts.append(box_local(fr, cu - P['post'] / 2, cu + P['post'] / 2, cw - P['post'] / 2, cw + P['post'] / 2, S_POST, S_FL + 0.01))
    return single_solid(fuse_all([body, fl, plg] + posts), 'cap')


def opening(fr, spec):
    c_ = P['cap_clear']
    return rrect_prism(fr, 0, 0, spec['w'] / 2 + c_, spec['h'] / 2 + c_, spec['r'] + c_, -W - 0.6, 2.0)


def switch(fr, rotated, trimmed=True):
    """SKHLAJA010 工程包络（Drawing No.1）：本体 6×3.5×3.5、按杆 3×1.5 高 0.8、两脚孔距 6.5、安装面下脚长 3.5（剪到 0.8）。"""
    bu, bw = (sw['D'] / 2, sw['W'] / 2) if rotated else (sw['W'] / 2, sw['D'] / 2)
    body = box_local(fr, -bu, bu, -bw, bw, S_MF, S_MF + sw['H_body'])
    su_, sw2 = (sw['stem_d'] / 2, sw['stem_w'] / 2) if rotated else (sw['stem_w'] / 2, sw['stem_d'] / 2)
    stem = rrect_prism(fr, 0, 0, su_, sw2, 0.3, S_MF + sw['H_body'] - 0.01, S_STEM)
    L = sw['lead_trim'] if trimmed else sw['lead_len']
    leads = []
    for sg in (-1, 1):
        if rotated:
            leads.append(box_local(fr, -0.4, 0.4, sg * sw['pitch'] / 2 - 0.25, sg * sw['pitch'] / 2 + 0.25, S_MF - P['plate_t'] - L, S_MF + 1.0))
        else:
            leads.append(box_local(fr, sg * sw['pitch'] / 2 - 0.25, sg * sw['pitch'] / 2 + 0.25, -0.4, 0.4, S_MF - P['plate_t'] - L, S_MF + 1.0))
    return fuse_all([body, stem] + leads)


def seat_holes(fr, rotated):
    hs = []
    for sg in (-1, 1):
        cu, cw = (0, sg * sw['pitch'] / 2) if rotated else (sg * sw['pitch'] / 2, 0)
        hs.append(cyl_local(fr, cu, cw, sw['hole'] / 2, S_PB - 1, S_MF + 1))
    return hs


# ------------------------------------------------------------------ 前键：键帽、开口、键座、壳上柱
caps = {'L': cap(fL, P['cap_front'], False), 'R': cap(fR, P['cap_front'], False),
        'V': cap(fV, P['cap_back'], True), 'S': cap(fS, P['cap_back'], True)}
switches = {k: switch(fr, rot) for k, fr, rot in (('L', fL, False), ('R', fR, False), ('V', fV, True), ('S', fS, True))}
for k, fr, spec in (('L', fL, P['cap_front']), ('R', fR, P['cap_front'])):
    tub = tub.cut(opening(fr, spec))
for k, fr, spec in (('V', fV, P['cap_back']), ('S', fS, P['cap_back'])):
    lid = lid.cut(opening(fr, spec))

RB = P['boss_od'] / 2
EAR_F, EAR_B = S_MF + P['ear_rise'], S_MF + P['ear_rise'] - P['ear_t']


def seat_plate(fr, u0, u1, w0, w1, screws, rotated, holes_frames):
    plate = rrect_prism(fr, (u0 + u1) / 2, (w0 + w1) / 2, (u1 - u0) / 2, (w1 - w0) / 2, 1.5, S_PB, S_MF)
    parts = [plate]
    for (cu, cw) in screws:
        parts.append(cyl_local(fr, cu, cw, 2.7, S_PB, EAR_F))
    s = fuse_all(parts)
    for (cu, cw) in screws:
        s = s.cut(cyl_local(fr, cu, cw, P['clear_hole'] / 2, S_PB - 1, EAR_F + 1))
        s = s.cut(cyl_local(fr, cu, cw, 2.0, S_PB - 1, EAR_B))          # 螺钉头沉进耳里
    for hf in holes_frames:
        for h in seat_holes(hf, rotated):
            s = s.cut(h)
    return single_solid(s, 'seat')


def wall_posts(fr, pts_uw, s_top, shell_shape, pilot=True):
    """从壳内壁长到 s_top 的柱（螺钉柱带 Ø1.6 盲孔）。柱底伸进壁内 0.3。"""
    out = shell_shape
    for (cu, cw) in pts_uw:
        out = out.fuse(cyl_local(fr, cu, cw, RB, s_top, 1.0).common(off(W - 0.3)))
    if pilot:
        for (cu, cw) in pts_uw:
            out = out.cut(cyl_local(fr, cu, cw, P['pilot'] / 2, s_top - 0.5, -W + 0.4))
    return out


# 前键座：竖条，跨 L/R；两颗 M2×5 在 R 下方、L 上方
wl = dwL[1]
front_screws = [(0.0, -8.6), (0.0, wl + 8.6)]
seat_f = seat_plate(fR, -5.8, 5.8, -11.2, wl + 11.2, front_screws, False, [fR, fL])
tub = wall_posts(fR, front_screws, EAR_F, tub)
# 后键座：横跨 V/S，两颗 M2×5 在两键之间左右
wv = dwV[1]
back_screws = [(-7.0, wv / 2), (7.0, wv / 2)]          # 两键之间，避开键帽翻边（|w|≤5.5）和左右侧壁
seat_b = seat_plate(fS, -9.7, 9.7, -6.0, wv + 6.0, back_screws, True, [fS, fV])
lid = wall_posts(fS, back_screws, EAR_F, lid)
log('键座', '前', round(seat_f.Volume, 1), '后', round(seat_b.Volume, 1), f'{time.time() - t0:.1f}s')

# ================================================================== PCB：后盖三柱（M2 自攻从 B 面锁入）
RBd = board_R(); BXw, BYw, BZw = RBd[:, 0], RBd[:, 1], RBd[:, 2]


def ray_exit(o, d, planes_off):
    """从腔内点 o 沿 d 到内腔边界（凸多面体）的距离。"""
    best = 1e9
    for k, (n, dd) in PL.items():
        nd = float(n @ d)
        if nd > 1e-6:
            best = min(best, -(float(n @ o) + dd + planes_off) / nd)
    return best


HOLES = [(5.0, 14.5), (19.0, 14.5), (12.0, 72.5)]
pcb_boss_info = []
for (hx, hy) in HOLES:
    o = b2w(hx, hy, BT)
    fr = Frame(o, BXw, BYw, BZw)
    L_ = ray_exit(o, BZw, W)
    b = cyl_local(fr, 0, 0, RB, 0.0, L_ + 0.8).common(off(W - 0.4))
    lid = lid.fuse(b).cut(cyl_local(fr, 0, 0, P['pilot'] / 2, -0.5, L_ - 0.8))
    pcb_boss_info.append(dict(hole=[hx, hy], length=round(L_, 2)))
log('PCB 柱长', pcb_boss_info)

# ================================================================== 后盖卡扣（上端两侧）与前壳卡槽
snap_info = []
for side, pname in ((-1, 'L'), (1, 'R')):
    n_s, d_s = PL[pname]
    zc = 92.0
    # 侧壁外表面、分模面与 z=zc 三面交点
    A = np.array([n_s, NP, [0, 0, 1.0]]); p_out = np.linalg.solve(A, -np.array([d_s, DP, -zc]))
    ins = -BZw - (n_s @ -BZw) * n_s; ins /= np.linalg.norm(ins)      # 插入方向在侧壁面内的投影
    wv_ = np.cross(n_s, ins)
    fr = Frame(p_out, ins, wv_, n_s)
    root = box_local(fr, -0.2, 1.55, -2.0, 2.0, -2.9, -1.75)
    arm = box_local(fr, 1.5, 7.6, -2.0, 2.0, -2.9, -1.9)
    tri = Part.Face(Part.makePolygon([V(6.0, -2.0, -1.95), V(7.6, -2.0, -1.95), V(7.2, -2.0, -1.5), V(6.4, -2.0, -1.5), V(6.0, -2.0, -1.95)]))
    bump = fr.place(tri.extrude(V(0, 4.0, 0)))
    lid = lid.fuse(fuse_all([root, arm, bump]))
    pocket = box_local(fr, 5.75, 7.85, -2.3, 2.3, -1.85, -1.2)
    tub = tub.cut(pocket)
    snap_info.append(dict(side=pname, z=zc, origin=[round(float(x), 2) for x in p_out]))

# ================================================================== 底面锁螺钉：前壳底加厚垫 + 沉孔，后盖底柱
SCR = np.array([-7.0, 6.0])        # 螺钉轴 (x, y)；加厚垫 r3.2 不进止口槽（槽前沿 y≈9.4）
pad = Part.makeCylinder(3.0, 1.6, V(SCR[0], SCR[1], W - 0.2)).common(off(W - 0.3))
tub = tub.fuse(pad)
tub = tub.cut(Part.makeCylinder(1.2, 10, V(SCR[0], SCR[1], -1)))
tub = tub.cut(Part.makeCylinder(2.2, 1.5 + 1, V(SCR[0], SCR[1], -1)))      # 沉孔 Ø4.4 深 1.5（M2 小盘头 Ø3.5×1.3）
boss_z0 = W - 0.2 + 1.6 + 0.1
lb = Part.makeCylinder(2.5, 6.0, V(SCR[0], SCR[1], boss_z0))
web = Part.makeBox(2.0, 12.0, 6.0, V(SCR[0] - 1.0, SCR[1], boss_z0))
lb = lb.fuse(web).common(off(W - 0.4))
lid = lid.fuse(lb).cut(Part.makeCylinder(0.8, 5.5, V(SCR[0], SCR[1], boss_z0 - 0.1)))

# ================================================================== USB：沿插座轴的插头胶壳通道 + 护圈
up = P['usb_pocket']
f_usb = Frame(b2w(12.0, 0.0, -1.6), BXw, BZw, -BYw)         # n 指向插座口外（向下），(u,w,n) 右手
tub = tub.fuse(rrect_prism(f_usb, 0, 0, up['w'] / 2 + 1.2, up['h'] / 2 + 1.2, up['r'] + 1.2, up['mouth_gap'], 6.0).common(off(0.3)))
tub = tub.cut(rrect_prism(f_usb, 0, 0, up['w'] / 2, up['h'] / 2, up['r'], up['mouth_gap'], 12.0))

# ================================================================== 扬声器：外框托耳 + 密封内框 + 前腔导声到底面细缝
f_spk = Frame(b2w(12.0, 11.0, -3.9), -BXw, BYw, -BZw)       # s=0 扬声器背面，s>0 朝前壳（发声面在 s=3.5）
# 说明：这里 n 取 −bz（朝前），扬声器占 s∈[0,3.5]，泡棉 s∈[3.5,4.0]，前腔在 s>4.0 到前壁
SPK = dict(hu=5.0, hw=7.5, r=2.5, ear_w=2.0, ear_len=2.5, foam_t=0.5)
spk_body = rrect_prism(f_spk, 0, 0, SPK['hu'], SPK['hw'], SPK['r'], 0.0, 3.5)
spk_ears = fuse_all([box_local(f_spk, -SPK['ear_w'], SPK['ear_w'], sg * SPK['hw'] - (SPK['ear_len'] if sg < 0 else 0), sg * SPK['hw'] + (SPK['ear_len'] if sg > 0 else 0), 0.0, 0.6) for sg in (-1, 1)])
speaker = spk_body.fuse(spk_ears)
foam_spk = rrect_prism(f_spk, 0, 0, 5.3, 7.8, 2.6, 3.5, 4.0).cut(rrect_prism(f_spk, 0, 0, 3.25, 5.5, 1.5, 3.4, 4.1))
outer_ring = rrect_prism(f_spk, 0, 0, 6.6, 10.6, 3.0, 0.6, 40.0).cut(rrect_prism(f_spk, 0, 0, 5.3, 7.8, 2.6, -1, 41.0))
seal_rim = rrect_prism(f_spk, 0, 0, 5.3, 7.8, 2.6, 4.0, 40.0).cut(rrect_prism(f_spk, 0, 0, 4.3, 6.5, 2.0, 3.9, 41.0))
# 导声道：扬声器本体下沿（w −7.5）以下往后退到 s 2.6（USB 护圈前沿在 s≈2.3），背墙 s 2.6–3.6 与泡棉下沿（s 3.5）搭 0.1 封住
duct_side = fuse_all([box_local(f_spk, sg * 4.3 - (1.0 if sg < 0 else 0), sg * 4.3 + (1.0 if sg > 0 else 0), -30.0, -6.0, 3.6, 40.0) for sg in (-1, 1)]
                     + [box_local(f_spk, sg * 4.3 - (1.0 if sg < 0 else 0), sg * 4.3 + (1.0 if sg > 0 else 0), -30.0, -7.8, 2.6, 3.7) for sg in (-1, 1)])
duct_back = box_local(f_spk, -5.3, 5.3, -30.0, -7.8, 2.6, 3.6)
opening_dn = box_local(f_spk, -3.3, 3.3, -11.0, -5.5, 3.6, 41.0)            # 内框、外框下边开口通向导声道（s 0.6–2.6 的托耳框保留）
spk_holder = fuse_all([outer_ring, seal_rim, duct_side, duct_back]).cut(opening_dn)
spk_holder = spk_holder.common(off(W - 0.3)).common(halfspace(np.array([0, 0, -1.0]), W - 0.3))
tub = tub.fuse(spk_holder)
# 底面细缝：落在导声道内（前壁内面与导声道背墙之间），5 条 0.9 宽
zf = W
def y_on_plane_s(sval, x_):
    # 导声道背墙所在平面（f_spk 的 s=sval）与 z=zf、x=x_ 的交点 y
    n_ = f_spk.n; o_ = f_spk.o + sval * n_
    return float(o_[1] - (n_[0] * (x_ - o_[0]) + n_[2] * (zf - o_[2])) / n_[1])
def y_inner_front(x_):
    best = -1e9
    for k in ('F1', 'F2', 'CFL', 'CFR', 'BF'):
        n_, d_ = PL[k]
        if n_[1] < -1e-6:
            best = max(best, -(d_ + W + n_[0] * x_ + n_[2] * zf) / n_[1])
    return best
slot_info = []
for i in range(-2, 3):
    cx_ = 1.0 + 1.6 * i
    y0_ = y_inner_front(cx_) + 0.4; y1_ = y_on_plane_s(2.6, cx_) - 0.4
    if y1_ - y0_ > 0.6:
        tub = tub.cut(Part.makeBox(0.9, y1_ - y0_, 10, V(cx_ - 0.45, y0_, -2)))
        slot_info.append([round(cx_, 2), round(y0_, 2), round(y1_, 2)])
log('出声细缝 (x, y0, y1)', slot_info)

# ================================================================== 马达：后盖内壁贴片 + 定位环（掌侧壁前后只有约 7.4 mm，放不下 φ8，R1 首版干涉 12.9 mm³）
nBw, dBw = PL['B']
zM, xM = 30.0, 1.0
yM = -(dBw + W + nBw[0] * xM + nBw[2] * zM) / nBw[1]
pM = np.array([xM, yM, zM])
uM = np.cross([0.0, 0.0, 1.0], nBw); uM /= np.linalg.norm(uM)
fM = Frame(pM, uM, np.cross(nBw, uM), nBw)  # s=0 后盖内壁面，s<0 进腔
motor = cyl_local(fM, 0, 0, 4.0, -0.45 - 3.25, -0.45).fuse(box_local(fM, -1.5, 1.5, 0, 5.75, -0.45 - 2.5, -0.45))
motor_tape = cyl_local(fM, 0, 0, 4.0, -0.45, 0.0)
ring = cyl_local(fM, 0, 0, 5.2, -2.0, 0.5).cut(cyl_local(fM, 0, 0, 4.2, -2.1, 0.6)).cut(box_local(fM, -1.8, 1.8, 0, 8, -2.1, 0.6))
lid = lid.fuse(ring.common(off(W - 0.3)))

# ================================================================== 麦克风：棱线 Ø0.8 进声孔 + 壳内硅胶套座
zmic = float(b2w(4.71, 68.5, 0)[2])
A = np.array([PL['F1'][0], PL['F2'][0], [0, 0, 1.0]])
p_crease = np.linalg.solve(A, -np.array([PL['F1'][1], PL['F2'][1], -zmic]))
p_hole = b2w(4.71, 68.5, 0.0)
ax = (p_hole - p_crease); Lmic = float(np.linalg.norm(ax)); ax /= Lmic
u_ = np.cross([0, 0, 1.0], ax); u_ /= np.linalg.norm(u_); w_ = np.cross(ax, u_)
fMic = Frame(p_crease, u_, w_, ax)         # s 从外表面沿声道往板走
m = P['mic']
s_in = W / max(1e-6, float(-PL['F1'][0] @ ax))          # 沿声道方向穿过壁所需长度（近似）
mic_boss = cyl_local(fMic, 0, 0, m['boss_od'] / 2, s_in - 0.6, s_in + 3.0)
tub = tub.fuse(mic_boss.common(off(W - 0.3)))
tub = tub.cut(cyl_local(fMic, 0, 0, m['socket'] / 2, s_in + 3.0 - m['depth'], s_in + 3.5))
tub = tub.cut(cyl_local(fMic, 0, 0, m['hole'] / 2, -1.0, s_in + 1.0))
sleeve_s0 = s_in + 3.0 - m['depth']
sleeve = cyl_local(fMic, 0, 0, m['sleeve_od'] / 2, sleeve_s0, Lmic + 3.0).cut(cyl_local(fMic, 0, 0, m['sleeve_id'] / 2, sleeve_s0 - 1, Lmic + 4))
RBm = board_R(); Bf_n = -RBm[:, 2]; Bf_p = b2w(0, 0, 0)
sleeve = sleeve.common(halfspace(-Bf_n, float(Bf_n @ Bf_p) + 0.02))      # 只留 bz ≤ −0.02：端面与 B 面平行、留 0.02（实物多 0.4 压缩量）
log('麦克风声道', '棱线点', np.round(p_crease, 2), '板孔', np.round(p_hole, 2), '长', round(Lmic, 2), '硅胶套长', round(Lmic - sleeve_s0, 2), '+压缩', m['squeeze'])

# ================================================================== 电池托（602030 占位，未定型号）
f_bat = Frame(b2w(12.0, 37.0, -2.0), -BXw, BYw, -BZw)      # s=0 电池背面（朝板），s>0 朝前；电池 s∈[0,6]
battery = box_local(f_bat, -10.0, 10.0, -15.0, 15.0, 0.0, 6.0)
bat_foam = box_local(f_bat, -8.0, 8.0, -12.0, 12.0, 6.0, 7.0)
guides = fuse_all([box_local(f_bat, sg * 10.3 - (1.0 if sg < 0 else 0), sg * 10.3 + (1.0 if sg > 0 else 0), -12.0, 12.0, 3.0, 40.0) for sg in (-1, 1)]
                  + [box_local(f_bat, -8.0, 4.0, 15.3, 16.3, 3.0, 40.0), box_local(f_bat, -8.0, 8.0, -16.3, -15.3, 3.0, 40.0)]
                  + [box_local(f_bat, cu - 1.5, cu + 1.5, cw - 1.5, cw + 1.5, 7.0, 40.0) for cu in (-7.0, 7.0) for cw in (-12.5, 12.5)])
tub = tub.fuse(guides.common(off(W - 0.3)))

# ================================================================== PCB（源 STEP 刚体摆放；BT=1.6 时 A 面件整体外移 0.4，板体按 1.6 厚）
src = Part.read(str(PCB_STEP))
pcb_parts = []
Mb = board_matrix()
for i, s in enumerate(src.Solids):
    q = s.copy()
    bb = q.BoundBox
    if i == 0:
        if abs(BT - 1.2) > 1e-6:
            q = q.transformGeometry(App.Matrix(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, BT / 1.2, 0, 0, 0, 0, 1))
    elif bb.ZMin > 0.6:
        q.translate(V(0, 0, BT - 1.2))
    q.transformShape(Mb)
    pcb_parts.append(q)
pcb = Part.makeCompound(pcb_parts)
log('PCB 实体', len(pcb_parts), f'{time.time() - t0:.1f}s')

# ================================================================== 紧固件（M2 小盘头 Ø3.5×1.3，按名义建模，牙按光杆 Ø2.0）
def screw(fr, cu, cw, s_head_face, length, head_dir):
    """head_dir=+1：螺钉头在 s 增大的一侧。"""
    if head_dir > 0:
        head = cyl_local(fr, cu, cw, 1.75, s_head_face, s_head_face + 1.3)
        shank = cyl_local(fr, cu, cw, 1.0, s_head_face - length, s_head_face)
    else:
        head = cyl_local(fr, cu, cw, 1.75, s_head_face - 1.3, s_head_face)
        shank = cyl_local(fr, cu, cw, 1.0, s_head_face, s_head_face + length)
    return head.fuse(shank)


screws = {}
for i, (cu, cw) in enumerate(front_screws):
    screws[f'M2x5_键座前_{i + 1}'] = screw(fR, cu, cw, EAR_B, 5.0, -1)
for i, (cu, cw) in enumerate(back_screws):
    screws[f'M2x5_键座后_{i + 1}'] = screw(fS, cu, cw, EAR_B, 5.0, -1)
for i, (hx, hy) in enumerate(HOLES):
    fr = Frame(b2w(hx, hy, 0.0), BXw, BYw, BZw)
    screws[f'M2x6_PCB_{i + 1}'] = screw(fr, 0, 0, 0.0, 6.0, -1)
fr_b = Frame(np.array([SCR[0], SCR[1], 0.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0]))
screws['M2x6_底锁'] = screw(fr_b, 0, 0, 1.5, 6.0, -1)

# ================================================================== 汇总、保存
tub = single_solid(tub, '前壳'); lid = single_solid(lid, '后盖')
PARTS = {
    'ZHDM_E1A_001_前壳': (tub, 'print', (0.24, 0.25, 0.28)),
    'ZHDM_E1A_002_后盖': (lid, 'print', (0.12, 0.12, 0.13)),
    'ZHDM_E1A_010_键帽L': (caps['L'], 'print', (0.47, 0.49, 0.52)),
    'ZHDM_E1A_011_键帽R': (caps['R'], 'print', (0.47, 0.49, 0.52)),
    'ZHDM_E1A_012_键帽V': (caps['V'], 'print', (0.16, 0.16, 0.17)),
    'ZHDM_E1A_013_键帽S': (caps['S'], 'print', (0.16, 0.16, 0.17)),
    'ZHDM_E1A_020_前键座': (seat_f, 'print', (0.85, 0.55, 0.2)),
    'ZHDM_E1A_021_后键座': (seat_b, 'print', (0.85, 0.55, 0.2)),
}
BUY = {
    'SW_L_SKHLAJA010': switches['L'], 'SW_R_SKHLAJA010': switches['R'], 'SW_V_SKHLAJA010': switches['V'], 'SW_S_SKHLAJA010': switches['S'],
    '扬声器1510': speaker, '扬声器泡棉': foam_spk, '马达LD0832AA': motor, '马达胶垫': motor_tape,
    '电池602030占位': battery, '电池泡棉': bat_foam, '麦克风硅胶套': sleeve,
}
BUY.update(screws)
for k, (s, kind, col) in PARTS.items():
    assert s.isValid(), k
log('零件有效', {k: round(s.Volume, 1) for k, (s, _, _) in PARTS.items()})

OUTD = OUT / TAG; (OUTD / 'step').mkdir(parents=True, exist_ok=True); (OUTD / 'stl').mkdir(exist_ok=True)
doc = App.newDocument(f'ZHDM_E1A_MD_R1_{TAG.replace(".", "_")}')


def add(name, shape, group, col):
    o = doc.addObject('Part::Feature', name.replace('-', '_')); o.Label = name; o.Shape = shape
    o.addProperty('App::PropertyString', 'Role'); o.Role = group
    o.addProperty('App::PropertyColor', 'MDColor'); o.MDColor = col
    return o


grp = {g: doc.addObject('App::DocumentObjectGroup', g) for g in ('自制件', '外购件', 'PCB_源件', '基准')}
for k, (s, kind, col) in PARTS.items():
    grp['自制件'].addObject(add(k, s, 'print', col))
for k, s in BUY.items():
    grp['外购件'].addObject(add(k, s, 'buy', (0.6, 0.6, 0.62)))
grp['PCB_源件'].addObject(add('PCB_E24R7', pcb, 'pcb', (0.1, 0.4, 0.25)))
grp['基准'].addObject(add('外形_ID', OUTER, 'ref', (0.5, 0.5, 0.5)))
doc.recompute()
fc = OUTD / f'ZHDM_E1A_MD_R1_{TAG}.FCStd'
doc.saveAs(str(fc))

for k, (s, kind, col) in PARTS.items():
    s.exportStep(str(OUTD / 'step' / f'{k}.step'))
    MeshPart.meshFromShape(Shape=s, LinearDeflection=0.03, AngularDeflection=0.25, Relative=False).write(str(OUTD / 'stl' / f'{k}.stl'))
Part.makeCompound([s for s, _, _ in PARTS.values()] + list(BUY.values()) + [pcb]).exportStep(str(OUTD / 'step' / 'ZHDM_E1A_总装.step'))

meta = dict(
    generated=time.strftime('%Y-%m-%d %H:%M'), BT=BT, params=P, stack=STACK,
    parting=dict(n=NP.tolist(), d=DP), top_cut=dict(m=MT.tolist(), d=DT),
    frames={k: fr.dict() for k, fr in (('L', fL), ('R', fR), ('V', fV), ('S', fS), ('motor', fM), ('mic', fMic), ('usb', f_usb), ('speaker', f_spk), ('battery', f_bat))},
    front_screws=front_screws, back_screws=back_screws, bottom_screw=SCR.tolist(), pcb_bosses=pcb_boss_info, snaps=snap_info,
    insert_dir=(-BZw).tolist(), board_axes=dict(bx=BXw.tolist(), by=BYw.tolist(), bz=BZw.tolist()),
    mic=dict(crease=p_crease.tolist(), hole=p_hole.tolist(), length=Lmic, sleeve_len=Lmic - sleeve_s0),
    pcb_step=dict(path=str(PCB_STEP), sha256=hashlib.sha256(open(PCB_STEP, 'rb').read()).hexdigest()),
    parts={k: dict(kind=kind, volume=round(s.Volume, 2), valid=s.isValid()) for k, (s, kind, _) in PARTS.items()},
    buy=list(BUY), fcstd=str(fc), log=LOG,
)
(OUTD / 'build_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1, default=float))
log('保存', fc.name, f'{time.time() - t0:.1f}s')
