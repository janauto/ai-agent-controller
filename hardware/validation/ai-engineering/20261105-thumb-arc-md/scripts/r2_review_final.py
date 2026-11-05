"""R2 外形评审：大图同视角对照（带缝线）+ 三件壳脱模核查。
用法: FreeCAD python scripts/r2_review_final.py <任务目录>"""
import sys, os, json, math, time
TASK = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(TASK, 'scripts'))
import md2_shape as M
import Part, FreeCAD as App
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection
from PIL import Image
V = App.Vector
t0 = time.time()
S = M.build_shells()
OUT = os.path.join(TASK, 'out_r2'); os.makedirs(OUT, exist_ok=True)
VAR = M.VARIANT
skin = S['outer'].Shells[0]
PARTS = [k for k in ['cap', 'white', 'grey', 'key_L', 'key_R', 'key_VOICE', 'key_DRAW'] if not S[k].isNull()]
NAME = {'cap': '白色头帽', 'white': '白色前身', 'grey': '灰色背侧壳', 'key_L': 'L 面罩键', 'key_R': 'R 面罩键', 'key_VOICE': 'VOICE 背键', 'key_DRAW': 'DRAW 背键'}

def skin_faces(shape):
    out = []
    for F in shape.Faces:
        u0, u1, v0, v1 = F.ParameterRange
        pc = F.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        if skin.distToShape(Part.Vertex(pc))[0] < 0.02:
            out.append(F)
    return out
SK = {k: skin_faces(S[k]) for k in PARTS}

# ---------------------------------------------------------------- 脱模核查
def ang_dir(deg):
    return V(math.cos(math.radians(deg)), 0, math.sin(math.radians(deg)))
PULL = {**({'cap': [('头帽 +Y', M.CAP_PULL)]} if 'cap' in PARTS else {}), 'white': [('白壳主型腔', M.D_WHITE)],
        'grey': [('灰壳主型腔(正后)', ang_dir(M.D_GREY_MAIN_DEG)), ('灰壳滑块', ang_dir(M.D_GREY_SLIDE_DEG))]}
mold = {}
for k, pulls in PULL.items():
    vals = {p[0]: [] for p in pulls}; bad = []
    for F in SK[k]:
        u0, u1, v0, v1 = F.ParameterRange
        for i in range(40):
            for j in range(40):
                u = u0 + (u1 - u0) * (i + .5) / 40; v = v0 + (v1 - v0) * (j + .5) / 40
                p = F.valueAt(u, v)
                if not F.isInside(p, 1e-4, True):
                    continue
                n = F.normalAt(u, v)
                if k == 'grey':
                    sec = M.interp(p.y); ang = math.degrees(math.atan2(p.z - sec[2], p.x - sec[1]))
                    which = pulls[1] if -2.0 <= ang <= 120.0 else pulls[0]
                else:
                    which = pulls[0]
                d = n.dot(which[1]); vals[which[0]].append(d)
    for name, arr in vals.items():
        if not arr:
            continue
        a = np.array(arr)
        mold[name] = {'samples': int(len(a)), 'undercut_pct(n·d<-0.02)': round(100 * float((a < -0.02).mean()), 2),
                      'draft_lt_1deg_pct': round(100 * float((a < math.sin(math.radians(1))).mean()), 2),
                      'draft_lt_3deg_pct': round(100 * float((a < math.sin(math.radians(3))).mean()), 2),
                      'min_n_dot_d': round(float(a.min()), 3)}
rep = {'outer_size_mm': [round(x, 1) for x in (S['outer'].BoundBox.XLength, S['outer'].BoundBox.YLength, S['outer'].BoundBox.ZLength)],
       'parts': {k: {'valid': S[k].isValid(), 'solids': len(S[k].Solids), 'volume_mm3': round(S[k].Volume, 1)} for k in PARTS},
       'mold_check': mold, 'pulls': {'white': [round(c, 3) for c in M.D_WHITE], 'cap': [round(c, 3) for c in M.CAP_PULL],
                                     'grey_main_deg': M.D_GREY_MAIN_DEG, 'grey_slide_deg': M.D_GREY_SLIDE_DEG}}
# 主板包络核对（内腔需容纳 X -2.5..26.5 的板+导轨）
cov = []
for y in range(10, 94, 2):
    _, xc, zc, aL, aR, bF, bB, n = M.interp(y)
    cov.append((y, round(xc - aL + M.WALL, 2), round(xc + aR - M.WALL, 2)))
rep['board_envelope_ok'] = all(L <= -2.5 and R >= 26.5 for _, L, R in cov)
json.dump(rep, open(os.path.join(OUT, f'r2-shape-check_{VAR}.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps(rep, ensure_ascii=False, indent=1))

# ---------------------------------------------------------------- 渲染（带缝线）
f = '/System/Library/Fonts/Hiragino Sans GB.ttc'
font_manager.fontManager.addfont(f); plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
BG = '#f2f0ec'
COL = {'cap': (0.95, 0.93, 0.89), 'white': (0.93, 0.91, 0.87), 'grey': (0.63, 0.63, 0.61), 'key_L': (0.95, 0.93, 0.89),
       'key_R': (0.95, 0.93, 0.89), 'key_VOICE': (0.63, 0.63, 0.61), 'key_DRAW': (0.63, 0.63, 0.61)}
LIGHT = np.array([-0.35, -0.6, 0.72]); LIGHT /= np.linalg.norm(LIGHT)
def tr(a):
    return a[..., [0, 2, 1]] * np.array([1, -1, 1])
TRI, CC, EDG = [], [], []
for k in PARTS:
    for F in SK[k]:
        v, fc = F.tessellate(0.12)
        if not fc:
            continue
        t = tr(np.asarray(v)[np.asarray(fc)])
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        dif = np.abs(n @ LIGHT)
        TRI.append(t); CC.append(np.clip(np.array(COL[k])[None] * (0.6 + 0.4 * dif[:, None]) + 0.03, 0, 1))
        for E in F.Edges:
            P3 = E.discretize(Deflection=0.1)
            NN = []
            for p in P3:
                try:
                    uu, vv = F.Surface.parameter(p); nn = F.normalAt(uu, vv)
                except Exception:
                    nn = V(0, 0, 0)
                NN.append([nn.x, nn.y, nn.z])
            if len(P3) > 1:
                EDG.append((tr(np.array([[p.x, p.y, p.z] for p in P3])), tr(np.array(NN))))
TRI = np.concatenate(TRI); CC = np.concatenate(CC)
def draw(ax, view, title):
    ax.add_collection3d(Poly3DCollection(TRI, facecolors=CC, edgecolors='none', antialiased=False))
    el, az = math.radians(view[0]), math.radians(view[1])
    cam = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    segs = []
    for e, nn in EDG:
        vis = nn @ cam > 0.02
        segs += [e[i:i + 2] for i in range(len(e) - 1) if vis[i] and vis[i + 1]]
    ax.add_collection3d(Line3DCollection(segs, colors='#3a3a3a', linewidths=0.7))
    ax.set_xlim(-16, 46); ax.set_ylim(-28, 34); ax.set_zlim(-9, 123); ax.set_box_aspect((62, 62, 132))
    ax.view_init(elev=view[0], azim=view[1]); ax.set_proj_type('persp', focal_length=0.6); ax.set_axis_off(); ax.set_facecolor(BG)
    ax.set_title(title, fontsize=14, pad=-10)
idimg = Image.open(os.path.join(TASK, '..', '20261104-id18-thumb-arc', 'thumb-arc.png'))
fig = plt.figure(figsize=(22, 12), dpi=110, facecolor=BG)
ax = fig.add_subplot(1, 4, 1); ax.imshow(idimg.crop((0, 0, 765, 1024))); ax.set_axis_off(); ax.set_title('V18 ID 主视', fontsize=14)
ax = fig.add_subplot(1, 4, 2, projection='3d', computed_zorder=False); draw(ax, (14, -48), 'MD-R2 同视角（深色线=零件缝）')
ax = fig.add_subplot(1, 4, 3, projection='3d', computed_zorder=False); draw(ax, (10, 58), 'MD-R2 右后视（背键）')
ax = fig.add_subplot(1, 4, 4, projection='3d', computed_zorder=False); draw(ax, (12, -150), 'MD-R2 左前视')
sz = rep['outer_size_mm']
fig.suptitle(('方案 A：头帽独立，白壳无滑块' if VAR == 'A' else '方案 B：头部并入白壳，白壳加滑块，合模线按 ID') + f'  外形 {sz[0]}×{sz[1]}×{sz[2]} mm', fontsize=19, y=0.97)
fig.text(0.01, 0.015, '几何来自 FreeCAD 实体三角化；面罩键 S 形中缝、头帽唇边、拇指弧合模线、背面卵石键均为实体分件边界。V18 背视与主视存在镜像不一致，以主视为准。', fontsize=10, color='#555')
fig.subplots_adjust(left=0.005, right=0.995, top=0.92, bottom=0.03, wspace=0.0)
fig.savefig(os.path.join(OUT, f'MD-R2_外形评审_{VAR}.png'), facecolor=BG)
print('done', round(time.time() - t0, 1))
