#! python3
"""对 Rhino 当前活动文档按 render_job.json 的几个机位，用「渲染」显示模式（PBR 材质 + 场景灯光 + 投影地面）截图存 PNG。
只改透视视口的机位和显示模式，不改模型。参数读 ~/rhino_bridge/render_job.json：
{"doc_startswith": "...", "views": [{"name":..., "target":[...], "location":[...], "up":[0,0,1], "lens": 50, "layers_off": ["·手"]}], "w":1600, "h":1200, "dir": "..."}
结果写 ~/rhino_bridge/render_result.json。（rhinocode 跑的是 ~/rhino_bridge/ 下的副本；这里是存档。）
"""
import json, os, traceback
import Rhino, System
from Rhino.Display import DisplayModeDescription, ViewCapture

B = os.path.expanduser('~/rhino_bridge')
job = json.load(open(os.path.join(B, 'render_job.json'), encoding='utf-8'))
res = dict(ok=False, files=[], errors=[])
try:
    doc = None
    for d in Rhino.RhinoDoc.OpenDocuments():
        if d.Name and d.Name.startswith(job['doc_startswith']):
            doc = d
    doc = doc or Rhino.RhinoDoc.ActiveDoc
    res['doc'] = doc.Name
    view = None
    for v in doc.Views:
        if v.ActiveViewport.IsPerspectiveProjection:
            view = v
    view = view or doc.Views.ActiveView
    vp = view.ActiveViewport
    modes = DisplayModeDescription.GetDisplayModes()
    res['modes'] = [(m.EnglishName, m.LocalName) for m in modes]
    want = job.get('mode', 'Rendered')
    mode = next((m for m in modes if m.EnglishName == want), None) or DisplayModeDescription.GetDisplayMode(DisplayModeDescription.RenderedId)
    vp.DisplayMode = mode
    view.Redraw()
    res['mode_set'] = vp.DisplayMode.EnglishName if vp.DisplayMode else None
    res['view'] = vp.Name
    for spec in job['views']:
        vp.ChangeToPerspectiveProjection(False, spec.get('lens', 50))
        vp.SetCameraLocations(Rhino.Geometry.Point3d(*spec['target']), Rhino.Geometry.Point3d(*spec['location']))
        vp.CameraUp = Rhino.Geometry.Vector3d(*spec.get('up', [0, 0, 1]))
        if spec.get('zoom_extents', True):
            vp.ZoomExtents()
            if spec.get('dolly'):
                vp.Magnify(spec['dolly'], False)
        off = []                                   # 这一张临时关掉的图层（名字含 layers_off 里任一字串），截完恢复
        for L in doc.Layers:
            if not L.IsDeleted and L.IsVisible and any(s in L.Name for s in spec.get('layers_off', [])):
                L.IsVisible = False; L.CommitChanges(); off.append(L)
        vp.DisplayMode = mode
        view.Redraw()
        cap = ViewCapture(); cap.Width = job.get('w', 1600); cap.Height = job.get('h', 1200)
        cap.ScaleScreenItems = False; cap.DrawAxes = False; cap.DrawGrid = False; cap.DrawGridAxes = False; cap.TransparentBackground = False
        bmp = cap.CaptureToBitmap(view)
        out = os.path.join(job['dir'], spec['name'] + '.png'); bmp.Save(out); res['files'].append(out)
        for L in off:
            L.IsVisible = True; L.CommitChanges()
    res['ok'] = True
except Exception:
    res['errors'].append(traceback.format_exc())
with open(os.path.join(B, 'render_result.json'), 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
