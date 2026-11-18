"""D4 (first version): the real PACK V0.3 board standing inside the first-version printable shell, side view.

Source: hardware/validation/ai-engineering/20261029-pack-v03-printable/assembly-meshes.json (108 native objects,
assembly coordinates: X across, Y up, +Z finger/trigger side). The camera sits at -X looking +X, so +Z is to the
right — the same view as the ID-01 LEFT six-view the film draws earlier. Exterior parts (front/rear shell, L/R key
links, voice key cap, side key cap) are rasterised with the painter's algorithm per part; the silhouette and the
visible part boundaries become strokes. Inside, x-ray style: MAIN_PCB (orange, the page's single accent), the
battery and speaker placeholders (outlines), each projected from its own mesh.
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

JOB = Path(__file__).resolve().parents[1]
SRC, ART = JOB / 'inputs/source', JOB / 'inputs/art'
W, H = 1126, 1280
EXTERIOR = ['FRONT_SHELL', 'REAR_SHELL', 'KEY_LEFT_LINK', 'KEY_RIGHT_LINK', 'KEY_V_CAP', 'KEY_S_CAP']
INSIDE = ['BAT', 'SPK']  # placeholders; the board is DUMMY_MAIN_POPULATED (see build)


def meshes():
    data = {e['id']: e for e in json.loads((SRC / 'pack-v03-assembly-meshes.json').read_text())}
    return {k: (np.array(v['vertices'], float), np.array(v['faces'], int)) for k, v in data.items()}


def build():
    m = meshes()
    allv = np.vstack([m[k][0] for k in EXTERIOR])
    zmin, zmax, ymin, ymax = allv[:, 2].min(), allv[:, 2].max(), allv[:, 1].min(), allv[:, 1].max()
    k = 1150 / (ymax - ymin)
    ox, oy = 150, 60
    X = lambda z: ox + (z - zmin) * k
    Y = lambda y: oy + (ymax - y) * k
    R = 2
    lab = Image.new('I', (W * R, H * R), 0)
    dr = ImageDraw.Draw(lab)
    tris, ids = [], []
    for i, name in enumerate(EXTERIOR, start=1):
        v, f = m[name]
        tris.append(v[f]); ids.append(np.full(len(f), i))
    tris, ids = np.concatenate(tris), np.concatenate(ids)
    order = np.argsort(-tris[:, :, 0].mean(1))            # camera at -X: far (+X) first
    for t, i in zip(tris[order], ids[order]):
        dr.polygon([(X(p[2]) * R, Y(p[1]) * R) for p in t], fill=int(i))
    lab = np.asarray(lab)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    def contours(mask, sigma=1.2):
        cs = plt.contour(ndimage.gaussian_filter(mask.astype(float), sigma), levels=[0.5])
        segs = [p for p in cs.allsegs[0] if len(p) > 20]
        plt.close('all')
        return [np.array(p) / R for p in segs]

    d = Doodle(W, H, seed=33, wobble=1.0, line=5.5)
    silhouette = max(contours(lab > 0, 1.5), key=len)
    d.path(silhouette[::2], closed=True)
    background = ndimage.binary_dilation(lab == 0, iterations=6 * R)

    def runs(c, bad):
        out, run = [], []
        for p in c:
            px, py = int(round(p[0] * R)), int(round(p[1] * R))
            ok = 0 <= px < W * R and 0 <= py < H * R and not bad[py, px]
            if ok:
                run.append(p)
            elif run:
                out.append(np.array(run)); run = []
        if run:
            out.append(np.array(run))
        return out

    # inside parts first decide what may be crossed: shell seams stop where they would run over the board
    proj = lambda name: [(X(p[2]), Y(p[1])) for p in m[name][0]]
    def hull(name):
        from scipy.spatial import ConvexHull
        pts = np.array(proj(name))
        return pts[ConvexHull(pts).vertices]
    # the board as it really stands in the shell: MAIN_PCB with its 52 parts (DUMMY_MAIN_POPULATED, 8.2 mm deep),
    # side silhouette rasterised like the shell. The bare 1.2 mm board alone is 12 px wide here: its fill is too
    # thin for the marker pass (the first full render lost the orange), so the populated envelope is drawn instead.
    pv, pf = m['DUMMY_MAIN_POPULATED']
    plab = Image.new('L', (W * R, H * R), 0)
    pd = ImageDraw.Draw(plab)
    for t in pv[pf]:
        pd.polygon([(X(q[2]) * R, Y(q[1]) * R) for q in t], fill=255)
    pcb = max(contours(np.asarray(plab) > 0, 1.0), key=len)[::2]
    inside_hulls = {n: hull(n) for n in INSIDE}
    from matplotlib.path import Path as MPath
    blockers = [MPath(pcb)] + [MPath(h) for h in inside_hulls.values()]

    seams = 0
    for i in range(2, len(EXTERIOR) + 1):
        lower = ndimage.binary_dilation(np.isin(lab, list(range(2, i))), iterations=4 * R)
        for c in contours(lab == i):
            for s in runs(c, background | lower):
                if len(s) < 25 or np.ptp(s, axis=0).max() < 40:
                    continue
                keep = np.ones(len(s), bool)
                for b in blockers:
                    keep &= ~b.contains_points(s, radius=-10)
                piece = []
                for p, flag in zip(s, keep):
                    if flag:
                        piece.append(p)
                    elif piece:
                        if len(piece) > 25: d.path(np.array(piece)[::2], width=4.5); seams += 1
                        piece = []
                if len(piece) > 25:
                    d.path(np.array(piece)[::2], width=4.5); seams += 1
    # x-ray inside: battery and speaker placeholders as plain outlines, then the board standing upright in orange
    for name, h in inside_hulls.items():
        d.polygon([tuple(p) for p in h], fill=WHITE, width=4.2)
    d.polygon([tuple(p) for p in pcb], fill=ORANGE, width=5.0)
    # the blob to the right points back at the board with one arm, the other hand on its hip
    cx, cy, r = 905, 770, 100
    near = silhouette[np.abs(silhouette[:, 1] - Y(55)) < 12]
    tip = (float(near[:, 0].max()) + 34, Y(55))
    d.blob(cx, cy, r, look=(-12, 0), arms=[
        [(cx - r * .95, cy - r * .2), (cx - r * 1.8, cy - r * .9), tip],
        [(cx + r * .9, cy + r * .1), (cx + r * 1.35, cy + r * .45), (cx + r * .85, cy + r * .75)]])
    meta = {'view': 'camera at -X looking +X; right = +Z (trigger side), up = +Y', 'px_per_mm': k,
            'shell_zy_mm': [float(zmax - zmin), float(ymax - ymin)], 'seam_strokes': seams,
            'pcb_px': pcb.tolist(), 'inside_px': {n: h.tolist() for n, h in inside_hulls.items()},
            'labels_px': {'PCB': [float(pcb[:, 0].mean()), float(pcb[:, 1].mean())],
                          'BAT': [float(inside_hulls['BAT'][:, 0].mean()), float(inside_hulls['BAT'][:, 1].mean())],
                          'SPK': [float(inside_hulls['SPK'][:, 0].mean()), float(inside_hulls['SPK'][:, 1].mean())]}}
    line, colour = d.render()
    line.save(ART / 'd4-v03-line.png'); colour.save(ART / 'd4-v03-colour.png')
    (ART / 'd4-v03.geometry.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print('d4-v03 strokes', sum(1 for op in d.ops if op[0] == 'stroke'), 'seams', seams)


if __name__ == '__main__':
    build()
