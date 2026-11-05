#! python3
# -*- coding: utf-8 -*-
# T1 / T4 主板托架 —— Rhino 8 RhinoCommon 脚本
# 用法：rhinocode script <ASCII 路径>/tray.py（rhinocode 不接受含空格/中文的路径，需经 ASCII 软链接或拷贝运行）
# 参数：下列默认值会被同目录 tray_params.json 覆盖；T4 只改该 JSON 后重跑本脚本。
import os, json, math, traceback, datetime

ROOT = "/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261105-建模AI评测/runs/rhino"

# ---------------- 命名参数（默认值 = T1） ----------------
P = dict(
    clearance=0.3,      # 板框到内墙间隙
    wall=1.6,           # 侧墙厚
    floor=1.6,          # 底板厚
    gap=4.0,            # 板底到底板顶面距离
    pcb_t=1.2,          # 板厚
    stud_od=4.4,        # 螺柱外径
    stud_hole_d=1.6,    # 螺柱盲孔径
    stud_hole_bottom=-5.0,  # 盲孔底 Z
    usb_x0=7.0, usb_x1=17.0,  # USB 开口 X 范围
    mount_d=2.2,        # 主板安装孔径（仅用于干涉检查）
    out="T1_tray.step",
    variant="T1",
)
OUTLINE = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]   # 冻结板框（DXF 坐标）
HOLES = [(5, 14.5), (19, 14.5), (12, 72.5)]                               # 安装孔圆心

with open(os.path.join(ROOT, "tray_params.json"), encoding="utf-8") as fp:
    P.update(json.load(fp))

LOG = os.path.join(ROOT, "logs", "tray_%s.log" % P["variant"])
_lines = []
def log(s):
    _lines.append(str(s))
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(_lines) + "\n")

def offset_poly(pts, d):
    """多边形向外偏移 d，尖角（相邻偏移边直线延长求交）。"""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2.0
    s = 1.0 if area > 0 else -1.0     # 逆时针时外法向为 (dy,-dx)
    lines = []
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy)
        nx, ny = s * dy / L, -s * dx / L
        lines.append(((p[0] + nx * d, p[1] + ny * d), (dx, dy)))
    res = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        res.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return res

def main():
    import Rhino
    import Rhino.Geometry as rg
    doc = Rhino.RhinoDoc.ActiveDoc
    tol = doc.ModelAbsoluteTolerance
    log("开始 %s  参数 %s" % (datetime.datetime.now().isoformat(), json.dumps(P, ensure_ascii=False)))
    # 清空文档
    for o in list(doc.Objects):
        doc.Objects.Delete(o, True)

    def prism(pts, z0, z1):
        crv = rg.Polyline([rg.Point3d(x, y, z0) for x, y in pts] + [rg.Point3d(pts[0][0], pts[0][1], z0)]).ToNurbsCurve()
        b = rg.Surface.CreateExtrusion(crv, rg.Vector3d(0, 0, z1 - z0)).ToBrep().CapPlanarHoles(tol)
        if b.GetVolume() < 0: b.Flip()
        return b

    def cyl(x, y, r, z0, z1):
        return rg.Cylinder(rg.Circle(rg.Plane(rg.Point3d(x, y, z0), rg.Vector3d.ZAxis), r), z1 - z0).ToBrep(True, True)

    def box(x0, x1, y0, y1, z0, z1):
        return rg.Box(rg.Plane.WorldXY, rg.Interval(x0, x1), rg.Interval(y0, y1), rg.Interval(z0, z1)).ToBrep()

    def one(lst, what):
        if not lst or len(lst) != 1:
            raise RuntimeError("%s 结果数量异常: %s" % (what, None if lst is None else len(lst)))
        return lst[0]

    c, w, fl, g, t = P["clearance"], P["wall"], P["floor"], P["gap"], P["pcb_t"]
    inner = offset_poly(OUTLINE, c)
    outer = offset_poly(OUTLINE, c + w)
    log("内轮廓 %s" % [(round(x, 4), round(y, 4)) for x, y in inner])
    log("外轮廓 %s" % [(round(x, 4), round(y, 4)) for x, y in outer])
    zb = -(g + fl)
    body = prism(outer, zb, t)                      # 外轮廓实心块（底板+墙）
    cavity = prism(inner, -g, t + 1.0)              # 掏空墙内，留出底板
    body = one(rg.Brep.CreateBooleanDifference(body, cavity, tol), "掏腔")
    studs = [cyl(x, y, P["stud_od"] / 2, -g - 0.5, 0.0) for x, y in HOLES]   # 下端埋入底板 0.5 保证融合
    body = one(rg.Brep.CreateBooleanUnion([body] + studs, tol), "螺柱合并")
    # USB 开口：X 7…17，Z -gap…+1.2，Y 方向贯穿 −Y 侧墙（两侧各超出）
    ymin_out = min(p[1] for p in outer)
    usb = box(P["usb_x0"], P["usb_x1"], ymin_out - 1.0, -c + 0.5, -g, t + 1.0)
    body = one(rg.Brep.CreateBooleanDifference(body, usb, tol), "USB 开口")
    holes = [cyl(x, y, P["stud_hole_d"] / 2, P["stud_hole_bottom"], 1.0) for x, y in HOLES]
    for i, h in enumerate(holes):
        body = one(rg.Brep.CreateBooleanDifference(body, h, tol), "盲孔%d" % i)

    # ---------- 自检 ----------
    bb = body.GetBoundingBox(True)
    log("IsSolid=%s IsValid=%s 体积=%.4f 面数=%d" % (body.IsSolid, body.IsValid, body.GetVolume(), body.Faces.Count))
    log("包围盒 min=(%.4f,%.4f,%.4f) max=(%.4f,%.4f,%.4f)" % (bb.Min.X, bb.Min.Y, bb.Min.Z, bb.Max.X, bb.Max.Y, bb.Max.Z))
    pcb = prism(OUTLINE, 0.0, t)
    for x, y in HOLES:
        pcb = one(rg.Brep.CreateBooleanDifference(pcb, cyl(x, y, P["mount_d"] / 2, -1, t + 1), tol), "PCB 孔")
    inter = rg.Brep.CreateBooleanIntersection(pcb, body, tol)
    iv = sum(b.GetVolume() for b in inter) if inter else 0.0
    log("与主板相交: 结果数=%s 体积=%.6f" % (None if inter is None else len(inter), iv))

    # ---------- 导出 ----------
    gid = doc.Objects.AddBrep(body)
    doc.Objects.UnselectAll()
    doc.Objects.Select(gid)
    out = os.path.join(ROOT, P["out"])
    if os.path.exists(out): os.remove(out)
    ok = Rhino.RhinoApp.RunScript('_-Export "%s" _Enter _Enter' % out, False)
    doc.Views.Redraw()
    size = os.path.getsize(out) if os.path.exists(out) else -1
    log("导出 %s ret=%s size=%d" % (out, ok, size))
    log("完成 OK" if size > 0 else "完成 但导出失败")

try:
    main()
except Exception:
    log("异常:\n" + traceback.format_exc())
