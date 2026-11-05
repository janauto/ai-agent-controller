"""P1 外形评审出图：参考图 vs 同相机渲染（含 50% 叠加），以及参考图之外的视角。
用法: python3 scripts/p1_compose.py <渲染目录>   （渲染由评审页 window.__review.setCam 按 id_fit/render_cams.json 出）"""
import sys, json
from PIL import Image, ImageDraw, ImageFont, ImageOps
SHOTS = sys.argv[1]
C = json.load(open('id_fit/render_cams.json')); F = json.load(open('id_fit/fit3.json'))
ref = Image.open('../20261104-id18-thumb-arc/thumb-arc.png').convert('RGB')
font = ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc', 28)
NAMES = {'hero': '主视（右前）', 'dark': '暗底视', 'back': '背视（参考图为镜像渲染，按镜像对齐）'}
rows = []
for v in ('hero', 'dark', 'back'):
    c = C[v]; x0, y0, x1, y1 = c['panel']; w, h = x1 - x0, y1 - y0
    r = Image.open(f'{SHOTS}/{v}.png').convert('RGB').resize((c['W'], c['H']), Image.LANCZOS)
    if c['mirror']:
        r = ImageOps.mirror(r)
    cx, cy = c['crop']; r = r.crop((round(cx), round(cy), round(cx) + w, round(cy) + h))
    p = ref.crop((x0, y0, x1, y1)); bl = Image.blend(p, r, 0.5)
    s = 900 / h; tiles = [im.resize((int(w * s), 900), Image.LANCZOS) for im in (p, r, bl)]
    row = Image.new('RGB', (sum(t.width for t in tiles) + 40, 1000), '#f4f2ef'); d = ImageDraw.Draw(row); x = 10
    d.text((10, 10), f'{NAMES[v]}　外轮廓重合度 IoU {F["iou"][v]:.3f}', fill='#a02020', font=font)
    for t, lab in zip(tiles, ['参考图', '模型（同一相机）', '叠加 50%']):
        d.text((x, 54), lab, fill='#333', font=font); row.paste(t, (x, 96)); x += t.width + 10
    rows.append(row)
W = max(r.width for r in rows)
sheet = Image.new('RGB', (W, sum(r.height for r in rows)), '#f4f2ef'); y = 0
for r in rows:
    sheet.paste(r, (0, y)); y += r.height
sheet.save('out_r2/P1_三视角对照.jpg', quality=88)
tiles = []
for n, lab in [('novel_front', '正视'), ('novel_left', '左视'), ('novel_right', '右视'), ('novel_leftback', '左后'), ('novel_rightback', '右后'), ('novel_top', '俯视')]:
    im = Image.open(f'{SHOTS}/{n}.png').convert('RGB').resize((456, 600), Image.LANCZOS); ImageDraw.Draw(im).text((16, 12), lab, fill='#333', font=font); tiles.append(im)
sheet = Image.new('RGB', (456 * 3, 600 * 2), '#fff')
for i, t in enumerate(tiles):
    sheet.paste(t, ((i % 3) * 456, (i // 3) * 600))
sheet.save('out_r2/P1_参考图之外视角.jpg', quality=88); print('ok')
