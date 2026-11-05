"""导出 R2 外观件外表面网格与缝线（供 Three.js 评审页）。用法: MD_VARIANT=A|B FreeCAD python scripts/r2_export_mesh.py <任务目录>"""
import sys, os, json, time, base64, gzip
TASK = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(TASK, 'scripts'))
import importlib
M = importlib.import_module(os.environ.get('MD_SHAPE', 'md2_shape'))
TAG = os.environ.get('MD_TAG', M.VARIANT)
import Part
import numpy as np
t0 = time.time()
S = M.build_shells()
SHRUNK = M.body_solid(0.3)          # 外形向内偏 0.3：外表面上的点不在其内部，内壁/缝侧壁的点在其内部
def on_skin(p):
    return not SHRUNK.isInside(p, 1e-4, True)
COL = {'cap': '#efebe4', 'white': '#ece8e1', 'grey': '#a3a29f', 'key_L': '#f1ede6', 'key_R': '#f1ede6', 'key_VOICE': '#9d9c99', 'key_DRAW': '#9d9c99'}
LABEL = {'cap': '白色头帽', 'white': '白色主壳' if M.VARIANT == 'B' else '白色前身', 'grey': '灰色背侧壳', 'key_L': 'L 面罩键', 'key_R': 'R 面罩键', 'key_VOICE': 'VOICE 背键', 'key_DRAW': 'DRAW 背键'}
parts, seams = [], []
for k in COL:
    if S[k].isNull():
        continue
    P, I = [], []
    for F in S[k].Faces:
        u0, u1, v0, v1 = F.ParameterRange
        pc = F.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        if k in ('key_VOICE', 'key_DRAW'):          # 背键凸出 BACK_KEY_PROUD：顶面平移回原位再判断，侧壁一并显示
            uu0, vv0 = F.Surface.parameter(pc); nn0 = F.normalAt(uu0, vv0)
            if not (on_skin(pc + M.V(0, 0, M.BACK_KEY_PROUD)) or abs(nn0.z) < 0.6):
                continue
        elif not on_skin(pc):
            continue
        v, f = F.tessellate(0.03)
        base = len(P)
        P += [(p.x, p.y, p.z) for p in v]
        # 绕向：同一面内剖分绕向一致，只需用离面中心最近的三角形与面法线比较一次（大曲率包裹面不可逐三角比较）
        uu, vv = F.Surface.parameter(pc); nF = F.normalAt(uu, vv)
        best = min(f, key=lambda t: ((v[t[0]] + v[t[1]] + v[t[2]]) * (1 / 3) - pc).Length)
        nb_ = (v[best[1]] - v[best[0]]).cross(v[best[2]] - v[best[0]])
        flip = nb_.dot(nF) < 0
        for a, b, c in f:
            I.append((base + a, base + c, base + b) if flip else (base + a, base + b, base + c))
        for E in F.Edges:
            seams.append([[round(p.x, 3), round(p.y, 3), round(p.z, 3)] for p in E.discretize(Deflection=0.05)])
    pos = np.asarray(P, dtype=np.float32); idx = np.asarray(I, dtype=np.uint32)
    parts.append({'name': k, 'label': LABEL[k], 'color': COL[k], 'pos': base64.b64encode(pos.tobytes()).decode(), 'idx': base64.b64encode(idx.tobytes()).decode(),
                  'nv': len(pos), 'nt': len(idx)})
    print(k, len(pos), len(idx))
b = S['outer'].BoundBox
out = {'variant': TAG, 'size': [round(b.XLength, 1), round(b.YLength, 1), round(b.ZLength, 1)], 'parts': parts, 'seams': seams}
p = os.path.join(TASK, 'out_r2', f'mesh_{TAG}.json.gz')
with gzip.open(p, 'wt', encoding='utf-8') as fh:
    json.dump(out, fh)
print('saved', p, os.path.getsize(p), round(time.time() - t0, 1), 's')
