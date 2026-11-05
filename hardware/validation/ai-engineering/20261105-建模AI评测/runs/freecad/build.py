# -*- coding: utf-8 -*-
"""
建模 AI 评测考题 v1 —— FreeCAD 1.1.3 无界面 Python 实现（单一源文件）

用法（先 cd /private/tmp）：
  /Applications/FreeCAD.app/Contents/Resources/bin/python build.py T1
  /Applications/FreeCAD.app/Contents/Resources/bin/python build.py T2
  /Applications/FreeCAD.app/Contents/Resources/bin/python build.py T3
  # T4 = 同一脚本改参数重跑：
  /Applications/FreeCAD.app/Contents/Resources/bin/python build.py T1 --clearance 0.5 --wall 2.0 --out T4_tray.step
  /Applications/FreeCAD.app/Contents/Resources/bin/python build.py T3 --wall 1.6 --prefix T4
"""
import sys
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import os
import shutil
import argparse
import FreeCAD
import Part
from FreeCAD import Vector as V

# ========================= 参数块（所有关键尺寸） =========================
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
TMP_DIR = '/private/tmp/freecad_eval_out'   # 先导出到 ASCII 路径再拷贝，规避 iCloud/中文路径问题

# --- 冻结主板（DXF 坐标，不得修改） ---
PCB_OUTLINE = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]
PCB_T = 1.2
PCB_HOLES = [(5, 14.5), (19, 14.5), (12, 72.5)]
PCB_HOLE_D = 2.2

# --- T1 主板托架 ---
T1 = dict(
    clearance=0.3,     # 板框外偏移
    wall=1.6,          # 侧墙厚
    floor=1.6,         # 底板厚
    gap=4.0,           # 板底到底板顶面的间隙
    boss_d=4.4,        # 螺柱外径
    boss_hole_d=1.6,   # 螺柱盲孔直径
    boss_hole_bottom=-5.0,  # 盲孔底 Z
    usb_x0=7.0, usb_x1=17.0,  # USB 开口 X 范围
)

# --- T2 键帽 ---
T2 = dict(
    R=40.0, t=0.9, L=22.0, W=15.0,
    post_d=2.0, post_len=3.5, fillet=0.3,
    leg_x=9.0, leg_sx=1.0, leg_sy=2.0, leg_bottom=-2.5,
    hook_dx=0.4, hook_sy=2.0, hook_dz=0.6,
)

# --- T3 收腰外壳 ---
T3 = dict(
    wall=2.0, usb_w=10.0, usb_h=4.0,
    # (Y, 宽X, 深Z)
    sections=[(0, 46, 40), (30, 50, 44), (74, 30.8, 25.3), (100, 48, 42), (116, 40, 30)],
    # DXF→装配变换（按考题 T3 第 5 条：板底 Z=-0.6）
    pcb_dx=-12.0, pcb_dy=2.5, pcb_bottom_z=-0.6,
)

# 放样 B 样条最高阶数。FreeCAD 默认 5 阶时截面间过冲明显（最宽处 X=±29.4，而最宽截面仅 ±25），
# 并在 Y≈64.6 处把内腔收窄到压住主板棱边（wall=2.0 时干涉约 0.005 mm^3）；3 阶仍是光滑、
# 非直纹、精确穿过 5 个截面的放样，过冲降到 ±27.0，主板干涉为 0。
LOFT_MAX_DEGREE = 3

VOL_TOL = 1e-6  # 干涉体积判零阈值 mm^3


# ========================= 公共工具 =========================
def log(*a):
    print('[build]', *a)
    sys.stdout.flush()


def export_step(shape, name):
    """导出 STEP：先写 /private/tmp，再拷贝到输出目录。"""
    os.makedirs(TMP_DIR, exist_ok=True)
    tmp = os.path.join(TMP_DIR, name)
    shape.exportStep(tmp)
    dst = os.path.join(OUT_DIR, name)
    shutil.copyfile(tmp, dst)
    # 回读校验
    chk = Part.Shape()
    chk.read(tmp)
    log('导出', name, '回读实体数', len(chk.Solids), '体积 %.4f' % chk.Volume)
    return dst


def report(shape, label):
    bb = shape.optimalBoundingBox()  # 默认 BoundBox 对 B 样条/倒圆面偏松
    log('%s: valid=%s solids=%d vol=%.4f bbox=(%.3f,%.3f,%.3f)-(%.3f,%.3f,%.3f)' % (
        label, shape.isValid(), len(shape.Solids), shape.Volume,
        bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax))


def poly_face(pts, z=0.0):
    vs = [V(x, y, z) for x, y in pts]
    w = Part.makePolygon(vs + [vs[0]])
    return Part.Face(w)


def offset_poly(pts, d):
    """多边形尖角外偏移（直线延长求交，不倒圆）。按法线平移每条边后求相邻边交点。"""
    n = len(pts)
    # 判断方向（面积正 = 逆时针）
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2.0
    sgn = 1.0 if area > 0 else -1.0
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        ln = (dx * dx + dy * dy) ** 0.5
        # 逆时针时外法线为 (dy, -dx)
        nx, ny = sgn * dy / ln, -sgn * dx / ln
        lines.append(((x0 + nx * d, y0 + ny * d), (dx, dy)))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        s = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * s, p1[1] + d1[1] * s))
    return out


def pcb_solid(dx=0.0, dy=0.0, z0=0.0):
    """冻结主板实体（含 3 个安装孔），可平移。"""
    pts = [(x + dx, y + dy) for x, y in PCB_OUTLINE]
    s = poly_face(pts, z0).extrude(V(0, 0, PCB_T))
    for hx, hy in PCB_HOLES:
        s = s.cut(Part.makeCylinder(PCB_HOLE_D / 2, PCB_T + 2, V(hx + dx, hy + dy, z0 - 1)))
    return s


def interference(a, b):
    c = a.common(b)
    return c.Volume if c.Solids else 0.0


# ========================= T1 主板托架 =========================
def build_t1(p):
    c, w, fl, gap = p['clearance'], p['wall'], p['floor'], p['gap']
    z_bot = -(gap + fl)
    inner = offset_poly(PCB_OUTLINE, c)
    outer = offset_poly(PCB_OUTLINE, c + w)
    log('内轮廓', [(round(x, 4), round(y, 4)) for x, y in inner])
    log('外轮廓', [(round(x, 4), round(y, 4)) for x, y in outer])
    h_wall = PCB_T - z_bot
    # 侧墙：外轮廓棱柱减内轮廓棱柱
    wall = poly_face(outer, z_bot).extrude(V(0, 0, h_wall)).cut(
        poly_face(inner, z_bot - 1).extrude(V(0, 0, h_wall + 2)))
    # 底板
    floor = poly_face(outer, z_bot).extrude(V(0, 0, fl))
    body = wall.fuse(floor)
    # 螺柱（Z -gap → 0）
    for hx, hy in PCB_HOLES:
        body = body.fuse(Part.makeCylinder(p['boss_d'] / 2, gap, V(hx, hy, -gap)))
    # 盲孔 Z 0 → -5
    hd = -p['boss_hole_bottom']
    for hx, hy in PCB_HOLES:
        body = body.cut(Part.makeCylinder(p['boss_hole_d'] / 2, hd + 1, V(hx, hy, p['boss_hole_bottom'])))
    # USB 开口：X 7..17，Z -gap..+1.2，Y 方向贯穿 −Y 墙（只覆盖到板框底边以内，不会碰其他结构）
    ymin = min(y for _, y in outer) - 1.0
    usb = Part.makeBox(p['usb_x1'] - p['usb_x0'], 1.0 - ymin, PCB_T + gap + 1.0,
                       V(p['usb_x0'], ymin, -gap))
    body = body.cut(usb)
    body = body.removeSplitter()
    sol = body.Solids
    shape = sol[0] if len(sol) == 1 else body
    report(shape, 'T1 托架')
    log('与主板干涉体积 = %.6g' % interference(shape, pcb_solid()))
    return shape


# ========================= T2 键帽 =========================
def build_t2(p):
    R, t, L, W = p['R'], p['t'], p['L'], p['W']
    ax_z = -(R - t)
    # 帽体：在 XZ 平面画截面（外圆弧 R、内圆弧 R-t，圆心 (0, -(R-t))，左右以 X=±L/2 竖线封闭），
    # 沿 Y 拉伸 W。等价于两同轴圆柱之差被 |X|≤L/2、|Y|≤W/2 裁切，
    # 但顶面为单一圆柱面、无接缝线（直接用 makeCylinder 求差时接缝会把顶面劈成两块）。
    import math
    hx = L / 2
    zo = math.sqrt(R ** 2 - hx ** 2) + ax_z
    zi = math.sqrt((R - t) ** 2 - hx ** 2) + ax_z
    y0 = -W / 2
    arc_o = Part.Arc(V(-hx, y0, zo), V(0, y0, t), V(hx, y0, zo)).toShape()
    arc_i = Part.Arc(V(hx, y0, zi), V(0, y0, 0), V(-hx, y0, zi)).toShape()
    l_r = Part.makeLine(V(hx, y0, zo), V(hx, y0, zi))
    l_l = Part.makeLine(V(-hx, y0, zi), V(-hx, y0, zo))
    prof = Part.Face(Part.Wire([arc_o, l_r, arc_i, l_l]))
    cap = prof.extrude(V(0, W, 0))
    # 倒圆：顶面（半径 R 的圆柱面）与 4 个侧面的交线
    tops = [f for f in cap.Faces if f.Surface.__class__.__name__ == 'Cylinder' and abs(f.Surface.Radius - R) < 1e-6]
    log('顶面数', len(tops))
    top = tops[0]
    edges = top.Edges
    log('顶面边数', len(edges))
    cap = cap.makeFillet(p['fillet'], edges)
    # 中心顶柱：从底面以上 0.3 处（嵌入壳体）向下到 -post_len
    post_top = 0.3
    post = Part.makeCylinder(p['post_d'] / 2, post_top + p['post_len'], V(0, 0, -p['post_len']))
    body = cap.fuse(post)
    # 卡扣腿 + 钩
    for s in (1, -1):
        xc = s * p['leg_x']
        x0 = xc - p['leg_sx'] / 2
        leg_top = -0.6   # 落在该 X 范围内帽体顶/底面之间（底面约 -0.94…-1.17，顶面约 -0.01…-0.24）
        leg = Part.makeBox(p['leg_sx'], p['leg_sy'], leg_top - p['leg_bottom'],
                           V(x0, -p['leg_sy'] / 2, p['leg_bottom']))
        hx0 = xc + s * p['leg_sx'] / 2 if s > 0 else xc - p['leg_sx'] / 2 - p['hook_dx']
        hook = Part.makeBox(p['hook_dx'], p['hook_sy'], p['hook_dz'],
                            V(hx0, -p['hook_sy'] / 2, p['leg_bottom']))
        body = body.fuse(leg).fuse(hook)
    body = body.removeSplitter()
    shape = body.Solids[0] if len(body.Solids) == 1 else body
    report(shape, 'T2 键帽')
    return shape


# ========================= T3 收腰外壳 =========================
def ellipse_wire(y, wx, dz):
    a, b = wx / 2.0, dz / 2.0
    # Part.Ellipse(S1 长轴端点, S2 短轴端点, 中心)，截面位于 XZ 平面
    if a >= b:
        e = Part.Ellipse(V(a, y, 0), V(0, y, b), V(0, y, 0))
    else:
        e = Part.Ellipse(V(0, y, b), V(a, y, 0), V(0, y, 0))
    return Part.Wire([e.toShape()])


def loft(secs):
    wires = [ellipse_wire(*s) for s in secs]
    return Part.makeLoft(wires, True, False, False, LOFT_MAX_DEGREE)  # solid=True, ruled=False（光滑）, closed=False, maxDegree


def build_t3(p):
    w = p['wall']
    secs = p['sections']
    outer = loft(secs)
    inner_secs = []
    for i, (y, wx, dz) in enumerate(secs):
        if i == 0:
            y = y + w
        elif i == len(secs) - 1:
            y = y - w
        inner_secs.append((y, wx - 2 * w, dz - 2 * w))
    inner = loft(inner_secs)
    report(outer, '外实体')
    report(inner, '内腔')
    shell = outer.cut(inner)
    # USB 口：中心 (X0,Z0)，沿 Y 贯穿底壁
    usb = Part.makeBox(p['usb_w'], w + 2, p['usb_h'], V(-p['usb_w'] / 2, -1, -p['usb_h'] / 2))
    shell = shell.cut(usb)
    report(shell, '整壳')
    big = 500
    front = shell.common(Part.makeBox(big, big, big, V(-big / 2, -big / 2, 0))).removeSplitter()
    back = shell.common(Part.makeBox(big, big, big, V(-big / 2, -big / 2, -big))).removeSplitter()
    report(front, 'T3 前壳')
    report(back, 'T3 后壳')
    pcb = pcb_solid(p['pcb_dx'], p['pcb_dy'], p['pcb_bottom_z'])
    log('主板与前壳干涉 = %.6g, 与后壳干涉 = %.6g' % (interference(front, pcb), interference(back, pcb)))
    f = front.Solids[0] if len(front.Solids) == 1 else front
    b = back.Solids[0] if len(back.Solids) == 1 else back
    return f, b


# ========================= 入口 =========================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('task', choices=['T1', 'T2', 'T3'])
    ap.add_argument('--clearance', type=float)
    ap.add_argument('--wall', type=float)
    ap.add_argument('--floor', type=float)
    ap.add_argument('--gap', type=float)
    ap.add_argument('--out', help='T1/T2 输出文件名')
    ap.add_argument('--prefix', default=None, help='T3 输出前缀，默认 T3')
    a = ap.parse_args()
    log('FreeCAD', '.'.join(FreeCAD.Version()[:3]))
    if a.task == 'T1':
        p = dict(T1)
        for k in ('clearance', 'wall', 'floor', 'gap'):
            if getattr(a, k) is not None:
                p[k] = getattr(a, k)
        log('参数', p)
        export_step(build_t1(p), a.out or 'T1_tray.step')
    elif a.task == 'T2':
        export_step(build_t2(dict(T2)), a.out or 'T2_keycap.step')
    else:
        p = dict(T3)
        if a.wall is not None:
            p['wall'] = a.wall
        log('参数 wall=%s usb=%sx%s' % (p['wall'], p['usb_w'], p['usb_h']))
        f, b = build_t3(p)
        pre = a.prefix or 'T3'
        export_step(f, pre + '_front.step')
        export_step(b, pre + '_back.step')


if __name__ == '__main__':
    main()
