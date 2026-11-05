"""ID 与 MD-R1 同视角对照图（左：V18 渲染裁切；右：MD-R1 交付实体三角化）。"""
import sys, os
sys.argv = [sys.argv[0], sys.argv[1]]
TASK = os.path.abspath(sys.argv[1])
exec(open(os.path.join(TASK, 'scripts', 'render_md.py'), encoding='utf-8').read().split('# 1 外观三视')[0])
from PIL import Image
idimg = Image.open(os.path.join(TASK, '..', '20261104-id18-thumb-arc', 'thumb-arc.png'))
crops = [idimg.crop((0, 0, 765, 1024)), idimg.crop((770, 540, 1085, 1024))]
fig = plt.figure(figsize=(18, 11), dpi=120, facecolor=BG)
specs = [(crops[0], (14, -52), 'ID 主视（右前 3/4）', 'MD-R1 同视角'), (crops[1], (10, 52), 'ID 背视（右后 3/4）', 'MD-R1 同视角')]
for i, (img, view, t1, t2) in enumerate(specs):
    ax = fig.add_subplot(1, 4, 2 * i + 1); ax.imshow(img); ax.set_axis_off(); ax.set_title(t1, fontsize=14)
    ax = fig.add_subplot(1, 4, 2 * i + 2, projection='3d', computed_zorder=False)
    draw(ax, ALL_EXT, view, LIM, title=t2)
fig.suptitle('V18 Thumb Arc ID 与 MD-R1 对照', fontsize=20, y=0.97)
fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.02, wspace=0.02)
fig.savefig(os.path.join(TASK, 'out', 'ID对照_MD-R1.png'), facecolor=BG)
print('ok')
