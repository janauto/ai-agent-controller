"""P1 lower picture: the first-version ID-01 (side view) as traced by Codex from the user's chosen six-view, plus the
doodle blob and a curved 'evolves into' arrow, coloured by region the way ID-01 is: dark-grey keys, trigger and palm
pad, the light strip at the head in the page's single orange accent, the body left white.
Line plate: inputs/art/b01-id01-line-codex.png (Codex, generated under the art-direction brief b01-id01).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).parent))
from doodle import Doodle, ORANGE  # noqa: E402

JOB = Path(__file__).resolve().parents[1]
ART = JOB / 'inputs/art'
W, H = 1126, 760
# seed points in the 1024x1536 Codex plate (looked up on the plate): region -> colour
DARK = (74, 79, 87)   # ID-01 dark-grey keys, trigger and palm pad (achromatic; black stays the blob's)
SEEDS = {'key_near': ((614, 84), DARK), 'key_far': ((867, 146), DARK), 'palm_pad': ((353, 998), DARK),
         'trigger_side': ((629, 460), DARK), 'trigger_cap': ((767, 460), DARK), 'light_strip': ((963, 267), ORANGE)}


def build(out_name='b01-id01', with_ip=False):
    plate = Image.open(ART / 'b01-id01-line-codex.png').convert('L')
    ink = np.asarray(plate) < 128
    ys, xs = np.nonzero(ink)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    scale = (H - 40) / (y1 - y0)
    tw, th = int((x1 - x0) * scale), int((y1 - y0) * scale)
    ox, oy = 300, 20
    small = plate.crop((x0, y0, x1, y1)).resize((tw, th), Image.LANCZOS)
    line = np.full((H, W), 255, np.uint8)
    line[oy:oy + th, ox:ox + tw] = np.minimum(line[oy:oy + th, ox:ox + tw], np.asarray(small))
    # doodle layer: blob on the right looking at the product, curved arrow from the sketch above into it
    d = Doodle(W, H, seed=19, wobble=1.1, line=5.5)
    cx, cy, r = 940, 470, 108                                   # the user's IP looks at the product (2026-11-20)
    if with_ip:                                                 # still IP only on the cover base
        d.ip(cx, cy, r, look=(-1, -0.15))
    arc = [(150 + 110 * math.sin(a), 30 + 260 * (1 - math.cos(a)) / (1 - math.cos(1.2))) for a in np.linspace(0.0, 1.2, 14)]
    arc = [(x, y) for x, y in arc]
    d.path(arc, width=5)
    tip, back = np.array(arc[-1]), np.array(arc[-3])
    u = (tip - back) / np.linalg.norm(tip - back)
    n = np.array([-u[1], u[0]])
    base = tip - u * 30
    d.path([tuple(base + n * 17), tuple(tip), tuple(base - n * 17)], width=5)
    dl, dc = d.render()
    line = np.minimum(line, np.asarray(dl.convert('L')))
    binary = line < 128
    # colour by region: closed white areas of the combined plate, picked at the seeds (scaled into this canvas)
    colour = np.stack([np.where(binary, 0, 255)] * 3, -1).astype(np.uint8)
    lab, _ = ndimage.label(~binary)
    used = {}
    for name, ((sx, sy), rgb) in SEEDS.items():
        px, py = int(ox + (sx - x0) * scale), int(oy + (sy - y0) * scale)
        region = lab[py, px]
        if region == 0 or region == lab[0, 0]:
            raise SystemExit(f'seed {name} is not inside a closed region: {(px, py)}')
        colour[lab == region] = rgb
        used[name] = {'seed_px': [px, py], 'pixels': int((lab == region).sum())}
    blob_fill = np.asarray(dc)
    dark = (blob_fill.sum(-1) < 30) & ~binary
    colour[dark] = 0
    # keep the antialiased plate as the line drawing (black on white) and lay the same lines over the colours
    Image.fromarray(np.stack([line] * 3, -1)).save(ART / f'{out_name}-line.png')
    colour = np.where(np.stack([line] * 3, -1) < 128, np.stack([line] * 3, -1), colour).astype(np.uint8)
    Image.fromarray(colour).save(ART / f'{out_name}-colour.png')
    (ART / f'{out_name}.geometry.json').write_text(json.dumps({'plate_crop': [int(x0), int(y0), int(x1), int(y1)], 'scale': scale,
                                                          'placed_at': [ox, oy, tw, th], 'regions': used, 'ip': [940, 470, 108], 'ip_drawn': with_ip}, indent=1))
    print(out_name, used)


if __name__ == '__main__':
    build('b01-id01', False)
    build('b01-cover', True)
