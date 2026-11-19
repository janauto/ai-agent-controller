#! python3
"""在正在运行的 Rhino 8 里（rhinocode script 调用）用后台文档按 manifest.json 导入各零件 STEP，存 .3dm。不碰 Rhino 当前打开的文档和界面。
- 按 group 分图层，按零件上颜色、写中文名；
- manifest 带 materials 时：按 CMF 建 PBR 材质并赋给零件（Rendered / Raytraced 模式里可见）；
- z_up=True 时：整体绕 X 轴转 90°（模型的 Y 长轴 → Rhino 的 Z 朝上），并打三盏方向光、开投影地面；
- hide_layers 里的图层默认关掉；ground_altitude 设投影地面高度（握持场景手腕伸到地面以下，要放低）。
零件带 obj（三角网格，如摆好姿势的手模）时自己读 OBJ 建网格，不走导入插件。
参数读 ~/rhino_bridge/job.json：{"manifest": ..., "out": ..., "title": ...}；结果写 ~/rhino_bridge/job_result.json。
（rhinocode 跑的是 ~/rhino_bridge/ 下的副本；这里是存档。）
"""
import json, os, math, traceback
import Rhino, System
from Rhino.DocObjects import Layer, ObjectColorSource, ObjectMaterialSource, Material

B = os.path.expanduser('~/rhino_bridge')
job = json.load(open(os.path.join(B, 'job.json'), encoding='utf-8'))
res = dict(ok=False, parts={}, errors=[])


def col(hexs):
    c = hexs.lstrip('#'); return System.Drawing.Color.FromArgb(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


try:
    man = json.load(open(job['manifest'], encoding='utf-8'))
    doc = Rhino.RhinoDoc.CreateHeadless(None)
    doc.ModelUnitSystem = Rhino.UnitSystem.Millimeters
    root = Layer(); root.Name = job.get('title', '模型'); root_id = doc.Layers[doc.Layers.Add(root)].Id
    layer_of = {}
    for p in man['parts']:
        g = p['group']
        if g not in layer_of:
            L = Layer(); L.Name = g; L.ParentLayerId = root_id; L.Color = col(p['color'])
            if g in man.get('hide_layers', []):
                L.IsVisible = False
            layer_of[g] = doc.Layers.Add(L)
    mat_of = {}
    for name, m in man.get('materials', {}).items():
        mt = Material(); mt.Name = name; mt.ToPhysicallyBased(); pb = mt.PhysicallyBased
        r, g, b = m['base']; pb.BaseColor = Rhino.Display.Color4f(r, g, b, 1.0)
        pb.Metallic = m.get('metallic', 0.0); pb.Roughness = m.get('roughness', 0.5)
        if 'clearcoat' in m:
            pb.Clearcoat = m['clearcoat']; pb.ClearcoatRoughness = m.get('clearcoat_roughness', 0.1)
        if 'sheen' in m:
            pb.Sheen = m['sheen']
        if 'anisotropic' in m:
            pb.Anisotropic = m['anisotropic']
        try:
            pb.Opacity = 1.0
        except Exception:
            pass
        mt.Transparency = 0.0
        mt.CommitChanges()
        mat_of[name] = doc.Materials.Add(mt)
    rot = Rhino.Geometry.Transform.Rotation(math.pi / 2, Rhino.Geometry.Vector3d.XAxis, Rhino.Geometry.Point3d.Origin) if man.get('z_up') else None
    def add_obj(path):                     # 自己读 OBJ（v / vn / f），直接建网格，不走导入插件
        m = Rhino.Geometry.Mesh(); ns = []
        for ln in open(path, encoding='utf-8'):
            if ln.startswith('v '):
                x, y, z = map(float, ln.split()[1:4]); m.Vertices.Add(x, y, z)
            elif ln.startswith('vn '):
                ns.append(tuple(map(float, ln.split()[1:4])))
            elif ln.startswith('f '):
                a, b, c = (int(t.split('/')[0]) - 1 for t in ln.split()[1:4]); m.Faces.AddFace(a, b, c)
        if len(ns) == m.Vertices.Count:
            for x, y, z in ns:
                m.Normals.Add(x, y, z)
        else:
            m.Normals.ComputeNormals()
        m.Compact()
        return doc.Objects.AddMesh(m) != System.Guid.Empty

    for p in man['parts']:
        before = set(o.Id for o in doc.Objects)
        ok = add_obj(p['obj']) if 'obj' in p else doc.Import(p['step'])
        new = [o for o in doc.Objects if o.Id not in before]
        for o in new:
            if rot is not None:
                doc.Objects.Transform(o.Id, rot, True)
        new = [o for o in doc.Objects if o.Id not in before]
        for o in new:
            a = o.Attributes.Duplicate()
            a.LayerIndex = layer_of[p['group']]; a.Name = p['label']; a.ObjectColor = col(p['color']); a.ColorSource = ObjectColorSource.ColorFromObject
            if man.get('z_up'):
                a.WireDensity = -1          # 渲染示范件不画曲面结构线
            if p.get('material') in mat_of:
                a.MaterialIndex = mat_of[p['material']]; a.MaterialSource = ObjectMaterialSource.MaterialFromObject
            doc.Objects.ModifyAttributes(o, a, True)
        res['parts'][p['name']] = dict(imported=bool(ok), objects=len(new))
    if man.get('z_up'):
        # 侧光：主光左上（投影）、补光右前（弱、不投影）、轮廓光后上（不投影）；方向 = 光去的方向。主光和机位同向会把正面打平
        for d, inten, sh in (((0.85, -0.15, -0.50), 0.62, 1.0), ((-0.60, 0.80, -0.20), 0.14, 0.0), ((-0.20, -0.90, -0.60), 0.32, 0.0)):
            lt = Rhino.Geometry.Light(); lt.LightStyle = Rhino.Geometry.LightStyle.WorldDirectional
            lt.Direction = Rhino.Geometry.Vector3d(*d); lt.Intensity = inten; lt.Diffuse = System.Drawing.Color.White; lt.ShadowIntensity = sh
            doc.Lights.Add(lt)
        gp = doc.GroundPlane; gp.Enabled = True; gp.ShadowOnly = True; gp.AutoAltitude = False; gp.Altitude = man.get('ground_altitude', 0.0)
        try:                                                    # 浅灰渐变背景，把白色机身衬出来
            rs = doc.RenderSettings
            rs.BackgroundStyle = Rhino.Display.BackgroundStyle.Gradient
            rs.BackgroundColorTop = System.Drawing.Color.FromArgb(196, 200, 206); rs.BackgroundColorBottom = System.Drawing.Color.FromArgb(236, 237, 239)
            rs.AmbientLight = System.Drawing.Color.FromArgb(28, 28, 30)
            doc.RenderSettings = rs
        except Exception as e:
            res['errors_soft_bg'] = repr(e)
        try:
            sk = doc.RenderSettings.Skylight; sk.Enabled = True; doc.RenderSettings.Skylight = sk     # 天光；接口没有就算了
        except Exception as e:
            res['errors_soft'] = repr(e)
    res['written'] = doc.Write3dmFile(job['out'], Rhino.FileIO.FileWriteOptions())
    bb = Rhino.Geometry.BoundingBox.Empty
    for o in doc.Objects:
        bb.Union(o.Geometry.GetBoundingBox(True))
    res['bbox'] = [round(v, 2) for v in (bb.Min.X, bb.Min.Y, bb.Min.Z, bb.Max.X, bb.Max.Y, bb.Max.Z)]
    res['object_count'] = doc.Objects.Count; res['materials'] = list(mat_of)
    res['layers'] = [l.FullPath for l in doc.Layers if not l.IsDeleted]
    doc.Dispose(); res['ok'] = True
except Exception:
    res['errors'].append(traceback.format_exc())
with open(os.path.join(B, 'job_result.json'), 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
