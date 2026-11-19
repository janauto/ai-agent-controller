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


if __name__ == '__main__':
    sketch_mini()
    puppet()
