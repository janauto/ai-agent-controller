"""胖握把示范版 CMF 说明板：Rhino 彩现截图 2×2 + 每个零件的颜色 / 材料 / 工艺 + 尺寸对比。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python cmf_board.py（要 PIL）→ out/rhino/胖握把示范_CMF说明板.png
输入：out/rhino/render_fatgrip/0*.png（rhino_render.py 出的图）、out/rhino/胖握把_核对.json（build_fatgrip_demo.py 的核对）。
"""
import json, glob, pathlib
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent; OUT = HERE.parent / 'out' / 'rhino'
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'
font = lambda s, b=False: ImageFont.truetype(FONT, s, index=1 if b else 0)
INK, MUTED, BG = (32, 35, 40), (110, 115, 122), (246, 246, 244)
rep = json.loads((OUT / '胖握把_核对.json').read_text())
CMF = [
    ('#cfd1d4', '前壳', '云雾白', 'PC/ABS', '细砂纹 VDI 21 + 哑光 UV 漆（约 6 GU）'),
    ('#3d4045', '后壳（握持面）', '石墨灰', 'PC + 软触感涂层', '肤感哑光，防滑、耐汗'),
    ('#dbbd8c', '分模装饰环', '香槟金', '6063 铝', '阳极氧化 + 细拉丝'),
    ('#0a0b0d', '键帽 L / R / V / S', '曜石黑', 'PC', '高光喷涂 + 镭雕符号'),
]
W, H = 2600, 1500
im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
d.text((50, 36), '胖握把示范版 · CMF', font=font(46, True), fill=INK)
d.text((50, 104), '第一版头部原样，握把做胖；键位同第一版改键位（头顶 L/R、背面 V/S）。Rhino 8 彩现模式截图：PBR 材质 + 三点光 + 投影地面。', font=font(24), fill=MUTED)
files = sorted(glob.glob(str(OUT / 'render_fatgrip' / '0*.png')))
labels = ['前 3/4', '背面 3/4（V/S 键、扬声器孔）', '顶面（L/R 键）', '侧面轮廓']
tw, th = 800, 600
for i, (f, lab) in enumerate(zip(files, labels)):
    x0, y0 = 50 + (i % 2) * (tw + 20), 160 + (i // 2) * (th + 50)
    im.paste(Image.open(f).convert('RGB').resize((tw, th)), (x0, y0))
    d.text((x0 + 8, y0 + th + 8), lab, font=font(22), fill=MUTED)
x = 50 + 2 * (tw + 20) + 40; y = 170
d.text((x, y), '颜色 · 材料 · 工艺', font=font(32, True), fill=INK); y += 64
for hexc, part, color, mat, fin in CMF:
    c = tuple(int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    d.rounded_rectangle([x, y, x + 86, y + 86], radius=12, fill=c, outline=(200, 200, 200), width=2)
    d.text((x + 110, y - 2), part, font=font(26, True), fill=INK)
    d.text((x + 110, y + 34), f'{color} · {mat}', font=font(23), fill=INK)
    d.text((x + 110, y + 66), fin, font=font(21), fill=MUTED)
    y += 128
y += 10
d.line([(x, y), (W - 60, y)], fill=(220, 220, 220), width=2); y += 26
g = rep['girth_mm']; s = rep['size_mm']
lines = [
    ('外形', f"{s['fat'][0]:.0f} × {s['fat'][1]:.0f} × {s['fat'][2]:.0f} mm（第一版 {s['orig'][0]:.0f} × {s['orig'][1]:.0f} × {s['orig'][2]:.0f}）"),
    ('握把周长', f"{g['y20']['fat']:.0f}–{g['y38']['fat']:.0f} mm（第一版 {g['y38']['orig']:.0f}–{g['y20']['orig']:.0f}）"),
    ('颈部周长', f"{g['y74']['fat']:.0f} mm（第一版 {g['y74']['orig']:.0f}）"),
    ('头部', f"原样（周长 {g['y100']['fat']:.0f}，两版相同）"),
    ('装入', '主板、器件、电池、扬声器、马达都在壳内，不碰壳壁'),
]
for k, v in lines:
    d.text((x, y), k, font=font(23, True), fill=INK); d.text((x + 130, y), v, font=font(23), fill=INK); y += 44
y += 16
for t in ('示范外形：内部支架、柱位、键座、传力没有跟着做；', '握把最胖处约 57 mm，比常见手持握把粗，实际手感要打白模试握。'):
    d.text((x, y), t, font=font(21), fill=(170, 80, 40)); y += 36
p = OUT / '胖握把示范_CMF说明板.png'; im.save(p); print(p)
