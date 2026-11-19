"""Two new pictures for the 30-second 'AI in every step' segment.

c1-mini   : the handle part of the user's own sketch (left 30.5% of the ink: block, side line, finger arcs), lifted from
            the photo exactly like build_shell_pictures.sketch_lines(); nothing redrawn.
f05-puppet: the first-version PACK V0.3 shell (side silhouette from assembly-meshes.json) hanging on puppet strings,
            the blob at a laptop whose screen shows a cursor, a circled selection and a voice wave (no code), and an
            orange heart for the 'soul' (the page's single accent).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).parent))
from doodle import Doodle, ORANGE, WHITE  # noqa: E402
from build_shell_pictures import sketch_lines  # noqa: E402

JOB = Path(__file__).resolve().parents[1]
SRC, ART = JOB / 'inputs/source', JOB / 'inputs/art'


def save(name, line, colour, meta):
    line.save(ART / f'{name}-line.png')
    colour.save(ART / f'{name}-colour.png')
    (ART / f'{name}.geometry.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(name, line.size, meta.get('strokes', ''))


def sketch_mini():
    ink, box = sketch_lines()
    h, w = ink.shape
    keep = ink[:, :int(w * 0.305)]
    ys, xs = np.nonzero(keep)
    keep = keep[max(0, ys.min() - 10):ys.max() + 10, max(0, xs.min() - 10):xs.max() + 10]
    th = 440
    tw = int(keep.shape[1] * th / keep.shape[0])
    img = Image.fromarray(np.uint8(np.where(keep, 0, 255))).resize((tw, th), Image.LANCZOS)
    pad = 20
    W, H = tw + 2 * pad, th + 2 * pad
    line = np.full((H, W, 3), 255, np.uint8)
    line[pad:pad + th, pad:pad + tw][np.asarray(img) < 128] = 0
    save('c1-mini', Image.fromarray(line), Image.fromarray(line.copy()), {'photo_crop_px': [int(v) for v in box], 'kept_fraction': 0.305, 'size': [W, H]})


def shell_silhouette(height_px):
    data = {e['id']: e for e in json.loads((SRC / 'pack-v03-assembly-meshes.json').read_text())}
    parts = ['FRONT_SHELL', 'REAR_SHELL', 'KEY_LEFT_LINK', 'KEY_RIGHT_LINK', 'KEY_V_CAP', 'KEY_S_CAP']
    v = np.vstack([np.array(data[p]['vertices'], float) for p in parts])
    zmin, zmax, ymin, ymax = v[:, 2].min(), v[:, 2].max(), v[:, 1].min(), v[:, 1].max()
    k = height_px / (ymax - ymin)
    R = 2
    Wp, Hp = int((zmax - zmin) * k) + 40, height_px + 40
    lab = Image.new('L', (Wp * R, Hp * R), 0)
    dr = ImageDraw.Draw(lab)
    for p in parts:
        verts, faces = np.array(data[p]['vertices'], float), np.array(data[p]['faces'], int)
        for t in verts[faces]:
            dr.polygon([((20 + (q[2] - zmin) * k) * R, (20 + (ymax - q[1]) * k) * R) for q in t], fill=255)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    cs = plt.contour(ndimage.gaussian_filter((np.asarray(lab) > 0).astype(float), 1.5), levels=[0.5])
    seg = max(cs.allsegs[0], key=len) / R
    plt.close('all')
    return seg - 20, (Wp - 40, Hp - 40)


def puppet():
    W, H = 1126, 1000
    d = Doodle(W, H, seed=55, wobble=1.1, line=5.5)
    sil, (sw, sh) = shell_silhouette(560)
    ox, oy = 150, 330
    shell = sil + (ox, oy)
    # hang it slightly askew, like a limp marionette: rotate about the head's top centre
    pivot = np.array([shell[:, 0].mean(), shell[:, 1].min()])
    a = math.radians(-8)
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    shell = (shell - pivot) @ rot.T + pivot
    # puppet control: a small tilted cross bar just above; three thin strings tied to the head's back corner, its
    # front corner and the trigger, unevenly, so they read as strings and not as part of the body
    head = shell[shell[:, 1] < shell[:, 1].min() + 26]
    left, right = head[np.argmin(head[:, 0])], head[np.argmax(head[:, 0])]
    upper = shell[shell[:, 1] < shell[:, 1].min() + 0.35 * (shell[:, 1].max() - shell[:, 1].min())]
    trigger = upper[np.argmax(upper[:, 0] - 0.0 * upper[:, 1])]
    cx, cy = (left[0] + right[0]) / 2 + 20, 70
    t = math.radians(10)
    u, n = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
    c = np.array([cx, cy])
    d.path([tuple(c - u * 70), tuple(c + u * 70)], width=6)
    d.path([tuple(c - n * 40), tuple(c + n * 40)], width=6)
    for anchor, top in ((left, c - u * 66), (right, c + n * 38), (trigger, c + u * 66)):
        d.path([tuple(top), tuple(anchor)], width=2.6)
    # a stick arm reaches down from the top edge and holds the control: someone is pulling the strings
    d.path([(c[0] + 150, 0), (c[0] + 60, c[1] - 30), tuple(c + (16, -10))], width=5.2)
    d.circle(c[0] + 16, c[1] - 10, 15, fill=(0, 0, 0), width=4.5)
    d.path(shell[::2], closed=True)
    # laptop with a cursor, a circled selection and a short voice wave on its screen
    lx0, ly0, lx1, ly1 = 520, 470, 900, 720
    d.rect(lx0, ly0, lx1, ly1, r=14)
    d.polygon([(lx0 - 40, ly1 + 6), (lx1 + 40, ly1 + 6), (lx1 + 70, ly1 + 52), (lx0 - 70, ly1 + 52)])
    ax, ay = 580, 525
    d.polygon([(ax, ay), (ax, ay + 70), (ax + 18, ay + 54), (ax + 32, ay + 82), (ax + 44, ay + 76), (ax + 30, ay + 49), (ax + 54, ay + 47)], width=4)
    d.path([(730 + 85 * math.cos(t), 570 + 42 * math.sin(t)) for t in np.linspace(0.2, 2 * math.pi + 0.5, 30)], width=4.5)
    d.path([(600 + 10 * i, 668 - 24 * math.sin(i * 0.9) * (1 - abs(i - 13) / 14)) for i in range(27)], width=4)
    # the blob stands to the right of the laptop and points at the screen
    bx, by, r = 1010, 740, 70
    d.blob(bx, by, r, look=(-12, -6), arms=[[(bx - r * .92, by - r * .25), (bx - r * 1.45, by - r * .8), (lx1 - 20, ly0 + 120)],
                                           [(bx + r * .9, by + r * .1), (bx + r * 1.3, by + r * .45), (bx + r * .82, by + r * .75)]])
    # the soul: an orange heart between the laptop and the puppet, drawn last
    hx, hy, s = 455, 330, 44
    heart = [(hx + s * 16 * math.sin(t) ** 3 / 16, hy - s * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16)
             for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    d.polygon(heart, fill=ORANGE, width=5)
    line, colour = d.render()
    save('f05-puppet', line, colour, {'shell_px': [sw, sh], 'shell_origin': [ox, oy], 'laptop': [lx0, ly0, lx1, ly1], 'heart': [hx, hy],
                                      'strokes': sum(1 for op in d.ops if op[0] == 'stroke')})


def solder():
    """拼豆 page, v2: a window for the composited real footage with the blob pointing at it, and a 2 x 3 comparison
    that shares the steps (prepare the base, place to the pattern, heat to set): row A perler beads, row B soldering.
    One orange key item per cell (beads, flux dot, chip, hot plate top, the iron)."""
    W, H = 1126, 1180
    d = Doodle(W, H, seed=78, wobble=1.0, line=5.0)
    # top band: a computer monitor showing the real E24-R7 placement map, the footage window, an arrow between them
    mx0, my0, mx1, my1 = 20, 30, 560, 380
    d.rect(mx0, my0, mx1, my1, r=18, width=5.5)
    d.path([((mx0 + mx1) / 2, my1), ((mx0 + mx1) / 2, my1 + 34)], width=5)
    d.path([((mx0 + mx1) / 2 - 90, my1 + 38), ((mx0 + mx1) / 2 + 90, my1 + 38)], width=5)
    k = 4.66                                                    # px per mm, board laid horizontally (Gerber y -> right)
    ox, oy = 60, 205 + 12 * k                                   # board centre line at y=205 inside the screen
    P = lambda gx, gy: (ox + gy * k, oy - gx * k)               # Gerber (x across 0..24, y along 0..94.5)
    outline = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]
    d.polygon([P(x, y) for x, y in outline], width=4.6)
    mod = (3.0, 75.7, 21.0, 101.2)
    d.rect(*P(mod[2], mod[1]), *P(mod[0], mod[3]), r=4, width=4.2)
    parts = [(2.26, 67.18, 3.5, 2.65), (6.99, 40.49, 3.02, 3.02), (13.49, 62.49, 3.02, 3.02), (17.5, 31.5, 3.0, 3.0),
             (19.55, 62.4, 2.5, 3.2), (12.81, 9.21, 2.88, 1.59)]
    for i, (x, y, w, h) in enumerate(parts):
        (ax, ay), (bx_, by_) = P(x + w, y), P(x, y + h)
        if i == 2:                                              # the part to place now
            d.rect(ax - 4, ay - 4, bx_ + 4, by_ + 4, r=3, fill=ORANGE, width=4)
            hot = ((ax + bx_) / 2, (ay + by_) / 2)
        else:
            d.rect(ax, ay, bx_, by_, r=2, width=3.4)
    fx0, fy0, fx1, fy1 = 640, 10, 970, 450                     # footage window (composited after rendering)
    d.rect(fx0, fy0, fx1, fy1, r=24, width=5.5)
    arc = [(hot[0] + (fx0 - 20 - hot[0]) * t, hot[1] - 120 * math.sin(math.pi * t) + (230 - hot[1]) * t) for t in np.linspace(0.06, 1, 16)]
    d.path(arc, width=4.6)
    tip, back = np.array(arc[-1]), np.array(arc[-3])
    u = (tip - back) / np.linalg.norm(tip - back); n = np.array([-u[1], u[0]])
    d.path([tuple(tip - u * 26 + n * 15), tuple(tip), tuple(tip - u * 26 - n * 15)], width=4.6)
    bx, by, r = 1046, 170, 58
    d.blob(bx, by, r, look=(-8, 2), arms=[[(bx - r * .92, by + r * .05), (bx - r * 1.25, by + r * .4), (fx1 + 12, by + r * 1.0)],
                                        [(bx + r * .88, by + r * .1), (bx + r * 1.2, by + r * .45), (bx + r * .78, by + r * .75)]])
    cols, ya, yb = (200, 563, 926), 640, 930

    def board(cx, cy, w=230, h=170, r=14, **k):
        return d.rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, r=r, **k)

    def tweezers(tx, ty):
        d.path([(tx + 120, ty - 120), (tx + 4, ty - 6)], width=4.2)
        d.path([(tx + 140, ty - 106), (tx + 20, ty - 2)], width=4.2)

    def heat(cx, top, gap=50):
        for k, hx in enumerate((cx - gap, cx, cx + gap)):
            d.path([(hx + 8 * math.sin(t * 1.3 + k), top - t * 11) for t in np.linspace(0, 6, 12)], width=3.8)

    # row A: perler beads -------------------------------------------------------------------------------------
    c = cols[0]                                                # A1 empty pegboard
    board(c, ya, w=200, h=170)
    for gx in (-50, 0, 50):
        d.path([(c + gx, ya - 70), (c + gx, ya + 70)], width=3.2)
    for gy in (-35, 35):
        d.path([(c - 85, ya + gy), (c + 85, ya + gy)], width=3.2)
    c = cols[1]                                                # A2 tweezers placing beads
    board(c, ya, w=200, h=170)
    for bxx, byy in ((-50, 35), (0, 35), (50, 35)):
        d.circle(c + bxx, ya + byy, 17, fill=ORANGE, width=4)
    tweezers(c + 40, ya - 25)
    c = cols[2]                                                # A3 an iron pressed on the pegboard, steam rising
    board(c, ya + 48, w=210, h=90, r=10)
    for bxx in (-60, -20, 20, 60):
        d.circle(c + bxx, ya + 70, 11, width=3.4)
    sole = [(c - 88, ya + 2), (c + 92, ya + 2), (c + 50, ya - 44), (c - 70, ya - 44), (c - 88, ya - 26)]
    d.polygon(sole, fill=ORANGE, width=4.6)
    d.path([(c - 52, ya - 44), (c - 44, ya - 84), (c + 22, ya - 84), (c + 34, ya - 44)], width=4.6)
    heat(c + 75, ya - 52, gap=26)
    # row B: soldering ----------------------------------------------------------------------------------------
    c = cols[0]                                                # B1 flux on the pads
    board(c, yb)
    for px in (-60, 20):
        d.rect(c + px, yb + 20, c + px + 44, yb + 44, r=4, width=4)
    d.circle(c + 42, yb + 32, 11, fill=ORANGE, width=3.6)
    ang = math.radians(55)
    u, v = np.array([math.cos(ang), math.sin(ang)]), np.array([-math.sin(ang), math.cos(ang)])
    tip = np.array([c + 40, yb + 18])
    base = tip - u * 40
    d.polygon([tuple(q) for q in (base - v * 15, base - u * 120 - v * 15, base - u * 120 + v * 15, base + v * 15)], width=4.4)
    d.path([tuple(base), tuple(tip)], width=4)
    c = cols[1]                                                # B2 tweezers placing the chip on its pads
    board(c, yb)
    for px in (-50, 22):
        d.rect(c + px, yb + 30, c + px + 30, yb + 50, r=3, width=3.8)
    d.rect(c - 44, yb + 4, c + 46, yb + 38, r=5, fill=ORANGE, width=4.4)
    tweezers(c + 30, yb + 4)
    c = cols[2]                                                # B3 the board on the hot plate
    d.rect(c - 140, yb + 10, c + 140, yb + 70, r=10, fill=ORANGE, width=4.8)
    d.rect(c - 105, yb - 14, c + 105, yb + 10, r=4, width=4.4)
    d.rect(c - 30, yb - 34, c + 30, yb - 14, r=3, width=3.8)
    heat(c, yb - 44)
    line, colour = d.render()
    save('s02-solder', line, colour, {'footage_window_px': [fx0, fy0, fx1, fy1], 'monitor_px': [mx0, my0, mx1, my1], 'columns': list(cols), 'rows_y': [ya, yb],
                                      'strokes': sum(1 for op in d.ops if op[0] == 'stroke')})


if __name__ == '__main__':
    import sys as _sys
    which = _sys.argv[1:] or ['c1-mini', 'f05-puppet', 's02-solder']
    if 'c1-mini' in which:
        sketch_mini()
    if 'f05-puppet' in which:
        puppet()
    if 's02-solder' in which:
        solder()
