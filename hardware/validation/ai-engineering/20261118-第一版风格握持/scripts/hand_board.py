"""握持误差说明板：Rhino 彩现截图（总览 + 三版背面近景带手 / 隐藏手只看落点 + 拇指近景）+ 误差数字。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python hand_board.py <hand_report.json>（要 PIL）
图读 out/rhino/render_hand/，出 out/rhino/握持误差场景_说明板.png。
"""
import sys, json, pathlib
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent; OUT = HERE.parent / 'out' / 'rhino'; R = OUT / 'render_hand'
rep = json.loads(pathlib.Path(sys.argv[1]).read_text())
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'
font = lambda s, b=False: ImageFont.truetype(FONT, s, index=1 if b else 0)
INK, MUTED, BG, RED, WARN = (32, 35, 40), (110, 115, 122), (246, 246, 244), (196, 40, 30), (170, 80, 40)
W, H = 2900, 2330
im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
d.text((50, 34), '握持误差场景 · 同一只真实右手握原版 / 胖握把 v1 / v2', font=font(46, True), fill=INK)
d.text((50, 102), '手模是带骨骼的真实右手网格（手长约 185 mm），按关节摆姿势：四指逐节合拢到贴住机身，拇指翻过头顶按键；按距离场核对零穿模。',
       font=font(24), fill=MUTED)
d.text((50, 138), '红点 = V/S 键帽中心　蓝圈 = 指腹自然落点　红线 = 沿外形从键到落点（长度就是误差）。Rhino 8 彩现截图，CMF 同前。', font=font(24), fill=MUTED)


def paste(name, box, label=None):
    x0, y0, w, h = box
    im.paste(Image.open(R / f'{name}.png').convert('RGB').resize((w, h)), (x0, y0))
    if label:
        d.text((x0 + 8, y0 + h + 8), label, font=font(22, True), fill=INK)


paste('01_总览_正面', (50, 190, 1330, 760), '总览 · 从持握者这一侧看（正面朝自己）')
paste('02_总览_背面', (1400, 190, 1330, 760), '总览 · 背面（四指与 V/S 键）')
VK = ['orig', 'v1', 'v2']
cw, ch = 900, 560
for i, vk in enumerate(VK):
    v = rep['versions'][vk]
    paste(f'1{i}_{vk}_背面_带手', (50 + i * (cw + 15), 1010, cw, ch), f"{v['label']} · 背面近景")
for i, vk in enumerate(VK):
    x0 = 50 + i * (cw + 15); y = 1620; v = rep['versions'][vk]
    paste(f'2{i}_{vk}_背面_隐藏手', (x0, y, 330, 206))
    paste(f'3{i}_{vk}_拇指', (x0, y + 216, 330, 206))
    tx = x0 + 350
    d.text((tx, y - 4), f"{v['label']}", font=font(24, True), fill=INK); y += 40
    for fn in ('中指', '无名指'):
        f = v['fingers'][fn]; a = f['arc_mm']
        state = f"过头 {-a:.0f} mm" if a < 0 else f"差 {a:.0f} mm 没够到"
        d.text((tx, y), f"{fn}→{f['key']}：沿外形{state}", font=font(22, True), fill=RED if abs(a) > 8 else INK); y += 32
        d.text((tx, y), f"　高度差 {f['dy_mm']:+.0f} mm　直线 {f['dist_mm']:.0f} mm", font=font(21), fill=INK); y += 34
    sz = v['sizes']
    if sz:
        d.text((tx, y), f"小手 ×0.92：中指 {sz['x0.92']['中指']['arc_mm']:+.0f}　无名指 {sz['x0.92']['无名指']['arc_mm']:+.0f} mm", font=font(20), fill=MUTED); y += 30
        d.text((tx, y), f"大手 ×1.08：中指 {sz['x1.08']['中指']['arc_mm']:+.0f}　无名指 {sz['x1.08']['无名指']['arc_mm']:+.0f} mm", font=font(20), fill=MUTED); y += 34
    t = v['thumb']; p = v['placement']
    d.text((tx, y), f"拇指按 {t['key']} 键（指腹离键心 {t['pad_to_key_mm']:.1f} mm）" + ('' if t['reached'] else '，没按到'), font=font(20), fill=INK if t['reached'] else WARN); y += 30
    d.text((tx, y), f"手绕握把转 {p['phi_deg']:.0f}°　食指根高 {p['index_mcp_y']:.0f} mm", font=font(20), fill=MUTED); y += 30
    d.text((tx, y), f"穿模 {v['penetration']['final_mm']:.1f} mm　皮肤压平 ≤ {v['penetration']['skin_flattened_mm']:.1f} mm", font=font(20), fill=MUTED); y += 30
    d.text((tx, y), f"右手自检 {'通过' if v['right_hand'] else '不通过'}", font=font(20), fill=MUTED)
y = 2150
d.line([(50, y - 16), (W - 50, y - 16)], fill=(220, 220, 220), width=2)
NOTES = [
    ('怎么读', '沿外形：负 = 指腹绕过键头了，正 = 还没绕到；高度差 = 指腹高度减键中心高度。这里是「手自然握住、不刻意找键」时差多少，真实使用会转机身、挪手去找。'),
    ('前提', '中指按 V、无名指按 S；三版同一握法：掌面贴握把右前侧（转 20°）、食指根贴在头部外扩下面、拇指按头顶 R 键；手模不做软组织大变形，压进去的皮肤推回表面按「压平」处理。'),
    ('已知问题', '原版背面 V/S 键左右的小圆点是键座导孔打穿外壁（V0.3K 的问题，修法待定），不是手模带来的。'),
]
for k, t in NOTES:
    d.text((50, y), k, font=font(22, True), fill=INK); d.text((170, y), t, font=font(22), fill=WARN if k == '已知问题' else INK); y += 46
im.save(OUT / '握持误差场景_说明板.png'); print(OUT / '握持误差场景_说明板.png')
