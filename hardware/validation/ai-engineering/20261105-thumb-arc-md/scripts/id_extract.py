"""从 V18 主视图（thumb-arc.png 左侧主图）提取目标曲线：左/右轮廓、拇指弧（白→灰台阶）、面罩唇边。
输出 id_fit/targets.json 与叠图 id_fit/targets_overlay.png（全图像素坐标）。"""
import json, sys, os
import numpy as np
from PIL import Image, ImageDraw
TASK = os.path.abspath(sys.argv[1])
src = os.path.join(TASK, '..', '20261104-id18-thumb-arc', 'thumb-arc.png')
im = Image.open(src).convert('RGB'); A = np.asarray(im).astype(float)
L = A[:, :765].mean(2)
rows = {}
for y in range(60, 905):
    r = L[y]
    bg = np.median(np.r_[r[5:60], r[705:760]])
    dev = np.abs(r - bg) > 5.5
    xs = np.where(dev[60:740])[0] + 60
    if len(xs) < 20:
        continue
    # 最长连续段即物体
    runs = np.split(xs, np.where(np.diff(xs) > 6)[0] + 1)
    run = max(runs, key=len)
    xl, xr = int(run[0]), int(run[-1])
    seg = r[xl:xr + 1]
    grey = np.where(seg < 165)[0]
    xa = int(xl + grey[0]) if len(grey) > 5 else None
    rows[y] = (xl, xr, xa)
ys = sorted(rows)
# 去掉底部投影：脚底以下宽度骤增的行
foot = [y for y in ys if y > 820]
bot = ys[-1]
for y in foot:
    if rows[y][1] - rows[y][0] > (rows[y - 4][1] - rows[y - 4][0]) + 25 if (y - 4) in rows else False:
        bot = y - 1; break
ys = [y for y in ys if y <= bot]
top = ys[0]
# 唇边：面罩下沿暗线，在头部区域内按列找局部最暗行
lip = []
for x in range(150, 470, 4):
    col = L[230:380, x]
    yy = int(np.argmin(col)) + 230
    if col.min() < 205 and rows.get(yy) and rows[yy][0] < x < (rows[yy][2] or rows[yy][1]):
        lip.append((x, yy))
T = {'image': 'thumb-arc.png', 'crop_note': '主视图位于全图 x0..765', 'top_y': top, 'bottom_y': bot,
     'left': [(rows[y][0], y) for y in ys], 'right': [(rows[y][1], y) for y in ys],
     'arc': [(rows[y][2], y) for y in ys if rows[y][2] is not None], 'lip': lip}
json.dump(T, open(os.path.join(TASK, 'id_fit', 'targets.json'), 'w'))
ov = im.crop((0, 0, 765, 1024)).copy(); d = ImageDraw.Draw(ov)
for key, col in (('left', (255, 0, 0)), ('right', (0, 120, 255)), ('arc', (0, 180, 0))):
    d.line(T[key], fill=col, width=2)
for p in lip:
    d.ellipse((p[0] - 2, p[1] - 2, p[0] + 2, p[1] + 2), fill=(255, 140, 0))
ov.save(os.path.join(TASK, 'id_fit', 'targets_overlay.png'))
print('top', top, 'bottom', bot, 'rows', len(ys), 'arc pts', len(T['arc']), 'lip pts', len(lip))
