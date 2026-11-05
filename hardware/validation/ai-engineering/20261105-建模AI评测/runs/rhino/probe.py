#! python3
# 探针脚本：确认 rhinocode 执行、文档可用、STEP 导出命令可行
import os, traceback, time
OUT = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else None
LOG = "/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261105-建模AI评测/runs/rhino/probe_log.txt"
with open(LOG, "w") as f:
    try:
        import Rhino, scriptcontext as sc
        import Rhino.Geometry as rg
        doc = Rhino.RhinoDoc.ActiveDoc
        f.write("rhino %s\n" % Rhino.RhinoApp.Version)
        f.write("doc %s units %s tol %s\n" % (doc, doc.ModelUnitSystem, doc.ModelAbsoluteTolerance))
        f.write("__file__ %s\n" % OUT)
        b = rg.Box(rg.Plane.WorldXY, rg.Interval(0,1), rg.Interval(0,1), rg.Interval(0,1)).ToBrep()
        gid = doc.Objects.AddBrep(b)
        doc.Objects.UnselectAll(); doc.Objects.Select(gid)
        p = os.path.join(os.path.dirname(LOG), "probe.step")
        ok = Rhino.RhinoApp.RunScript('_-Export "%s" _Enter _Enter' % p, False)
        f.write("export ret %s exists %s size %s\n" % (ok, os.path.exists(p), os.path.getsize(p) if os.path.exists(p) else -1))
        doc.Objects.Delete(gid, True)
        f.write("has FileStp %s\n" % hasattr(Rhino.FileIO, "FileStp"))
    except Exception:
        f.write(traceback.format_exc())
