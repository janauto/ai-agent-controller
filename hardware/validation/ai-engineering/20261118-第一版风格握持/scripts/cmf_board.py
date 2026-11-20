"""胖握把示范版 CMF 说明板：Rhino 彩现截图 2×2 + 每个零件的颜色 / 材料 / 工艺 + 尺寸对比。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python cmf_board.py [--var v1|v2]（要 PIL）
  v1 → out/rhino/胖握把示范_CMF说明板.png（图 render_fatgrip/、核对 胖握把_核对.json）
  v2 → out/rhino/胖握把示范v2_CMF说明板.png（图 render_fatgrip_v2/、核对 胖握把v2_核对.json），另出 v1/v2 同机位对比图
  orig → out/rhino/原版_CMF说明板.png（图 render_v03k/；尺寸取 胖握把_核对.json 里的第一版数），另出原版 / v1 / v2 三版同比例对比
  ball → out/rhino/球形手柄_CMF说明板.png（图 render_ball/、核对 球形手柄_核对.json），另出原版 / v1 / v2 / 球形四版同比例对比
"""
import sys, json, glob, pathlib
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent; OUT = HERE.parent / 'out' / 'rhino'
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'
font = lambda s, b=False: ImageFont.truetype(FONT, s, index=1 if b else 0)
INK, MUTED, BG = (32, 35, 40), (110, 115, 122), (246, 246, 244)
VAR = sys.argv[sys.argv.index('--var') + 1] if '--var' in sys.argv else 'v1'
SUF = '' if VAR in ('v1', 'orig') else VAR
rep = json.loads((OUT / ('球形手柄_核对.json' if VAR == 'ball' else f'胖握把{SUF}_核对.json')).read_text())
if VAR == 'orig':                                  # 原版尺寸：核对里的 orig 一列
    rep = dict(rep, size_mm=dict(fat=rep['size_mm']['orig'], orig=rep['size_mm']['orig']),
               girth_mm={k: dict(fat=v['orig'], orig=v['orig']) for k, v in rep['girth_mm'].items()})
rep1 = json.loads((OUT / '胖握把_核对.json').read_text())
CMF = [
    ('#cfd1d4', '前壳', '云雾白', 'PC/ABS', '细砂纹 VDI 21 + 哑光 UV 漆（约 6 GU）'),
    ('#3d4045', '后壳（握持面）', '石墨灰', 'PC + 软触感涂层', '肤感哑光，防滑、耐汗'),
    ('#dbbd8c', '分模装饰环', '香槟金', '6063 铝', '阳极氧化 + 细拉丝'),
    ('#0a0b0d', '键帽 L / R / V / S', '曜石黑', 'PC', '高光喷涂 + 镭雕符号'),
]
if VAR == 'orig':
    CMF = [c for c in CMF if c[1] != '分模装饰环']
W, H = 2600, 1500
im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
TITLE = {'v1': '胖握把示范版 · CMF', 'v2': '胖握把示范版 · CMF（v2：握把再胖一圈）', 'orig': '原版 · 第一版改键位 · CMF', 'ball': '球形手柄示范 · CMF（几乎整个变成球）'}[VAR]
SUB = ('只留第一版头顶键面（L/R 键与键孔原样），往下整个做成真球面，背面 V/S 键贴在球面上。Rhino 8 彩现截图，与前几版同一套材质和灯光。' if VAR == 'ball' else
       '第一版外形，键位改为头顶 L/R、背面 V/S（MD V0.3K，板厚 1.6）。Rhino 8 彩现模式截图，与胖握把示范同一套材质和灯光。' if VAR == 'orig' else
       '第一版头部原样，握把做胖；键位同第一版改键位（头顶 L/R、背面 V/S）。Rhino 8 彩现模式截图：PBR 材质 + 三点光 + 投影地面。')
d.text((50, 36), TITLE, font=font(46, True), fill=INK)
d.text((50, 104), SUB, font=font(24), fill=MUTED)
files = sorted(glob.glob(str(OUT / {'v1': 'render_fatgrip', 'v2': 'render_fatgrip_v2', 'orig': 'render_v03k', 'ball': 'render_ball'}[VAR] / '0*.png')))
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
lines = [('外形', f"{s['fat'][0]:.0f} × {s['fat'][1]:.0f} × {s['fat'][2]:.0f} mm（第一版 {s['orig'][0]:.0f} × {s['orig'][1]:.0f} × {s['orig'][2]:.0f}）"),
         ('球', f"R {rep['sphere']['R']:.1f}，球径约 {2 * rep['sphere']['R']:.0f} mm；底部站立面直径 {2 * rep['sphere']['r_base']:.0f} mm"),
         ('赤道周长', f"{g['y55']['fat']:.0f} mm（第一版握把 {g['y38']['orig']:.0f}–{g['y20']['orig']:.0f}，v2 约 204）"),
         ('头顶键面', '同第一版（L/R 键帽、传力件、键孔不动）'),
         ('装入', '主板、器件、电池、扬声器、马达都在壳内，不碰壳壁')] if VAR == 'ball' else [('外形', f"{s['fat'][0]:.0f} × {s['fat'][1]:.0f} × {s['fat'][2]:.0f} mm"), ('握把周长', f"{g['y38']['fat']:.0f}–{g['y20']['fat']:.0f} mm"),
         ('颈部周长', f"{g['y74']['fat']:.0f} mm"), ('头部周长', f"{g['y100']['fat']:.0f} mm")] if VAR == 'orig' else [
    ('外形', f"{s['fat'][0]:.0f} × {s['fat'][1]:.0f} × {s['fat'][2]:.0f} mm（第一版 {s['orig'][0]:.0f} × {s['orig'][1]:.0f} × {s['orig'][2]:.0f}）"),
    ('握把周长', f"{g['y20']['fat']:.0f}–{g['y38']['fat']:.0f} mm（第一版 {g['y38']['orig']:.0f}–{g['y20']['orig']:.0f}）"),
    ('颈部周长', f"{g['y74']['fat']:.0f} mm（第一版 {g['y74']['orig']:.0f}）"),
] + ([] if VAR == 'v1' else [('比 v1', f"最胖处 {rep1['size_mm']['fat'][0]:.0f} → {s['fat'][0]:.0f} mm，握把周长再加 {g['y38']['fat'] - rep1['girth_mm']['y38']['fat']:.0f} mm")]) + [
    ('头部', f"原样（周长 {g['y100']['fat']:.0f}，两版相同）"),
    ('装入', '主板、器件、电池、扬声器、马达都在壳内，不碰壳壁'),
]
for k, v in lines:
    d.text((x, y), k, font=font(23, True), fill=INK); d.text((x + 130, y), v, font=font(23), fill=INK); y += 44
y += 16
NOTES = (('示范外形：内部支架、柱位、键座、传力没有跟着做；背面 V/S 键离内部开关约 40 mm，', '球径约 114 mm，比垒球（约 97 mm）还大，单手握不拢，只能抓住上半部。') if VAR == 'ball' else
         ('背面 V/S 键左右的 4 个小圆点是现模型的问题：', '键座螺钉导孔按键中心切平面定深，背面是鼓的，导孔打穿了外壁，待修。') if VAR == 'orig' else
         ('示范外形：内部支架、柱位、键座、传力没有跟着做；', f"握把最胖处约 {s['fat'][0]:.0f} mm，比常见手持握把粗，实际手感要打白模试握。"))
for t in NOTES:
    d.text((x, y), t, font=font(21), fill=(170, 80, 40)); y += 36
p = OUT / ('原版_CMF说明板.png' if VAR == 'orig' else '球形手柄_CMF说明板.png' if VAR == 'ball' else f'胖握把示范{SUF}_CMF说明板.png'); im.save(p); print(p)
if VAR == 'orig':                                 # 原版 / v1 / v2 三版同比例（固定机位，不自动缩放）
    r1 = json.loads((OUT / '胖握把_核对.json').read_text()); r2 = json.loads((OUT / '胖握把v2_核对.json').read_text())
    sz = {'orig': (r1['size_mm']['orig'], r1['girth_mm']['y38']['orig']), 'v1': (r1['size_mm']['fat'], r1['girth_mm']['y38']['fat']),
          'v2': (r2['size_mm']['fat'], r2['girth_mm']['y38']['fat'])}
    cw, ch = 560, 672
    C = Image.new('RGB', (cw * 6 + 120, ch + 190), BG); dc = ImageDraw.Draw(C)
    dc.text((40, 28), '原版 / 胖握把 v1 / v2 · 同一比例尺（固定机位，不自动缩放）', font=font(40, True), fill=INK)
    k = 0
    for view, vlab in (('侧面', '侧面'), ('前三分之四', '前 3/4')):
        for tag, lab in (('orig', '原版'), ('v1', 'v1'), ('v2', 'v2')):
            x0 = 40 + k * (cw + 6)
            C.paste(Image.open(OUT / 'render_compare' / f'{tag}_{view}.png').convert('RGB').resize((cw, ch)), (x0, 96))
            (sx, _, sz_), gg = sz[tag]
            dc.text((x0 + 8, 104 + ch), f"{lab} · {vlab}", font=font(22, True), fill=INK)
            dc.text((x0 + 8, 136 + ch), f"最胖 {sx:.0f}×{sz_:.0f} mm · 握把周长 {gg:.0f}", font=font(20), fill=MUTED)
            k += 1
    pc = OUT / '原版_v1_v2_同比例对比.png'; C.save(pc); print(pc)
if VAR == 'v2':                                   # v1 / v2 同机位对比
    pairs = [('04_侧面轮廓', '侧面'), ('01_前三分之四', '前 3/4')]
    cw, ch = 760, 570
    C = Image.new('RGB', (cw * 4 + 100, ch + 200), BG); dc = ImageDraw.Draw(C)
    dc.text((40, 30), '胖握把 v1 / v2 对比（同一机位，头部相同）', font=font(40, True), fill=INK)
    k = 0
    for nm, lab in pairs:
        for tag, d_, rp in (('v1', 'render_fatgrip', rep1), (VAR, 'render_fatgrip_' + VAR, rep)):
            x0 = 40 + k * (cw + 6)
            C.paste(Image.open(OUT / d_ / f'{nm}.png').convert('RGB').resize((cw, ch)), (x0, 100))
            dc.text((x0 + 10, 110 + ch), f"{tag} · {lab} · 最胖 {rp['size_mm']['fat'][0]:.0f} mm · 握把周长 {rp['girth_mm']['y38']['fat']:.0f}", font=font(22), fill=INK)
            k += 1
    pc = OUT / f'胖握把_v1_{VAR}_对比.png'; C.save(pc); print(pc)
if VAR == 'ball':                                 # 原版 / v1 / v2 / 球形四版同比例（固定机位，不自动缩放）
    r1 = json.loads((OUT / '胖握把_核对.json').read_text()); r2 = json.loads((OUT / '胖握把v2_核对.json').read_text())
    sz = {'orig': (r1['size_mm']['orig'], f"握把周长 {r1['girth_mm']['y38']['orig']:.0f}"), 'v1': (r1['size_mm']['fat'], f"握把周长 {r1['girth_mm']['y38']['fat']:.0f}"),
          'v2': (r2['size_mm']['fat'], f"握把周长 {r2['girth_mm']['y38']['fat']:.0f}"), 'ball': (rep['size_mm']['fat'], f"赤道周长 {rep['girth_mm']['y55']['fat']:.0f}")}
    cw, ch = 520, 624
    C = Image.new('RGB', (cw * 4 + 100, (ch + 110) * 2 + 120), BG); dc = ImageDraw.Draw(C)
    dc.text((40, 28), '原版 / 胖握把 v1 / v2 / 球形 · 同一比例尺（固定机位，不自动缩放）', font=font(40, True), fill=INK)
    for row, (view, vlab) in enumerate((('侧面', '侧面'), ('前三分之四', '前 3/4'))):
        for k, (tag, lab, d_) in enumerate((('orig', '原版', 'render_compare'), ('v1', '胖握把 v1', 'render_compare'), ('v2', '胖握把 v2', 'render_compare'), ('ball', '球形', 'render_ball'))):
            x0 = 40 + k * (cw + 6); y0 = 100 + row * (ch + 110)
            C.paste(Image.open(OUT / d_ / f'{tag}_{view}.png').convert('RGB').resize((cw, ch)), (x0, y0))
            (sx, _, sz_), gg = sz[tag]
            dc.text((x0 + 8, y0 + ch + 8), f"{lab} · {vlab}", font=font(22, True), fill=INK)
            dc.text((x0 + 8, y0 + ch + 40), f"最胖 {sx:.0f}×{sz_:.0f} mm · {gg} mm", font=font(20), fill=MUTED)
    pc = OUT / '原版_v1_v2_球形_同比例对比.png'; C.save(pc); print(pc)
