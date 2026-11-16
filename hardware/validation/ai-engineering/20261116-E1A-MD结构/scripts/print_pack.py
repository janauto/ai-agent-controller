"""E1-A MD R1 白模打印包：各自制件转到打印姿态、导出 STL、网格检查、悬垂（需支撑）面积统计。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python print_pack.py
读 out/BT1.6 与 out/BT1.2 的原生 FCStd（只读）；输出 out/print/。
姿态（目标：外观面朝床或朝上、功能尺寸沿 XY 打）：
  前壳：底面贴床（原姿态）；后盖：背面贴床；键帽：键面贴床；键座：板背面贴床（卡脚孔竖直）。
"""
import sys, json, time
sys.path.insert(0, __import__('os').path.dirname(__file__))
from md_common import *   # noqa
import Mesh, MeshPart

PR = OUT / 'print'; (PR / 'stl').mkdir(parents=True, exist_ok=True)
t0 = time.time()


def load(tag):
    meta = json.loads((OUT / tag / 'build_meta.json').read_text())
    doc = App.openDocument(str(OUT / tag / f'ZHDM_E1A_MD_R1_{tag}.FCStd'))
    S = {o.Label: o.Shape.copy() for o in doc.Objects if o.TypeId == 'Part::Feature' and o.Label.startswith('ZHDM')}
    App.closeDocument(doc.Name)
    return meta, S


m16, S16 = load('BT1.6')
m12, S12 = load('BT1.2')
nF = np.asarray(m16['frames']['R']['n']); nB = np.asarray(m16['frames']['S']['n'])

# 两种板厚只有后盖不同（PCB 柱长差 0.4）；其余件核对体积一致
same = {k: abs(S16[k].Volume - S12[k].Volume) < 1e-3 for k in S16}
print('两种板厚体积一致:', same, flush=True)

PLAN = [  # (输出名, 源, 零件名, 姿态：把哪个方向转到 −Z 朝床, 份数, 材料)
    ('001_前壳', S16, 'ZHDM_E1A_001_前壳', np.array([0, 0, -1.0]), 1, 'PLA'),
    ('002_后盖_板厚1.6', S16, 'ZHDM_E1A_002_后盖', nB, 1, 'PETG'),
    ('002_后盖_板厚1.2', S12, 'ZHDM_E1A_002_后盖', nB, 1, 'PETG'),
    ('010_键帽L', S16, 'ZHDM_E1A_010_键帽L', nF, 2, 'PLA'),
    ('011_键帽R', S16, 'ZHDM_E1A_011_键帽R', nF, 2, 'PLA'),
    ('012_键帽V', S16, 'ZHDM_E1A_012_键帽V', nB, 2, 'PLA'),
    ('013_键帽S', S16, 'ZHDM_E1A_013_键帽S', nB, 2, 'PLA'),
    ('020_前键座', S16, 'ZHDM_E1A_020_前键座', -nF, 2, 'PLA'),
    ('021_后键座', S16, 'ZHDM_E1A_021_后键座', -nB, 2, 'PLA'),
]

report = dict(generated=time.strftime('%Y-%m-%d %H:%M'), printer='Bambu Lab A1 mini 0.4（本机 Bambu Studio 预设）', build_volume=[180, 180, 180],
              same_between_BT=same, parts=[])
for name, S, key, down, qty, mat in PLAN:
    s = S[key].copy()
    rot = App.Rotation(V(*down), V(0, 0, -1))
    s.rotate(V(0, 0, 0), rot.Axis, math.degrees(rot.Angle))
    bb = s.BoundBox
    if bb.XLength < bb.YLength:                 # 长边沿 X，方便排盘
        s.rotate(V(0, 0, 0), V(0, 0, 1), 90); bb = s.BoundBox
    s.translate(V(-(bb.XMin + bb.XMax) / 2, -(bb.YMin + bb.YMax) / 2, -bb.ZMin)); bb = s.BoundBox
    # 网格：从细到粗试，取第一个封闭、无非流形、无自相交的剖分（B-rep 布尔后有 0.01–0.04 mm² 的小碎面，细剖分会在那里交叉）
    for lin, ang in ((0.02, 0.15), (0.03, 0.2), (0.05, 0.25), (0.05, 0.3)):
        msh = MeshPart.meshFromShape(Shape=s, LinearDeflection=lin, AngularDeflection=ang, Relative=False)
        chk = dict(solid=msh.isSolid(), non_manifold=msh.hasNonManifolds(), components=msh.countComponents(),
                   self_intersect=msh.hasSelfIntersections(), facets=msh.CountFacets, mesh_volume=round(msh.Volume, 2),
                   brep_volume=round(s.Volume, 2), deflection=[lin, ang])
        if chk['solid'] and not chk['non_manifold'] and not chk['self_intersect'] and chk['components'] == 1:
            break
    path = PR / 'stl' / f'ZHDM_E1A_{name}.stl'
    msh.write(str(path))
    # 悬垂：法线朝下、与竖直夹角 >45°（n_z < −0.707），且不贴床（z>0.25）
    over = 0.0; bed = 0.0; ob = None
    for f in msh.Facets:
        nz = f.Normal.z; zmin = min(p[2] for p in f.Points)
        if nz < -0.707:
            if zmin < 0.25:
                bed += f.Area
            else:
                over += f.Area
                zs = [p[2] for p in f.Points]
                ob = [min(zs), max(zs)] if ob is None else [min(ob[0], min(zs)), max(ob[1], max(zs))]
    fits = bb.XLength <= 180 and bb.YLength <= 180 and bb.ZLength <= 180
    rec = dict(name=name, source_part=key, material=mat, qty=qty, stl=str(path.relative_to(TASK)),
               size=[round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)], fits_A1mini=fits,
               bed_contact_mm2=round(bed, 1), overhang_mm2=round(over, 1), overhang_z=ob and [round(x, 1) for x in ob], mesh=chk)
    report['parts'].append(rec)
    print(name, rec['size'], '贴床', rec['bed_contact_mm2'], '悬垂', rec['overhang_mm2'], chk, f'{time.time() - t0:.1f}s', flush=True)

(PR / 'print_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
print('写出', PR / 'print_report.json')
