"""带线开关的键座方案图（概念，真实比例）：开关已经焊好杜邦线、线的另一头焊在主板上，不能再穿孔。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python seat_concept.py（要 PIL）→ out/seat/键座方案-带线开关.png
尺寸：SKHLAJA010 本体 6.0×3.5×3.5、按杆 3.0×1.5 高 0.8、两脚距 6.5、脚截面 0.5×0.8、安装面下脚长 3.5（目录）；
键帽叠层沿用 E1-A MD R1（空程 0.05、止挡 0.30、行程 0.25）。焊点大小、线径是假设值，图上标明，等实测替换。
以前键 L/R 为例（开关横放，两只脚沿 u 排开）；后键 V/S 开关竖放，同一做法转 90°。
"""
import pathlib
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / 'out' / 'seat'
OUT.mkdir(parents=True, exist_ok=True)
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def font(sz, bold=False):
    return ImageFont.truetype(FONT, sz, index=1 if bold else 0)


BG = (252, 252, 250); INK = (34, 38, 44); MUTED = (104, 110, 118); ACC = (206, 80, 30)
C = dict(wall=(170, 176, 184), cap=(236, 235, 230), sw=(52, 56, 62), stem=(150, 156, 164), seat=(222, 213, 196),
         seat2=(200, 188, 166), lead=(196, 200, 206), joint=(150, 154, 160), sig=(205, 60, 50), gnd=(40, 44, 50),
         pcb=(46, 110, 72), shim=(226, 160, 40), tab=(232, 120, 60))

S_IN, S_FL, S_PL, S_STEM, S_MF, S_POST = -1.8, -2.6, -3.0, -3.05, -7.35, -7.05
PT = 1.2                       # 开关下面键座板局部减薄到 1.2（原 1.6），背后多 0.4
S_PB = S_MF - PT
LEAD_END = S_MF - 3.5          # 目录：安装面下脚长 3.5
JOINT_D, WIRE_D = 1.6, 1.4     # 假设：焊点直径、杜邦线外径
SLOT_W = 1.6                   # 开口槽宽（只过脚；焊点若在板厚范围内要加宽）
POST_U, POST_W = 4.7, 2.9      # 止挡柱外移到 u=±4.7，让开槽
PU, PW = 6.0, 4.4              # 键座板这一段的半宽（u）、半高（w）
GAP_R, GAP_L = 4.15, 2.8       # E1-A：键座板（1.6）背面到主板 B 面，R / L 键中心（key_wiring.json）


def label(d, x, y, side, ty, txt, col=INK, sz=19, W=900, m=24):
    """标注贴页边：side='L' 文字左对齐在左页边，'R' 右对齐在右页边；引线从锚点连到文字近端。"""
    w = d.textlength(txt, font=font(sz))
    tx = m if side == 'L' else W - m - w
    ex = tx + w + 6 if side == 'L' else tx - 6
    d.line([(x, y), (ex, ty)], fill=col, width=1)
    d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=col)
    d.text((tx, ty - sz * 0.65), txt, font=font(sz), fill=col)


def section(W=900, H=900, sc=36.0):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    ox, oy = W / 2, 70
    P = lambda u, s: (ox + u * sc, oy - s * sc)

    def rect(u0, s0, u1, s1, col, outline=INK, w=2):
        a, b = P(u0, s1), P(u1, s0)
        d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], fill=col, outline=outline, width=w)

    rect(-8.0, S_IN, -5.15, 0, C['wall']); rect(5.15, S_IN, 8.0, 0, C['wall'])
    rect(-5.0, S_IN, 5.0, 0, C['cap']); rect(-6.0, S_FL, 6.0, S_IN, C['cap']); rect(-1.2, S_PL, 1.2, S_FL, C['cap'])
    for su in (-POST_U, POST_U):                     # 止挡柱在 w=±2.9，不在剖面上：虚框
        a, b = P(su - 0.5, S_FL), P(su + 0.5, S_POST)
        for x0, x1, y0, y1 in ((a[0], a[0], a[1], b[1]), (b[0], b[0], a[1], b[1]), (a[0], b[0], b[1], b[1])):
            n = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) // 10))
            for i in range(0, n, 2):
                d.line([(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n), (x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n)], fill=MUTED, width=2)
    rect(-3.0, S_MF, 3.0, S_MF + 3.5, C['sw']); rect(-1.5, S_MF + 3.5, 1.5, S_STEM, C['stem'])
    # 键座板：剖面过两只脚（w=0），开口槽在脚处把板切开
    g0, g1 = 3.25 - SLOT_W / 2, 3.25 + SLOT_W / 2
    for u0, u1, s0 in ((-PU, -g1, S_MF - 1.6), (-g0, g0, S_PB), (g1, PU, S_MF - 1.6)):
        rect(u0, s0, u1, S_MF, C['seat'])
    for sg, col in ((-1, C['sig']), (1, C['gnd'])):
        u = sg * 3.25
        rect(u - 0.25, LEAD_END, u + 0.25, S_MF + 1.0, C['lead'])
        cx, cy = P(u, LEAD_END + 0.55); r = JOINT_D / 2 * sc
        a, b = P(u, LEAD_END + 0.55 + WIRE_D / 2), P(sg * 7.6, LEAD_END + 0.55 - WIRE_D / 2)
        d.rectangle([min(a[0], b[0]), a[1], max(a[0], b[0]), b[1]], fill=col, outline=INK, width=1)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=C['joint'], outline=INK, width=2)
    yp = S_PB - (GAP_R + 0.4)
    a, b = P(-8.0, yp), P(8.0, yp - 1.6)
    d.rectangle([a[0], a[1], b[0], b[1]], fill=C['pcb'])
    # 背后间隙标尺（右侧）
    x = P(8.6, 0)[0]; y0 = P(0, S_PB)[1]; y1 = P(0, yp)[1]
    d.line([(x, y0), (x, y1)], fill=ACC, width=2)
    for yy in (y0, y1):
        d.line([(x - 8, yy), (x + 8, yy)], fill=ACC, width=2)
    d.text((x + 14, (y0 + y1) / 2 - 44), f'板背到主板\nR 键约 {GAP_R + 0.4:.1f}\nL 键约 {GAP_L + 0.4:.1f}', font=font(18), fill=ACC)
    Y = lambda s_: P(0, s_)[1]
    label(d, *P(-6.6, -0.9), 'L', Y(0.9), '壳壁')
    label(d, *P(0.0, -0.9), 'R', Y(0.9), '键帽（浮在开口里）')
    label(d, *P(0.6, S_PL + 0.05), 'R', Y(-2.4), '压柱，离按杆 0.05')
    label(d, *P(-POST_U, -4.8), 'L', Y(-4.0), '止挡柱（剖面后面）', MUTED)
    label(d, *P(1.8, -5.6), 'R', Y(-4.4), '开关 SKHLAJA010')
    label(d, *P(-1.6, S_MF - 0.6), 'L', Y(-6.4), '开关下面减薄到 1.2')
    label(d, *P(3.9, S_MF - 0.8), 'R', Y(-6.9), '开口槽（脚从这里进）')
    label(d, *P(-3.25, LEAD_END + 0.55), 'L', Y(-11.6), f'焊点（假设 φ{JOINT_D}）')
    label(d, *P(6.5, LEAD_END + 0.55), 'R', Y(-15.4), f'杜邦线（假设 φ{WIRE_D}）')
    label(d, *P(-5.5, yp - 0.8), 'L', Y(yp - 2.4), '主板 B 面', C['pcb'])
    need = (S_PB - LEAD_END) + JOINT_D / 2 + WIRE_D / 2
    d.text((24, H - 104), '剖面 A-A：过键中心、沿两只脚的方向，真实比例（前键 R）。', font=font(19), fill=MUTED)
    d.text((24, H - 74), f'按目录脚长，板背以外要约 {need:.1f}：脚 {S_PB - LEAD_END:.1f} + 焊点半径 + 线径一半。', font=font(19), fill=INK)
    d.text((24, H - 44), f'R 键够；L 键只有约 {GAP_L + 0.4:.1f}，不够——要看你实际焊点离开关多远。', font=font(19), fill=ACC)
    return im


def plan(W=900, H=900, sc=32.0):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    ox, oy = W / 2 + 10, 360
    P = lambda u, w: (ox + u * sc, oy - w * sc)

    def box(u0, w0, u1, w1, col, outline=INK, wd=2):
        a, b = P(u0, w1), P(u1, w0)
        d.rectangle([a[0], a[1], b[0], b[1]], fill=col, outline=outline, width=wd)

    box(-PU, -PW, PU, PW, C['seat'])
    for sg in (-1, 1):                               # 两条槽朝同一侧（−w）开到板边
        box(sg * 3.25 - SLOT_W / 2, -PW - 0.05, sg * 3.25 + SLOT_W / 2, 0.45, BG, outline=INK)
    iw = 3.7 / 2
    box(-3.3, iw, 3.3, iw + 0.6, C['seat2'])         # 背墙（+w）：推到底的止点
    for sg in (-1, 1):                               # 两端挡块：在脚旁边，限 u 向
        box(sg * 3.1, 0.55, sg * 3.1 + sg * 0.6, iw + 0.6, C['seat2']) if sg > 0 else box(-3.7, 0.55, -3.1, iw + 0.6, C['seat2'])
    box(-1.6, -iw - 0.9, 1.6, -iw - 0.1, C['tab'])   # 卡舌（−w）：推进去后弹起来挡住
    for su in (-1, 1):
        for sw_ in (-1, 1):
            box(su * POST_U - 0.5, sw_ * POST_W - 0.5, su * POST_U + 0.5, sw_ * POST_W + 0.5, None, outline=MUTED)
    a, b = P(-3.0, iw), P(3.0, -iw)                  # 开关本体（虚线）
    for x0, y0, x1, y1 in ((a[0], a[1], b[0], a[1]), (a[0], b[1], b[0], b[1]), (a[0], a[1], a[0], b[1]), (b[0], a[1], b[0], b[1])):
        n = int(max(abs(x1 - x0), abs(y1 - y0)) // 9)
        for i in range(0, n, 2):
            d.line([(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n), (x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n)], fill=INK, width=2)
    box(-2.5, -iw, 2.5, iw, None, outline=C['shim'], wd=3)
    for sg in (-1, 1):
        box(sg * 3.25 - 0.25, -0.4, sg * 3.25 + 0.25, 0.4, C['lead'])
    ax, ay = P(0, -PW - 1.6); bx, by = P(0, -iw - 1.2)
    d.line([(ax, ay), (bx, by)], fill=ACC, width=4); d.polygon([(bx, by - 2), (bx - 10, by + 16), (bx + 10, by + 16)], fill=ACC)
    d.text((ax + 14, ay - 6), '开关从这一侧推进去', font=font(20), fill=ACC)
    Y = lambda w_: P(0, w_)[1]
    label(d, *P(-3.25, -2.5), 'L', Y(-3.4), f'开口槽 {SLOT_W} 宽，两条同向开到板边')
    label(d, *P(0, iw + 0.3), 'R', Y(PW + 1.2), '背墙：推到底就停')
    label(d, *P(3.4, 1.2), 'R', Y(1.2), '端挡块：管左右')
    label(d, *P(1.0, -iw - 0.5), 'R', Y(-iw - 1.2), '卡舌：弹起挡住，不往外退')
    label(d, *P(-POST_U, POST_W), 'L', Y(PW + 1.2), '止挡柱落点 ×4（外移到 ±4.7）', MUTED)
    label(d, *P(-2.2, 1.2), 'L', Y(1.0), '垫片 5×3.5（照旧可加）', C['shim'])
    d.text((24, H - 104), '俯视：从键帽这一侧看键座板（一颗前键）。虚线是开关本体 6.0×3.5。', font=font(19), fill=MUTED)
    d.text((24, H - 74), '加垫片：镊子压下卡舌，开关连线一起退出来，垫好再推回去，不用拆焊。', font=font(19), fill=INK)
    d.text((24, H - 44), '原来的 φ1.25 卡脚孔取消；后键 V/S 开关竖放，整个转 90° 同样做。', font=font(19), fill=INK)
    return im


def steps(W=1800, H=470):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    d.text((24, 18), '带线的装配顺序（主板和四颗开关已经连成一串，整串一起装）', font=font(24, True), fill=INK)
    lines = [
        '1  前壳正面朝下放平，L/R 键帽从壳里放进开口。主板放在前壳旁边，由 L/R 的线连着。',
        '2  L/R 开关连线一起推进前键座板的定位框，卡舌弹起；键座板盖上，两颗 M2×5 锁上（不要拧死）。',
        '3  试按 L/R：万用表夹在主板 J5、J6 的两个焊盘上（松手时可能显示一个阻值，不响就行）。不合格就松开键座板，退出开关加垫片或修压柱。',
        '4  后盖：V/S 键帽放进开口，V/S 开关推进后键座板，锁上；同样在 J7、J8 上试按。',
        '5  主板锁到后盖的三根柱子上，装电池、扬声器、马达。',
        '6  L/R 的线顺进前壳里的走线槽，确认线不压在分模缝、卡扣和螺钉柱上，再沿板法线推入后盖、锁底面 M2；合盖后四键再按一遍。',
    ]
    y = 64
    for ln in lines:
        d.text((24, y), ln, font=font(21), fill=INK); y += 40
    d.text((24, y + 14), '要你量了才能定：每一路线长（焊盘到开关）、杜邦线外径、插头壳还在不在、焊点离开关底面多远、焊点大小。',
           font=font(20), fill=ACC)
    d.text((24, y + 48), '线长决定走线槽怎么画、多出来的线盘在哪；天线在主板顶端，线要离它 15 以上，不能盘进头部。', font=font(20), fill=MUTED)
    return im


if __name__ == '__main__':
    a, b, c = section(), plan(), steps()
    sheet = Image.new('RGB', (a.width + b.width, 110 + a.height + c.height), BG)
    d = ImageDraw.Draw(sheet)
    d.text((24, 20), '键座改法：开关已焊线 → 改成侧推式定位框', font=font(34, True), fill=INK)
    d.text((24, 68), '键帽、压柱、空程 0.05、止挡 0.30 都不变；只把「卡脚插 φ1.25 孔」改成「开关连线从侧面推进定位框、卡舌挡住」。概念图，未建模、未打样。',
           font=font(20), fill=MUTED)
    sheet.paste(a, (0, 110)); sheet.paste(b, (a.width, 110)); sheet.paste(c, (0, 110 + a.height))
    d.line([(a.width, 120), (a.width, 110 + a.height - 10)], fill=(220, 222, 224), width=2)
    p = OUT / '键座方案-带线开关.png'
    sheet.save(p)
    print(p, sheet.size)
