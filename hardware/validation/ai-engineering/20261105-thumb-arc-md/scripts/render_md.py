"""由交付实体的三角化网格（out/mesh-preview.json）渲染评审图。不是照片级渲染，几何即交付模型。
用法: FreeCAD python scripts/render_md.py <任务目录>"""
import sys, os, json, math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

TASK = os.path.abspath(sys.argv[1]); OUT = os.path.join(TASK, 'out')
for f in ['/System/Library/Fonts/Hiragino Sans GB.ttc', '/System/Library/Fonts/STHeiti Medium.ttc']:
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name(); break
plt.rcParams['axes.unicode_minus'] = False

meshes = {m['name']: m for m in json.load(open(os.path.join(OUT, 'mesh-preview.json')))}
th = math.radians(35.0)
DW = np.array([-math.sin(th), 0, math.cos(th)]); DG = -DW
WHITE_GROUP = ['A_FRONT_SHELL', 'E_KEY_L', 'E_KEY_R', 'R_SW_L', 'R_SW_R']
GREY_GROUP = ['B_REAR_COVER', 'E_KEY_VOICE', 'E_KEY_DRAW', 'R_SW_VOICE', 'R_SW_DRAW', 'R_MOTOR', 'F_RESET_PUSHER']
LIGHT = np.array([-0.45, -0.75, 0.55]); LIGHT /= np.linalg.norm(LIGHT)
BG = '#f4f3ef'

def tris(name, offset=(0, 0, 0), clip=None):
    m = meshes[name]
    v = np.asarray(m['vertices'], float) + np.asarray(offset)
    f = np.asarray(m['triangles'], int)
    t = v[f]
    if clip is not None:
        c = t.mean(axis=1)
        t = t[clip(c)]
    if len(t) == 0:
        return None, None
    # 绘图坐标 (x, -z, y)：Y 向上、正面朝 -plotY，保持右手系不镜像
    t = t[:, :, [0, 2, 1]] * np.array([1, -1, 1])
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    dif = np.abs(n @ LIGHT)
    col = np.clip(np.asarray(m['color'])[None, :] * (0.55 + 0.45 * dif[:, None]) + 0.04, 0, 1)
    return t, col

def draw(ax, names, view, lim, offsets=None, clip=None, title=None):
    F, C = [], []
    for nme in names:
        if nme not in meshes:
            continue
        t, c = tris(nme, (offsets or {}).get(nme, (0, 0, 0)), clip)
        if t is None:
            continue
        F.append(t); C.append(c)
    F = np.concatenate(F); C = np.concatenate(C)
    ax.add_collection3d(Poly3DCollection(F, facecolors=C, edgecolors='none', linewidth=0, antialiased=False))
    (x0, x1), (y0, y1), (z0, z1) = lim
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_zlim(z0, z1)
    ax.set_box_aspect((x1 - x0, y1 - y0, z1 - z0))
    ax.view_init(elev=view[0], azim=view[1]); ax.set_proj_type('ortho'); ax.set_axis_off()
    ax.set_facecolor(BG)
    if title:
        ax.set_title(title, fontsize=13, color='#2b2b2b', pad=0)

ALL_EXT = ['A_FRONT_SHELL', 'B_REAR_COVER', 'E_KEY_L', 'E_KEY_R', 'E_KEY_VOICE', 'E_KEY_DRAW']
INTERNAL = ['C_CARRIER', 'D_SPK_BOX', 'R_PCB_R7', 'R_USB_C', 'R_BATTERY', 'R_SPEAKER', 'R_MOTOR', 'R_SW_L', 'R_SW_R',
            'R_SW_VOICE', 'R_SW_DRAW', 'F_RESET_PUSHER', 'G_MIC_BOOT', 'H_SPK_GASKET', 'H_BAT_FOAM'] + [k for k in meshes if k.startswith('W_')]
LIM = ((-12, 43), (-22, 33), (-4, 121))
FOOT = ('几何来自交付 STEP/FCStd 的三角化，非照片级渲染。主板为 R7 冻结参考；电池、开关、马达、喇叭、USB 为占位。'
        'Thumb-Arc MD-R1 · 2026-11-05 · 设计提案，未开模放行')

# 1 外观三视
fig = plt.figure(figsize=(16, 9), dpi=130, facecolor=BG)
for i, (v, t) in enumerate([((12, -62), '正面 · L/R 杠杆键与出声孔'), ((8, 18), '右侧 · 拇指弧＝合模线'), ((10, 118), '背面 · VOICE/DRAW 与复位针孔')]):
    ax = fig.add_subplot(1, 3, i + 1, projection='3d', computed_zorder=False)
    draw(ax, ALL_EXT, v, LIM, title=t)
fig.suptitle('Thumb-Arc · MD-R1 外观与合模线', fontsize=19, color='#1e1e1e', y=0.97)
fig.text(0.02, 0.02, FOOT, fontsize=9, color='#666')
fig.subplots_adjust(left=0, right=1, top=0.9, bottom=0.06, wspace=-0.1)
fig.savefig(os.path.join(OUT, 'MD-R1_外观三视.png'), facecolor=BG); plt.close(fig)

# 2 爆炸图（沿开模/装配轴）
off = {}
for n in WHITE_GROUP: off[n] = tuple(DW * 30)
for n in GREY_GROUP: off[n] = tuple(DG * 30)
for n in ('E_KEY_L', 'E_KEY_R'): off[n] = tuple(DW * 48)
for n in ('E_KEY_VOICE', 'E_KEY_DRAW'): off[n] = tuple(DG * 48)
fig = plt.figure(figsize=(16, 10), dpi=130, facecolor=BG)
ax = fig.add_subplot(1, 1, 1, projection='3d', computed_zorder=False)
draw(ax, ALL_EXT + INTERNAL, (14, -20), ((-50, 75), (-55, 50), (-4, 121)), offsets=off)
fig.suptitle('爆炸图 · 两壳沿同一倾斜 35° 的开模/装配轴分离；内支架模组居中', fontsize=17, y=0.96)
fig.text(0.02, 0.02, FOOT, fontsize=9, color='#666')
fig.savefig(os.path.join(OUT, 'MD-R1_爆炸图.png'), facecolor=BG); plt.close(fig)

# 3 内部布置（去壳）
fig = plt.figure(figsize=(16, 9), dpi=130, facecolor=BG)
for i, (v, t) in enumerate([((14, -55), '正面侧：音腔、主板、L/R 开关'), ((12, 125), '背面侧：电池托、马达、背键开关、复位顶杆'), ((5, 0), '右侧：线束走线')]):
    ax = fig.add_subplot(1, 3, i + 1, projection='3d', computed_zorder=False)
    draw(ax, INTERNAL, v, LIM, title=t)
fig.suptitle('内部布置（隐藏外壳与键帽）', fontsize=19, y=0.97)
fig.text(0.02, 0.02, FOOT + '  红色管为线束示意（J2–J8）。', fontsize=9, color='#666')
fig.subplots_adjust(left=0, right=1, top=0.9, bottom=0.06, wspace=-0.1)
fig.savefig(os.path.join(OUT, 'MD-R1_内部布置.png'), facecolor=BG); plt.close(fig)

# 4 半剖：X<12 的一半（看叠层）与 Y=55 截断上半
fig = plt.figure(figsize=(16, 9), dpi=130, facecolor=BG)
ax = fig.add_subplot(1, 2, 1, projection='3d', computed_zorder=False)
draw(ax, ALL_EXT + INTERNAL, (6, 176), LIM, clip=lambda c: c[:, 0] > 12.0, title='X=12 半剖（从 -X 侧看叠层：前=右，后=左）')
ax = fig.add_subplot(1, 2, 2, projection='3d', computed_zorder=False)
draw(ax, [n for n in ALL_EXT + INTERNAL if n != 'R_PCB_R7'] + ['R_PCB_R7'], (62, -90), ((-12, 43), (-22, 33), (-4, 62)),
     clip=lambda c: c[:, 1] < 58.0, title='Y=58 截断俯视（电池/背键/麦克风叠层）')
fig.suptitle('剖视 · 壁厚、止口、电池与音腔叠层', fontsize=19, y=0.97)
fig.text(0.02, 0.02, FOOT + '  剖面按三角形重心裁切，切口不封面。', fontsize=9, color='#666')
fig.subplots_adjust(left=0, right=1, top=0.9, bottom=0.06, wspace=-0.05)
fig.savefig(os.path.join(OUT, 'MD-R1_剖视.png'), facecolor=BG); plt.close(fig)
print('rendered')
