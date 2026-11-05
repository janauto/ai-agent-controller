"""R2 外形迭代：生成三件壳 → 有效性/体积 → 与 V18 同视角对照图。
用法: FreeCAD python scripts/r2_shape_review.py <任务目录> [标签]"""
import sys, os, json, math, time
TASK = os.path.abspath(sys.argv[1]); TAG = sys.argv[2] if len(sys.argv) > 2 else 'iter'
sys.path.insert(0, os.path.join(TASK, 'scripts'))
import md2_shape as M
import Part
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image

t0 = time.time()
S = M.build_shells()
rep = {}
for k in ('cap', 'white', 'grey', 'key_L', 'key_R', 'key_VOICE', 'key_DRAW'):
    s = S[k]; rep[k] = {'valid': s.isValid(), 'solids': len(s.Solids), 'vol': round(s.Volume, 1)}
ob = S['outer'].BoundBox
rep['outer_size'] = [round(ob.XLength, 1), round(ob.YLength, 1), round(ob.ZLength, 1)]
print(json.dumps(rep, ensure_ascii=False), round(time.time() - t0, 1), 's')

OUT = os.path.join(TASK, 'out_r2'); os.makedirs(OUT, exist_ok=True)
f = '/System/Library/Fonts/Hiragino Sans GB.ttc'
font_manager.fontManager.addfont(f); plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
BG = '#f4f3ef'
LIGHT = np.array([-0.45, -0.75, 0.55]); LIGHT /= np.linalg.norm(LIGHT)
COL = {'cap': (0.94, 0.92, 0.88), 'white': (0.93, 0.91, 0.87), 'grey': (0.62, 0.62, 0.60), 'key_L': (0.97, 0.96, 0.93), 'key_R': (0.90, 0.88, 0.84), 'key_VOICE': (0.55, 0.55, 0.53), 'key_DRAW': (0.55, 0.55, 0.53)}
TRI = {}
skin = S['outer'].Shells[0]
for k in COL:
    tris = []
    for F in S[k].Faces:                       # 只取位于外表面上的面（避免内壁干扰遮挡排序）
        u0, u1, v0, v1 = F.ParameterRange
        pc = F.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        if skin.distToShape(Part.Vertex(pc))[0] > 0.02:
            continue
        v, f_ = F.tessellate(0.15)
        if f_:
            tris.append(np.asarray(v)[np.asarray(f_)])
    t = np.concatenate(tris)
    t = t[:, :, [0, 2, 1]] * np.array([1, -1, 1])
    TRI[k] = t

def draw(ax, view, seam=True):
    F, C = [], []
    for k, t in TRI.items():
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        dif = np.abs(n @ LIGHT)
        F.append(t); C.append(np.clip(np.array(COL[k])[None] * (0.55 + 0.45 * dif[:, None]) + 0.04, 0, 1))
    ax.add_collection3d(Poly3DCollection(np.concatenate(F), facecolors=np.concatenate(C), edgecolors='none', antialiased=False))
    ax.set_xlim(-14, 44); ax.set_ylim(-25, 33); ax.set_zlim(-9, 122); ax.set_box_aspect((58, 58, 131))
    ax.view_init(elev=view[0], azim=view[1]); ax.set_proj_type('persp', focal_length=0.35); ax.set_axis_off(); ax.set_facecolor(BG)

idimg = Image.open(os.path.join(TASK, '..', '20261104-id18-thumb-arc', 'thumb-arc.png'))
crops = [idimg.crop((0, 0, 765, 1024)), idimg.crop((770, 540, 1085, 1024)), idimg.crop((770, 0, 1536, 533))]
specs = [(crops[0], (14, -48), 'ID 主视（右前 3/4）'), (crops[1], (8, 58), 'ID 背视（右后 3/4）'), (crops[2], (12, -112), 'ID 左前视（暗背景）')]
fig = plt.figure(figsize=(20, 9.5), dpi=110, facecolor=BG)
for i, (img, view, t1) in enumerate(specs):
    ax = fig.add_subplot(1, 6, 2 * i + 1); ax.imshow(img); ax.set_axis_off(); ax.set_title(t1, fontsize=13)
    ax = fig.add_subplot(1, 6, 2 * i + 2, projection='3d', computed_zorder=False); draw(ax, view); ax.set_title('MD-R2 同视角', fontsize=13)
fig.suptitle(f'V18 ID 与 MD-R2 外形对照（{TAG}）  外形 {rep["outer_size"][0]}×{rep["outer_size"][1]}×{rep["outer_size"][2]} mm', fontsize=17, y=0.97)
fig.subplots_adjust(left=0.005, right=0.995, top=0.9, bottom=0.02, wspace=0.02)
p = os.path.join(OUT, f'ID对照_MD-R2_{TAG}.png'); fig.savefig(p, facecolor=BG)
print('saved', p, round(time.time() - t0, 1), 's')
