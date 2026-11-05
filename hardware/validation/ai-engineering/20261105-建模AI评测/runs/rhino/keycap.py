#! python3
# -*- coding: utf-8 -*-
# T2 语音背键键帽 —— Rhino 8 RhinoCommon 脚本（独立零件坐标，键帽中心在原点）
# 用法：rhinocode script <ASCII 路径>/keycap.py
import os, json, math, traceback, datetime

ROOT = "/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261105-建模AI评测/runs/rhino"

# ---------------- 命名参数 ----------------
P = dict(
    R=40.0,          # 外圆柱半径
    t=0.9,           # 壳厚（内圆柱半径 R-t）
    L=22.0,          # X 向长度
    W=15.0,          # Y 向宽度
    post_d=2.0,      # 中心顶柱直径
    post_len=3.5,    # 顶柱下端 Z=-post_len
    fillet=0.3,      # 顶面与四侧面交线倒圆
    leg_x=9.0,       # 卡扣腿截面中心 |X|
    leg_sx=1.0,      # 腿截面 X 尺寸
    leg_sy=2.0,      # 腿截面 Y 尺寸
    leg_bottom=-2.5, # 腿底 Z
    hook_out=0.4,    # 钩向外凸出
    hook_h=0.6,      # 钩高（Z -2.5…-1.9）
    out="T2_keycap.step",
)
pj = os.path.join(ROOT, "keycap_params.json")
if os.path.exists(pj):
    with open(pj, encoding="utf-8") as fp:
        P.update(json.load(fp))

LOG = os.path.join(ROOT, "logs", "keycap_T2.log")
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

    R, t, L, W = P["R"], P["t"], P["L"], P["W"]
    zc = -(R - t)                       # 圆柱轴线 Z
    hx = L / 2.0
    zo = zc + math.sqrt(R * R - hx * hx)            # 外圆柱在 X=±L/2 处 Z
    zi = zc + math.sqrt((R - t) ** 2 - hx * hx)     # 内圆柱在 X=±L/2 处 Z
    y0 = -W / 2.0
    P3 = lambda x, z: rg.Point3d(x, y0, z)

    def one(lst, what):
        if not lst or len(lst) != 1:
            raise RuntimeError("%s 结果数量异常: %s" % (what, None if lst is None else len(lst)))
        return lst[0]

    def extrude_y(crv):
        b = rg.Surface.CreateExtrusion(crv, rg.Vector3d(0, W, 0)).ToBrep().CapPlanarHoles(tol)
        if b is None: raise RuntimeError("拉伸封口失败")
        b.Faces.SplitKinkyFaces(tol, True)   # 多段截面拉伸后是一张带折角的面，必须拆成独立面才能选边倒圆
        if b.GetVolume() < 0: b.Flip()
        return b

    # 1. 帽体：XZ 截面（外弧、右侧线、内弧、左侧线）沿 Y 拉伸 W —— 即两同轴圆柱面被 |X|≤L/2、|Y|≤W/2 裁切的薄壳
    segs = [
        rg.ArcCurve(rg.Arc(P3(-hx, zo), P3(0, t), P3(hx, zo))),
        rg.LineCurve(P3(hx, zo), P3(hx, zi)),
        rg.ArcCurve(rg.Arc(P3(hx, zi), P3(0, 0), P3(-hx, zi))),
        rg.LineCurve(P3(-hx, zi), P3(-hx, zo)),
    ]
    prof = one(rg.Curve.JoinCurves(segs, tol), "截面连接")
    shell = extrude_y(prof)
    log("帽体 IsSolid=%s 体积=%.4f 面数=%d" % (shell.IsSolid, shell.GetVolume(), shell.Faces.Count))

    # 4. 倒圆：找到外圆柱面（中点 Z 最高的面），取它与 4 个侧面的公共边
    top_i = max(range(shell.Faces.Count), key=lambda i: shell.Faces[i].PointAt(shell.Faces[i].Domain(0).Mid, shell.Faces[i].Domain(1).Mid).Z)
    edge_ids = list(shell.Faces[top_i].AdjacentEdges())
    log("顶面 face=%d 相邻边=%s" % (top_i, edge_ids))
    fil = rg.Brep.CreateFilletEdges(shell, edge_ids, [P["fillet"]] * len(edge_ids), [P["fillet"]] * len(edge_ids),
                                    rg.BlendType.Fillet, rg.RailType.RollingBall, tol)
    fillet_ok = False
    if fil and len(fil) == 1 and fil[0].IsSolid:
        shell = fil[0]; fillet_ok = True
        log("倒圆成功 面数=%d 体积=%.4f" % (shell.Faces.Count, shell.GetVolume()))
    else:
        log("倒圆失败：返回 %s" % (None if fil is None else [(b.IsSolid) for b in fil]))

    # 2. 中心顶柱：Ø post_d，Z 从 -post_len 到 0.5（上端埋入壳体保证融合，0.5 低于该处外表面）
    post = rg.Cylinder(rg.Circle(rg.Plane(rg.Point3d(0, 0, -P["post_len"]), rg.Vector3d.ZAxis), P["post_d"] / 2),
                       P["post_len"] + 0.5).ToBrep(True, True)

    # 3. 卡扣腿 + 钩：在 XZ 平面画 L 形截面一次拉伸，避免共面布尔；腿上端到 Z=-0.5（埋入壳体）
    def leg(sgn):
        xi = P["leg_x"] - P["leg_sx"] / 2; xo = P["leg_x"] + P["leg_sx"] / 2
        xh = xo + P["hook_out"]; zb = P["leg_bottom"]; zh = zb + P["hook_h"]; ztop = -0.5
        pts = [(xi, ztop), (xi, zb), (xh, zb), (xh, zh), (xo, zh), (xo, ztop), (xi, ztop)]
        yl = -P["leg_sy"] / 2
        pl = rg.Polyline([rg.Point3d(sgn * x, yl, z) for x, z in pts]).ToNurbsCurve()
        b = rg.Surface.CreateExtrusion(pl, rg.Vector3d(0, P["leg_sy"], 0)).ToBrep().CapPlanarHoles(tol)
        b.Faces.SplitKinkyFaces(tol, True)
        if b.GetVolume() < 0: b.Flip()
        return b

    body = one(rg.Brep.CreateBooleanUnion([shell, post, leg(1), leg(-1)], tol), "合并")
    bb = body.GetBoundingBox(True)
    log("IsSolid=%s IsValid=%s 体积=%.4f 面数=%d 倒圆=%s" % (body.IsSolid, body.IsValid, body.GetVolume(), body.Faces.Count, fillet_ok))
    log("包围盒 min=(%.4f,%.4f,%.4f) max=(%.4f,%.4f,%.4f)" % (bb.Min.X, bb.Min.Y, bb.Min.Z, bb.Max.X, bb.Max.Y, bb.Max.Z))

    gid = doc.Objects.AddBrep(body)
    doc.Objects.UnselectAll(); doc.Objects.Select(gid)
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
