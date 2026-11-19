"""快速预览（不进 Rhino）：hand_real.py 输出的手 OBJ + 机身 STEP，用 matplotlib 出正面 / 背面 / 侧面三张，检查姿势和穿模。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python hand_preview.py <hand_real 输出目录> <vk> <out.png>
"""
import sys, json
from pathlib import Path
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import numpy as np
import FreeCAD as A, Part
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

D = Path(sys.argv[1]); vk = sys.argv[2]; out = sys.argv[3]
man = json.loads((D / 'manifest.json').read_text())
tris = []
L = np.array([0.4, 0.5, 0.75]); L /= np.linalg.norm(L)
for p in man['parts']:
    if not p['name'].startswith(vk + '_'):
        continue
    if 'obj' in p:
        Vt, F = [], []
        for ln in open(p['obj']):
            if ln.startswith('v '):
                Vt.append([float(x) for x in ln.split()[1:4]])
            elif ln.startswith('f '):
                F.append([int(t.split('/')[0]) - 1 for t in ln.split()[1:4]])
        Vt, F = np.array(Vt), np.array(F); col = np.array([0.85, 0.66, 0.56])
    else:
        s = Part.Shape(); s.read(p['step']); v, f = s.tessellate(0.6)
        Vt = np.array([[q.x, q.y, q.z] for q in v]); F = np.array(f)
        if len(F) == 0:
            continue
        col = np.array([0.9, 0.9, 0.92]) if '白' in p['material'] else np.array([0.25, 0.26, 0.28]) if '灰' in p['material'] else np.array([0.85, 0.15, 0.1]) if '红' in p['material'] else np.array([0.1, 0.4, 0.9]) if '蓝' in p['material'] else np.array([0.85, 0.73, 0.5]) if '金' in p['material'] else np.array([0.05, 0.05, 0.06])
    tris.append((Vt[F], col))
views = [('正面', 0, 90), ('背面', 0, -90), ('右侧（掌面）', 0, 0), ('左侧（指尖）', 0, 180), ('顶面', 89, -90)]
fig = plt.figure(figsize=(25, 6))
for i, (nm, el, az) in enumerate(views):
    ax = fig.add_subplot(1, len(views), i + 1, projection='3d')
    for T, col in tris:
        # 模型 Y 朝上：画图时 (x, z, y)
        T2 = T[:, :, [0, 2, 1]]
        n = np.cross(T2[:, 1] - T2[:, 0], T2[:, 2] - T2[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        sh = 0.35 + 0.65 * np.abs(n @ L)
        pc = Poly3DCollection(T2, facecolors=np.clip(col[None] * sh[:, None], 0, 1), edgecolors='none')
        ax.add_collection3d(pc)
    allp = np.concatenate([T.reshape(-1, 3) for T, _ in tris])[:, [0, 2, 1]]
    c = (allp.max(0) + allp.min(0)) / 2; r = (allp.max(0) - allp.min(0)).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.view_init(elev=el, azim=az); ax.set_box_aspect((1, 1, 1)); ax.set_axis_off(); ax.set_title(nm, fontname='Hiragino Sans GB')
plt.tight_layout(); plt.savefig(out, dpi=70); print(out)
