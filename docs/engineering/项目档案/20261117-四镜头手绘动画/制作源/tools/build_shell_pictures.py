"""C1 (the user's first hand sketch) and D4 (the real PCB placed in the MD-R1 shell) line drawings.

C1: the user's own marker strokes, lifted from the photo (illumination flattened, thresholded, specks removed). No
stroke is invented or redrawn; only the paper, shadows and grain are discarded.
D4: MD-R1 assembly STLs (upper/lower frame and four keys) seen from the front (-Y), painter's-algorithm rasterised per
part; the silhouette and the visible part boundaries (thumb-arc colour split, front-key seams) become the strokes. The
E24-R7 board outline is placed with the MD-R1 native pcb_matrix (mesh-bundle.json) and projected the same way.
"""
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).parent))
from doodle import Doodle, ORANGE, BLACK, WHITE, SS  # noqa: E402

JOB = Path(__file__).resolve().parents[1]
SRC, ART = JOB / 'inputs/source', JOB / 'inputs/art'
W, H = 1126, 1280
HC1 = 1060


# ---------------------------------------------------------------------------------------------------------- C1
def sketch_lines():
    im = np.asarray(Image.open(SRC / 'user-sketch.png').convert('L'), float) / 255
    paper = ndimage.gaussian_filter(im, 30)
    flat = im / np.maximum(paper, 1e-3)
    ink = flat < 0.62
    ink = ndimage.binary_opening(ink, iterations=1)
    lab, n = ndimage.label(ink)
    sizes = ndimage.sum(ink, lab, range(1, n + 1))
    keep = np.isin(lab, 1 + np.flatnonzero(sizes >= 60))
    ys, xs = np.nonzero(keep)
    box = (xs.min() - 12, ys.min() - 12, xs.max() + 12, ys.max() + 12)
    return keep[box[1]:box[3], box[0]:box[2]], box


def sketch_picture():
    """The user's own strokes only; the blob lives in the ID-01 picture below it on the same page."""
    ink, box = sketch_lines()
    sh, sw = ink.shape
    scale = 1060 / sw
    tw, th = int(sw * scale), int(sh * scale)
    top = 20
    ink_img = Image.fromarray(np.uint8(np.where(ink, 0, 255))).resize((tw, th), Image.LANCZOS)
    region = np.asarray(ink_img) < 128
    height = th + 2 * top
    line = np.full((height, W, 3), 255, np.uint8)
    x0 = (W - tw) // 2
    line[top:top + th, x0:x0 + tw][region] = 0
    colour = line.copy()
    meta = {'photo_crop_px': [int(v) for v in box], 'scale': scale, 'placed_at': [x0, top, tw, th], 'size': [W, height]}
    return Image.fromarray(line), Image.fromarray(colour), meta, None


# ---------------------------------------------------------------------------------------------------------- D4
def read_stl(path):
    data = Path(path).read_bytes()
    n = struct.unpack('<I', data[80:84])[0]
    rec = np.frombuffer(data[84:84 + n * 50], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]))
    return rec['v'].astype(float)


PARTS = ['01_UPPER_FRAME', '02_LOWER_FRAME', '03_KEY_FL', '04_KEY_FR', '05_KEY_BU', '06_KEY_BL']


def front_labels(res):
    tris, ids = [], []
    for i, name in enumerate(PARTS, start=1):
        t = read_stl(SRC / f'md-r1-stl/ZHDM_MD_R1_{name}.stl')
        tris.append(t)
        ids.append(np.full(len(t), i))
    tris, ids = np.concatenate(tris), np.concatenate(ids)
    lo, hi = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
    return tris, ids, lo, hi


def shell_picture():
    tris, ids, lo, hi = front_labels(None)
    sw_mm, sh_mm = hi[0] - lo[0], hi[2] - lo[2]
    k = 1120 / sh_mm                                    # px per mm, shell fills the picture height
    ox, oy = (W - sw_mm * k) / 2 - 150, 80              # shell sits left of centre; the blob stands on the right
    X = lambda x: ox + (x - lo[0]) * k
    Y = lambda z: oy + (hi[2] - z) * k
    R = 2                                               # raster supersample for the label map
    lab = Image.new('I', (W * R, H * R), 0)
    dr = ImageDraw.Draw(lab)
    order = np.argsort(-tris[:, :, 1].mean(1))          # far (+Y) first, near (-Y, the camera side) last
    for t, i in zip(tris[order], ids[order]):
        dr.polygon([(X(p[0]) * R, Y(p[2]) * R) for p in t], fill=int(i))
    lab = np.asarray(lab)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    def contours(mask):
        cs = plt.contour(ndimage.gaussian_filter(mask.astype(float), 1.2), levels=[0.5])
        segs = [p for p in cs.allsegs[0] if len(p) > 20]
        plt.close('all')
        return [np.array(p) / R for p in segs]

    silhouette = max(contours(lab > 0), key=len)
    background = ndimage.binary_dilation(lab == 0, iterations=6 * R)
    d = Doodle(W, H, seed=40, wobble=1.0, line=5.5)
    d.path(silhouette[::2], closed=True)
    internal = []
    for i in (2, 3, 4):                                 # lower frame (thumb arc), the two front keys
        lower_ids = ndimage.binary_dilation(np.isin(lab, [j for j in (2, 3, 4) if j < i]), iterations=4 * R)
        for c in contours(lab == i):
            keep = []
            for p in c:
                px, py = int(round(p[0] * R)), int(round(p[1] * R))
                ok = 0 <= px < W * R and 0 <= py < H * R and not background[py, px] and not lower_ids[py, px]
                keep.append(ok)
            run = []
            for p, ok in zip(c, keep):
                if ok:
                    run.append(p)
                elif run:
                    internal.append(np.array(run)); run = []
            if run:
                internal.append(np.array(run))
    internal = [s for s in internal if len(s) > 25 and np.ptp(s, axis=0).max() > 40]
    # the real board, placed by the MD-R1 native PCB matrix, projected to the same front view
    M = np.array(json.loads((SRC / 'md-r1-mesh-bundle.json').read_text())['pcb_matrix']).reshape(4, 4)
    outline = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]
    proj = lambda x, y: (lambda p: (X(p[0]), Y(p[2])))(M @ np.array([x, y, 0.6, 1]))
    board = [proj(x, y) for x, y in outline]
    from matplotlib.path import Path as MPath
    inside = MPath(board).contains_points
    kept = 0
    for s in internal:                                  # shell seams are not drawn across the board (doodle clarity)
        ok = ~inside(s, radius=-14)
        run = []
        for p, flag in zip(s, ok):
            if flag:
                run.append(p)
            elif run:
                if len(run) > 25: d.path(np.array(run)[::2], width=4.5); kept += 1
                run = []
        if len(run) > 25:
            d.path(np.array(run)[::2], width=4.5); kept += 1
    d.polygon(board, fill=ORANGE, width=5.5)
    # the three Ø2.2 mounting holes sit on the MD-R1 posts: drawn as small rings on the board
    for hx, hy in [(5.0, 14.5), (19.0, 14.5), (12.0, 72.5)]:
        d.circle(*proj(hx, hy), 1.1 * k + 3, fill=WHITE, width=4.2)
    # the blob on the right gives a thumbs-up: a closed mitten with the thumb up
    cx, cy, r = 905, 760, 100
    hand = np.array([cx + r * 1.25, cy - r * 1.45])
    d.blob(cx, cy, r, arms=[[(cx + r * .8, cy - r * .55), (cx + r * 1.15, cy - r * 1.05), tuple(hand + (0, 18))],
                            [(cx - r * .95, cy), (cx - r * 1.55, cy + r * .3)]])
    mitt = [hand + (-22, 22), hand + (-22, -8), hand + (-8, -10), hand + (-6, -48), hand + (8, -48), hand + (10, -10),
            hand + (24, -6), hand + (24, 22)]
    d.polygon([tuple(p) for p in mitt], fill=WHITE, width=4.5)
    meta = {'px_per_mm': k, 'shell_mm': [float(sw_mm), float(sh_mm)], 'board_px': [list(map(float, p)) for p in board],
            'internal_strokes': kept}
    line, colour = d.render()
    return line, colour, meta, d


def save(name, line, colour, meta, d):
    line.save(ART / f'{name}-line.png')
    colour.save(ART / f'{name}-colour.png')
    (ART / f'{name}.geometry.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1, default=float))
    print(name, meta.get('size'), 'doodle strokes', sum(1 for op in d.ops if op[0] == 'stroke') if d else 0)


if __name__ == '__main__':
    which = sys.argv[1:] or ['c1', 'd4']
    if 'c1' in which:
        save('c1-sketch', *sketch_picture())
    if 'd4' in which:
        save('d4-shell', *shell_picture())
