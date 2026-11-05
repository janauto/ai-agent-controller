#! python3
# -*- coding: utf-8 -*-
# T3 / T4 收腰外壳 —— Rhino 8 RhinoCommon 脚本
# 用法：rhinocode script <ASCII 路径>/shell.py；参数默认值被同目录 shell_params.json 覆盖，T4 只改该 JSON 后重跑。
import os, json, traceback, datetime

ROOT = "/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261105-建模AI评测/runs/rhino"

# ---------------- 命名参数（默认值 = T3） ----------------
P = dict(
    wall=2.0,        # 壁厚（内腔截面宽、深各减 2*wall；两端截面内移 wall）
    usb_w=10.0,      # USB 口 X 宽
    usb_h=4.0,       # USB 口 Z 高
    # 外形截面表：(Y, 宽=X 全长, 深=Z 全长)
    sections=[[0, 46, 40], [30, 50, 44], [74, 30.8, 25.3], [100, 48, 42], [116, 40, 30]],
    # 装板检查：DXF→装配变换（按考题 T3 第 5 条）
    pcb_dx=-12.0, pcb_dy=2.5, pcb_bottom_z=-0.6, pcb_t=1.2,
    out_front="T3_front.step", out_back="T3_back.step",
    variant="T3",
)
OUTLINE = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]
HOLES = [(5, 14.5), (19, 14.5), (12, 72.5)]

with open(os.path.join(ROOT, "shell_params.json"), encoding="utf-8") as fp:
    P.update(json.load(fp))

LOG = os.path.join(ROOT, "logs", "shell_%s.log" % P["variant"])
_lines = []
def log(s):
    _lines.append(str(s))
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(_lines) + "\n")

def main():
    import Rhino
    import Rhino.Geometry as rg
    doc = Rhino.RhinoDoc.ActiveDoc
    tol = doc.ModelAbsoluteTolerance
    log("开始 %s  参数 %s" % (datetime.datetime.now().isoformat(), json.dumps(P, ensure_ascii=False)))
    for o in list(doc.Objects):
        doc.Objects.Delete(o, True)

    def one(lst, what):
        if not lst or len(lst) != 1:
            raise RuntimeError("%s 结果数量异常: %s" % (what, None if lst is None else len(lst)))
        return lst[0]

    def ellipse(y, wid, dep):
        # XZ 平面内椭圆，平面 X 轴=+X、Y 轴=-Z，法向 = +Y；起点都在 +X 方向，保证放样接缝对齐
        pl = rg.Plane(rg.Point3d(0, y, 0), rg.Vector3d.XAxis, -rg.Vector3d.ZAxis)
        return rg.Ellipse(pl, wid / 2.0, dep / 2.0).ToNurbsCurve()

    def loft_solid(secs, what):
        crvs = [ellipse(*s) for s in secs]
        b = one(rg.Brep.CreateFromLoft(crvs, rg.Point3d.Unset, rg.Point3d.Unset, rg.LoftType.Normal, False), what + " 放样")
        b = b.CapPlanarHoles(tol)
        if b is None or not b.IsSolid: raise RuntimeError(what + " 封口失败")
        if b.GetVolume() < 0: b.Flip()
        return b

    def box(x0, x1, y0, y1, z0, z1):
        return rg.Box(rg.Plane.WorldXY, rg.Interval(x0, x1), rg.Interval(y0, y1), rg.Interval(z0, z1)).ToBrep()

    w = P["wall"]
    secs = P["sections"]
    outer = loft_solid(secs, "外形")
    ylo, yhi = secs[0][0], secs[-1][0]
    inner_secs = []
    for y, wid, dep in secs:
        yy = ylo + w if y == ylo else (yhi - w if y == yhi else y)
        inner_secs.append((yy, wid - 2 * w, dep - 2 * w))
    log("内腔截面 %s" % inner_secs)
    inner = loft_solid(inner_secs, "内腔")
    log("外实体体积=%.3f 内腔体积=%.3f" % (outer.GetVolume(), inner.GetVolume()))
    # USB 口：X 宽 usb_w、Z 高 usb_h，中心 (0,0)，沿 Y 贯穿底壁（两侧各超出 1）
    usb = box(-P["usb_w"] / 2, P["usb_w"] / 2, ylo - 1.0, ylo + w + 1.0, -P["usb_h"] / 2, P["usb_h"] / 2)
    # 注意：内腔完全包在外实体里、两者表面不相交时，Rhino 的 BooleanDifference 直接返回空。
    # 所以先把内腔与 USB 口工具体合并（工具体会穿出外表面），再一次性从外实体减去。
    tool = one(rg.Brep.CreateBooleanUnion([inner, usb], tol), "内腔+USB 工具体")
    body = one(rg.Brep.CreateBooleanDifference(outer, tool, tol), "抽壳+USB 口")
    log("壳体 IsSolid=%s 体积=%.3f" % (body.IsSolid, body.GetVolume()))

    # 分壳：Z=0 平面，用两个大盒求交
    big = 200.0
    front = one(rg.Brep.CreateBooleanIntersection(body, box(-big, big, -big, big, 0, big), tol), "前壳")
    back = one(rg.Brep.CreateBooleanIntersection(body, box(-big, big, -big, big, -big, 0), tol), "后壳")

    # 装板检查：主板（含 3 安装孔）按 X-12、Y+2.5、板底 Z=-0.6 放入
    zb = P["pcb_bottom_z"]
    pts = [rg.Point3d(x + P["pcb_dx"], y + P["pcb_dy"], zb) for x, y in OUTLINE]
    crv = rg.Polyline(pts + [pts[0]]).ToNurbsCurve()
    pcb = rg.Surface.CreateExtrusion(crv, rg.Vector3d(0, 0, P["pcb_t"])).ToBrep().CapPlanarHoles(tol)
    if pcb.GetVolume() < 0: pcb.Flip()
    for x, y in HOLES:
        c = rg.Cylinder(rg.Circle(rg.Plane(rg.Point3d(x + P["pcb_dx"], y + P["pcb_dy"], zb - 1), rg.Vector3d.ZAxis), 1.1), P["pcb_t"] + 2).ToBrep(True, True)
        pcb = one(rg.Brep.CreateBooleanDifference(pcb, c, tol), "PCB 孔")

    results = {}
    for name, part, out in (("front", front, P["out_front"]), ("back", back, P["out_back"])):
        bb = part.GetBoundingBox(True)
        inter = rg.Brep.CreateBooleanIntersection(pcb, part, tol)
        iv = sum(b.GetVolume() for b in inter) if inter else 0.0
        log("%s IsSolid=%s IsValid=%s 体积=%.3f 面数=%d 包围盒 min=(%.3f,%.3f,%.3f) max=(%.3f,%.3f,%.3f) 与主板相交 数=%s 体积=%.6f" % (
            name, part.IsSolid, part.IsValid, part.GetVolume(), part.Faces.Count,
            bb.Min.X, bb.Min.Y, bb.Min.Z, bb.Max.X, bb.Max.Y, bb.Max.Z, None if inter is None else len(inter), iv))
        # 额外：最小间隙（主板到壳体内表面）
        gid = doc.Objects.AddBrep(part)
        doc.Objects.UnselectAll(); doc.Objects.Select(gid)
        fp = os.path.join(ROOT, out)
        if os.path.exists(fp): os.remove(fp)
        ok = Rhino.RhinoApp.RunScript('_-Export "%s" _Enter _Enter' % fp, False)
        size = os.path.getsize(fp) if os.path.exists(fp) else -1
        log("导出 %s ret=%s size=%d" % (fp, ok, size))
        doc.Objects.UnselectAll()
        results[name] = size
    doc.Views.Redraw()
    log("完成 OK" if all(v > 0 for v in results.values()) else "完成 但导出失败")

try:
    main()
except Exception:
    log("异常:\n" + traceback.format_exc())
