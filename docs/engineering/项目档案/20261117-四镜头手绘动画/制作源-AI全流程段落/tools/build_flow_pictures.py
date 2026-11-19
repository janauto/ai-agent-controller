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


def sketch_handle():
    """The whole handle of the user's sketch (block, side line, both finger arcs, the arrow into the block), kept as
    whole connected marks; the long arrows towards the labels, the lone arrow head and the labels are left out."""
    ink, box = sketch_lines()
    h, w = ink.shape
    lab, n = ndimage.label(ndimage.binary_dilation(ink, iterations=2))
    keep = np.zeros_like(ink)
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        mask = (lab == i) & ink
        x0, x1, y0 = sl[1].start / w, sl[1].stop / w, sl[0].start / h
        if x1 <= 0.36 and mask.sum() >= 400 and not (x0 > 0.27 and (sl[1].stop - sl[1].start) < 0.06 * w):
            keep |= mask
    ys, xs = np.nonzero(keep)
    keep = keep[max(0, ys.min() - 10):ys.max() + 10, max(0, xs.min() - 10):xs.max() + 10]
    th = 480
    tw = int(keep.shape[1] * th / keep.shape[0])
    img = Image.fromarray(np.uint8(np.where(keep, 0, 255))).resize((tw, th), Image.LANCZOS)
    pad = 20
    line = np.full((th + 2 * pad, tw + 2 * pad, 3), 255, np.uint8)
    line[pad:pad + th, pad:pad + tw][np.asarray(img) < 128] = 0
    save('c1-handle', Image.fromarray(line), Image.fromarray(line.copy()), {'photo_crop_px': [int(v) for v in box], 'size': list(line.shape[1::-1])})


def sketch_scribble():
    """The handle of the user's sketch redrawn as a few scribbly doodle lines (user asked to line it and make it a
    bit rough): top face, front face, the grip line running down, the two finger arcs, the arrow into the top."""
    W, H = 420, 520
    d = Doodle(W, H, seed=5, wobble=2.6, line=6.0)
    def over(a, b, e=9):                     # extend a segment a little past both ends, like a quick hand
        a, b = np.array(a, float), np.array(b, float)
        u = (b - a) / np.linalg.norm(b - a)
        return [tuple(a - u * e), tuple(b + u * e)]
    sx = 420 / 440                                                           # key points read off the user's sketch
    Q = lambda x, y: (x * sx, y)
    tl, tr, br, bl = Q(75, 48), Q(330, 66), Q(250, 190), Q(40, 190)          # top face of the block
    d.path([tl, tr, br, bl, tl, (tl[0] + 12, tl[1] + 2)])                    # one loop, overshooting to close
    d.path([over(bl, Q(18, 262), 4)[0], Q(18, 262), Q(225, 266), over(Q(225, 266), br, 8)[1]])   # front face
    d.path([Q(330, 66), Q(318, 120), Q(300, 205), Q(293, 330), Q(290, 505)])  # the grip line running down
    def bez(a, c, b, n=18):
        a, c, b = (np.array(v, float) for v in (a, c, b))
        return [tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * c + t * t * b) for t in np.linspace(0, 1, n)]
    d.path(bez(Q(334, 70), Q(430, 120), Q(346, 186)))                         # trigger arc (index finger)
    d.path(bez(Q(300, 240), Q(375, 278), Q(302, 318)))                        # side-key arc (ring finger)
    curve = bez(Q(374, 16), Q(236, 4), Q(206, 128))                           # arrow into the top face (thumb)
    d.path(curve)
    tip, back = np.array(curve[-1]), np.array(curve[-4])
    u = (tip - back) / np.linalg.norm(tip - back); n = np.array([-u[1], u[0]])
    d.path([tuple(tip - u * 30 + n * 17), tuple(tip), tuple(tip - u * 30 - n * 17)])
    line, colour = d.render()
    save('c1-scribble', line, colour, {'strokes': sum(1 for op in d.ops if op[0] == 'stroke'), 'size': [W, H]})


def sketch_function():
    """A rough but complete functional line sketch of the first-version controller (PACK V0.3, side view like ID-01
    LEFT), v2: the whole outline (head, waist, grip) in one wobbly stroke, the front/back shell seam, the USB port
    at the bottom, the real key positions as orange shapes sitting OUTSIDE the outline (two top keys, the talk
    trigger tab, the circle key), a palm hatch on the grip, and four leader lines to the labels (motion layers)."""
    W, H = 1126, 520
    data = {e['id']: e for e in json.loads((SRC / 'pack-v03-assembly-meshes.json').read_text())}
    ext = ['FRONT_SHELL', 'REAR_SHELL', 'KEY_LEFT_LINK', 'KEY_RIGHT_LINK', 'KEY_V_CAP', 'KEY_S_CAP']
    allv = np.vstack([np.array(data[k]['vertices'], float) for k in ext])
    zmin, zmax, ymin, ymax = allv[:, 2].min(), allv[:, 2].max(), allv[:, 1].min(), allv[:, 1].max()
    k = 450 / (ymax - ymin)
    ox, oy = 120, 40
    X = lambda z: ox + (z - zmin) * k
    Y = lambda y: oy + (ymax - y) * k
    R = 2
    lab = Image.new('I', (W * R, H * R), 0)
    dr = ImageDraw.Draw(lab)
    group = {'FRONT_SHELL': 1, 'REAR_SHELL': 5, 'KEY_LEFT_LINK': 2, 'KEY_RIGHT_LINK': 2, 'KEY_V_CAP': 3, 'KEY_S_CAP': 4}
    tris, ids = [], []
    for name in ext:
        v, f = np.array(data[name]['vertices'], float), np.array(data[name]['faces'], int)
        tris.append(v[f]); ids.append(np.full(len(f), group[name]))
    tris, ids = np.concatenate(tris), np.concatenate(ids)
    order = np.argsort(-tris[:, :, 0].mean(1))
    for t, i in zip(tris[order], ids[order]):
        dr.polygon([(X(q[2]) * R, Y(q[1]) * R) for q in t], fill=int(i))
    lab = np.asarray(lab)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    def contour(mask, sigma=2.0):
        cs = plt.contour(ndimage.gaussian_filter(mask.astype(float), sigma), levels=[0.5])
        segs = sorted([np.array(q) / R for q in cs.allsegs[0] if len(q) > 12], key=len, reverse=True)
        plt.close('all')
        return segs
    d = Doodle(W, H, seed=23, wobble=1.7, line=5.6)
    shell = (lab == 1) | (lab == 5)
    sil = contour(shell, 2.0)[0]
    d.path(sil[::3], closed=True)                                  # 1) whole outline, one quick wobbly stroke
    # 2) the front/back seam: where FRONT (1) meets REAR (5), row by row
    seam = []
    for yy in range(0, lab.shape[0], 24):
        row = lab[yy]
        hit = np.flatnonzero((row[:-1] == 5) & (row[1:] == 1) | (row[:-1] == 1) & (row[1:] == 5))
        if len(hit):
            seam.append((float(np.median(hit)) / R, yy / R))
    seam = [q for q in seam if q[1] > sil[:, 1].min() + 26 and q[1] < sil[:, 1].max() - 18]
    if len(seam) > 4:
        d.path(seam[::2], width=3.4)
    centres = {}
    for gid, name in ((2, 'lr'), (3, 'talk'), (4, 'circle')):
        centres[name] = contour(lab == gid, 1.6)[0].mean(0).tolist()
    def oval(cx, cy, rx, ry, ang):
        c_, s_ = math.cos(ang), math.sin(ang)
        return [(cx + rx * math.cos(t) * c_ - ry * math.sin(t) * s_, cy + rx * math.cos(t) * s_ + ry * math.sin(t) * c_)
                for t in np.linspace(0, 2 * math.pi, 26, endpoint=False)]
    def edge_x(y, side):                                           # outline x at a given height, back (min) or front (max)
        band = sil[np.abs(sil[:, 1] - y) < 4]
        return float(band[:, 0].max() if side > 0 else band[:, 0].min())
    top = sil[sil[:, 1] < sil[:, 1].min() + 34]
    tl, tr_ = top[np.argmin(top[:, 0])], top[np.argmax(top[:, 0])]
    slope = math.atan2(tr_[1] - tl[1], tr_[0] - tl[0])
    nx, ny = math.sin(slope), -math.cos(slope)                     # outward normal of the sloped top
    keys = []
    for f_ in (0.3, 0.72):                                         # 3) two top keys, sitting on top of the head
        px_, py_ = tl + (tr_ - tl) * f_
        c = (px_ + nx * 14, py_ + ny * 14)
        d.polygon(oval(c[0], c[1], 30, 12, slope), fill=ORANGE, width=4.6)
        keys.append(c)
    tx, ty = centres['talk']                                       # 4) talk trigger: a tab out of the front
    ex = edge_x(ty, +1)
    d.polygon([(ex - 2, ty - 30), (ex + 34, ty - 22), (ex + 46, ty + 4), (ex + 30, ty + 32), (ex - 2, ty + 26)], fill=ORANGE, width=4.6)
    cx_, cy_ = centres['circle']                                   # 5) circle key: an oval proud of the front
    ec = edge_x(cy_, +1)
    d.polygon(oval(ec + 12, cy_, 13, 28, 0.05), fill=ORANGE, width=4.6)
    yb = float(sil[:, 1].max())                                    # 6) USB port at the bottom
    xb = float(np.median(sil[np.abs(sil[:, 1] - yb) < 6][:, 0]))
    d.rect(xb - 22, yb - 20, xb + 22, yb - 8, r=4, width=3.6)
    gy = float(Y(26))                                              # 7) palm hatch on the grip
    gx0, gx1 = edge_x(gy, -1), edge_x(gy, +1)
    for j in range(3):
        y0 = gy - 46 + j * 30
        d.path([(gx0 + 22, y0 + 26), (gx0 + (gx1 - gx0) * 0.45, y0)], width=3.2)
    centres['lr'] = [float(max(q[0] for q in keys)) + 26, float(min(q[1] for q in keys))]
    centres['talk'] = [ex + 46, ty + 2]
    centres['circle'] = [ec + 25, cy_]
    centres['grip'] = [gx0 + (gx1 - gx0) * 0.5, gy + 10]
    rows = {'lr': 50, 'talk': 180, 'circle': 330, 'grip': 455}
    lx = 470
    for name, ry in rows.items():                                  # 8) four leader lines
        cx, cy = centres[name]
        d.path([(cx + 10, cy), ((cx + lx) / 2, (cy + ry) / 2 + 6), (lx, ry)], width=3.8)
    line, colour = d.render()
    save('c1-func', line, colour, {'centres': centres, 'label_rows_y': rows, 'leader_end_x': lx, 'px_per_mm': k,
                                   'seam_points': len(seam), 'strokes': sum(1 for op in d.ops if op[0] == 'stroke'),
                                   'version': 2})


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
    """Software page, v3: only the still things are drawn — the first-version shell hanging askew, a laptop with an
    empty screen, the blob (body, arms and legs as separate parts so it can gesture). Strings, the puppeteer's hand,
    code, cable, heart, eyes, cursor, click and voice are animated by design/anim/software.js from the saved geometry."""
    W, H = 1126, 1000
    d = Doodle(W, H, seed=55, wobble=1.1, line=5.5)
    sil, (sw, sh) = shell_silhouette(560)
    ox, oy = 150, 330
    shell = sil + (ox, oy)
    pivot = np.array([shell[:, 0].mean(), shell[:, 1].min()])
    a = math.radians(-8)
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    shell = (shell - pivot) @ rot.T + pivot
    d.path(shell[::2], closed=True)
    head = shell[shell[:, 1] < shell[:, 1].min() + 26]
    left, right = head[np.argmin(head[:, 0])], head[np.argmax(head[:, 0])]
    upper = shell[shell[:, 1] < shell[:, 1].min() + 0.35 * (shell[:, 1].max() - shell[:, 1].min())]
    trigger = upper[np.argmax(upper[:, 0])]
    bottom = shell[np.argmax(shell[:, 1])]
    lx0, ly0, lx1, ly1 = 520, 470, 900, 720
    d.rect(lx0, ly0, lx1, ly1, r=14)
    d.polygon([(lx0 - 40, ly1 + 6), (lx1 + 40, ly1 + 6), (lx1 + 70, ly1 + 52), (lx0 - 70, ly1 + 52)])
    bx, by, r = 1040, 760, 66
    d.blob(bx, by, r, look=(-12, -6), arms=[[(bx - r * .92, by - r * .25), (bx - r * 1.5, by - r * .95), (lx1 + 20, ly0 + 130)],
                                           [(bx + r * .88, by + r * .1), (bx + r * 1.15, by + r * .45), (bx + r * .75, by + r * .75)]])
    line, colour = d.render()
    cx = float(shell[:, 0].mean())
    face = [float(cx - 8), float(shell[:, 1].min() + 0.22 * (shell[:, 1].max() - shell[:, 1].min()))]
    save('f05-puppet', line, colour, {'shell_px': [sw, sh], 'head_left': left.tolist(), 'head_right': right.tolist(), 'trigger': trigger.tolist(),
                                      'bottom': bottom.tolist(), 'face': face, 'laptop': [lx0, ly0, lx1, ly1], 'blob': [bx, by, r],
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



def _window(d, x0, y0, x1, y1, bar=44):
    """A hand-drawn app window: rounded frame, a title bar line, three dots, and the inner rectangle (returned)."""
    d.rect(x0, y0, x1, y1, r=16)
    d.path([(x0 + 4, y0 + bar), (x1 - 4, y0 + bar)], width=4.0)
    for k in range(3):
        d.circle(x0 + 24 + k * 22, y0 + bar / 2, 6, width=3.0)
    return [x0 + 10, y0 + bar + 6, x1 - 10, y1 - 10]


def _arrow(d, pts, head=22, width=4.6):
    """A one-headed hand-drawn arrow along a polyline (the head is its own stroke)."""
    pts = np.asarray(pts, float)
    tip, prev = pts[-1], pts[-2]
    u = (tip - prev) / np.linalg.norm(tip - prev)
    n = np.array([-u[1], u[0]])
    d.path(pts, width=width)
    d.path([tip - u * head + n * head * 0.55, tip, tip - u * head - n * head * 0.55], width=width)


def _play(d, inner):
    cx, cy = (inner[0] + inner[2]) / 2, (inner[1] + inner[3]) / 2
    d.polygon([(cx - 22, cy - 28), (cx - 22, cy + 28), (cx + 28, cy)], width=4.4)


def windows_make():
    """Structure page v4: three real-process windows (A FreeCAD recording, B 3D-print footage, C assembly animation),
    arrows A->B->C, and the blob beside window A. The inner rectangles are filled by FFmpeg after the render.
    The canvas ends above the subtitle band (page y 330 + 1325 < 1661)."""
    W, H = 1126, 1325
    d = Doodle(W, H, seed=31, wobble=1.1, line=5.5)
    a_in = _window(d, 20, 20, 780, 20 + 64 + 6 + 479 + 10, bar=64)   # inner 740 x 479 (FreeCAD 1440:932)
    b_in = _window(d, 20, 665, 470, 665 + 64 + 6 + 573 + 10, bar=64)  # inner 430 x 573 (3:4)
    c_in = _window(d, 656, 665, 1106, 665 + 64 + 6 + 573 + 10, bar=64)
    for inner in (a_in, b_in, c_in):
        _play(d, inner)
    _arrow(d, [(250, 588), (240, 624), (252, 659)])
    _arrow(d, [(482, 990), (564, 978), (646, 990)])
    bx, by, r = 950, 280, 72
    d.blob(bx, by, r, look=(-12, -4), arms=[[(bx - r * .92, by - r * .2), (bx - r * 1.45, by - r * .8), (800, by - r * 1.25)],
                                           [(bx + r * .88, by + r * .1), (bx + r * 1.15, by + r * .45), (bx + r * .75, by + r * .75)]])
    line, colour = d.render()
    save('w03-make', line, colour, {'inner_a': a_in, 'inner_b': b_in, 'inner_c': c_in, 'blob': [bx, by, r],
                                    'strokes': sum(1 for op in d.ops if op[0] == 'stroke')})


def window_web():
    """Software page: one window at the bottom right, under the laptop and clear of the cable, for the real web host
    recording (16:9), filled by FFmpeg; ends above the subtitle band."""
    W, H = 520, 350
    d = Doodle(W, H, seed=41, wobble=1.0, line=5.0)
    x0, y0, x1, y1, bar = 6, 4, 514, 4 + 50 + 6 + 281 + 10, 50      # frame and title bar line only (2 strokes)
    d.rect(x0, y0, x1, y1, r=16)
    d.path([(x0 + 4, y0 + bar), (x1 - 4, y0 + bar)], width=4.0)
    inner = [x0 + 10, y0 + bar + 6, x1 - 10, y1 - 10]
    line, colour = d.render()
    save('w04-web', line, colour, {'inner': inner, 'strokes': sum(1 for op in d.ops if op[0] == 'stroke')})


if __name__ == '__main__':
    import sys as _sys
    which = _sys.argv[1:] or ['c1-mini', 'f05-puppet', 's02-solder', 'c1-handle']
    if 'c1-mini' in which:
        sketch_mini()
    if 'f05-puppet' in which:
        puppet()
    if 's02-solder' in which:
        solder()
    if 'c1-handle' in which:
        sketch_handle()
    if 'c1-scribble' in which:
        sketch_scribble()
    if 'w03-make' in which:
        windows_make()
    if 'w04-web' in which:
        window_web()
    if 'c1-func' in which:
        sketch_function()
