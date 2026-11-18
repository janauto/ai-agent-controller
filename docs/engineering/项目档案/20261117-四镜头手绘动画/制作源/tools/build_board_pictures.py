"""A1 (two-finger-wide board) and A2 (schematic split into eight modules) line drawings, from real project data.

A1 geometry: E24-R7 Gerber board outline and NPTH holes (inputs/source/E24-R7-Gerber.zip), component footprints from
the 215-solid E24-R7 STEP bounding boxes used by MD-R1 (pcb_solid_bboxes.json, source coordinates = Gerber mm).
A2 modules: the eight frames of the readable schematic R3 (主控、USB/充电、升降压、IMU、麦克风、功放、振动、按键).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from doodle import Doodle, ORANGE, WHITE  # noqa: E402

JOB = Path(__file__).resolve().parents[1]
ART = JOB / 'inputs/art'
ART.mkdir(parents=True, exist_ok=True)
W, H = 1126, 1280

# ---- real data --------------------------------------------------------------------------------------------
OUTLINE = [(2, 0), (0, 9.5), (0, 94.5), (24, 94.5), (24, 9.5), (22, 0)]          # Gerber_BoardOutlineLayer.GKO
HOLES = [(5.0, 14.5), (19.0, 14.5), (12.0, 72.5)]                                # Drill_NPTH_Through.DRL T03 Ø2.2
MODULE = (3.0, 75.7, 21.0, 101.2)                                                # ESP32-S3-WROOM-1, overhangs 6.7 mm
TOP_PARTS = [  # (x0, y0, w, h) top-side footprints, largest first, from pcb_solid_bboxes.json
    (2.26, 67.18, 3.5, 2.65),    # microphone ICS-43434 next to the Ø0.5 port at (4.71, 68.50)
    (6.99, 40.49, 3.02, 3.02),
    (13.49, 62.49, 3.02, 3.02),
    (17.5, 31.5, 3.0, 3.0),
    (19.55, 62.4, 2.5, 3.2),
    (12.81, 9.21, 2.88, 1.59),
]


def board_picture():
    d = Doodle(W, H, seed=24, wobble=1.2, line=5.5)
    k = 1050 / 94.5
    bx, by = 190, 1205                       # board origin (Gerber 0,0) in pixels; y grows downwards
    P = lambda x, y: (bx + x * k, by - y * k)
    # board edge as one stroke that passes under the module: start and end where the module covers the top edge
    d.path([P(MODULE[2], 94.5), P(24, 94.5), P(24, 9.5), P(22, 0), P(2, 0), P(0, 9.5), P(0, 94.5), P(MODULE[0], 94.5)])
    x0, y0, x1, y1 = MODULE
    d.rect(*P(x0, y1), *P(x1, y0), r=6, fill=ORANGE)
    for x, y, w, h in TOP_PARTS:
        d.rect(*P(x, y + h), *P(x + w, y), r=2, width=4.2)
    for x, y in HOLES:
        d.circle(*P(x, y), 1.1 * k, width=4.2)
    # dimensions: 24 mm straight across an empty band of the top side, 94.5 mm along the right edge
    d.arrow_line(P(0.9, 52), P(23.1, 52), head=20, width=4.5)
    d.arrow_line(P(29, 0.6), P(29, 93.9), head=22, width=4.5)
    # the blob holds up two fingers for scale and points at the board with the other hand
    cx, cy, r = 850, 720, 112
    hand = (995, 470)
    d.blob(cx, cy, r, arms=[
        [(cx - r * 0.95, cy + r * 0.10), (cx - r * 1.55, cy - r * 0.05), (cx - r * 2.05, cy - r * 0.32)],
        [(cx + r * 0.80, cy - r * 0.55), (cx + r * 1.15, cy - r * 1.30), (hand[0], hand[1] + 14)],
    ])
    d.v_hand(hand, angle=0.12, size=1.25)
    return d, {'px_per_mm': k, 'board_origin_px': [bx, by],
               'labels': {'24mm': [P(12, 52)[0], P(12, 52)[1] - 40], '94.5mm': [P(29, 47)[0] + 26, P(29, 47)[1]]}}


MODULES = ['主控', 'USB充电', '升降压', '姿态', '麦克风', '功放', '振动', '按键']


def icon(d, name, cx, cy, s):
    """Simple two-to-five-stroke doodle icons, s = half size."""
    if name == '主控':
        d.rect(cx - s * .62, cy - s * .62, cx + s * .62, cy + s * .62, r=6, fill=ORANGE)
        for side in range(4):
            pts = []
            for i in range(4):
                t = -0.42 + i * 0.28
                a, b = (t * s, -s * .62), (t * s, -s * .95)
                rot = lambda p: {0: p, 1: (-p[1], p[0]), 2: (-p[0], -p[1]), 3: (p[1], -p[0])}[side]
                pts += [rot(a), rot(b), rot((t * s + s * .14, -s * .95)), rot((t * s + s * .14, -s * .62))]
            d.path([(cx + x, cy + y) for x, y in pts], width=4)
    elif name == 'USB充电':
        d.rect(cx - s * .85, cy - s * .45, cx + s * .65, cy + s * .45, r=8)
        d.rect(cx + s * .65, cy - s * .18, cx + s * .85, cy + s * .18, r=3, width=4.2)
        d.path([(cx + s * .05, cy - s * .38), (cx - s * .25, cy + s * .05), (cx + s * .05, cy + s * .02), (cx - s * .2, cy + s * .38)], width=4.5)
    elif name == '升降压':
        for sx, up in ((-.35, True), (.35, False)):
            x = cx + sx * s
            tip, tail = ((x, cy - s * .8), (x, cy + s * .8)) if up else ((x, cy + s * .8), (x, cy - s * .8))
            d.path([tail, tip])
            sg = 1 if up else -1
            d.path([(x - s * .28, tip[1] + sg * s * .32), tip, (x + s * .28, tip[1] + sg * s * .32)])
    elif name == '姿态':
        o = (cx - s * .35, cy + s * .35)
        d.path([o, (cx + s * .85, cy + s * .35)])
        d.path([o, (cx - s * .35, cy - s * .85)])
        d.path([o, (cx - s * .95, cy + s * .90)])
        d.path([(cx + s * .30, cy - s * .10), (cx + s * .02, cy - s * .48), (cx - s * .05, cy - s * .30)], width=4.2)
    elif name == '麦克风':
        d.rect(cx - s * .28, cy - s * .85, cx + s * .28, cy + s * .15, r=s * .27)
        d.path([(cx - s * .5, cy - s * .2), (cx - s * .48, cy + s * .2), (cx, cy + s * .45), (cx + s * .48, cy + s * .2), (cx + s * .5, cy - s * .2)])
        d.path([(cx, cy + s * .45), (cx, cy + s * .85), (cx - s * .3, cy + s * .85)])
    elif name == '功放':
        d.polygon([(cx - s * .85, cy - s * .3), (cx - s * .45, cy - s * .3), (cx, cy - s * .75), (cx, cy + s * .75),
                   (cx - s * .45, cy + s * .3), (cx - s * .85, cy + s * .3)])
        for rr in (.35, .7):
            d.path([(cx + s * .15 + s * rr * math.cos(a), cy + s * rr * math.sin(a)) for a in np.linspace(-.9, .9, 9)])
    elif name == '振动':
        d.circle(cx, cy, s * .42)
        for sx in (-1, 1):
            x = cx + sx * s * .68
            d.path([(x, cy - s * .55), (x + sx * s * .14, cy - s * .27), (x - sx * s * .02, cy), (x + sx * s * .14, cy + s * .27), (x, cy + s * .55)], width=4.5)
    elif name == '按键':
        d.rect(cx - s * .75, cy - s * .75, cx + s * .75, cy + s * .75, r=12)
        d.circle(cx, cy, s * .42)


def modules_picture():
    d = Doodle(W, H, seed=8, wobble=1.2, line=5.2)
    # the first, machine-only schematic: a tangle of crossing wires, small, at the top left
    t = np.linspace(0, 2 * math.pi * 3.2, 90)
    rng = np.random.default_rng(3)
    tangle = [(200 + 120 * math.cos(a * 1.0) * (0.55 + 0.45 * math.sin(a * 0.37)) + rng.normal(0, 4),
               120 + 70 * math.sin(a * 1.3) * (0.6 + 0.4 * math.cos(a * 0.29)) + rng.normal(0, 4)) for a in t]
    d.path(tangle, width=4.2)
    # a curved arrow from the tangle down into the grid
    arc = [(370 + 200 * math.sin(a), 90 + 140 * (1 - math.cos(a))) for a in np.linspace(0.05, 1.25, 14)]
    d.path(arc, width=5)
    tip = np.array(arc[-1]); back = tip - (np.array(arc[-1]) - np.array(arc[-3])) / np.linalg.norm(np.array(arc[-1]) - np.array(arc[-3])) * 30
    nrm = np.array([-(tip - back)[1], (tip - back)[0]]) / 30
    d.path([tuple(back + nrm * 17), tuple(tip), tuple(back - nrm * 17)], width=5)
    # eight frames, two columns, read left to right then down (same order as the narration)
    cols, top, bw, bh, gx, gy = (70, 590), 300, 466, 222, 0, 26
    boxes = {}
    for i, name in enumerate(MODULES):
        c, row = i % 2, i // 2
        x0, y0 = cols[c], top + row * (bh + gy)
        d.rect(x0, y0, x0 + bw, y0 + bh, r=18)
        icon(d, name, x0 + 112, y0 + bh / 2, 70)
        boxes[name] = [x0, y0, x0 + bw, y0 + bh]
    # the blob at the top right, scratching its head at the tangle
    cx, cy, r = 960, 105, 62
    d.blob(cx, cy, r, look=(-12, 0), arms=[[(cx - r * .92, cy + r * .2), (cx - r * 1.55, cy + r * .05), (cx - r * 1.95, cy - r * .2)],
                                         [(cx + r * .8, cy - r * .5), (cx + r * 1.2, cy - r * .95), (cx + r * .85, cy - r * 1.25)]],
           legs=[[(cx - r * .35, cy + r * .9), (cx - r * .42, cy + r * 1.45)], [(cx + r * .35, cy + r * .9), (cx + r * .42, cy + r * 1.45)]])
    return d, {'boxes': boxes, 'label_anchor': 'x0+215, centre y'}


def save(name, built):
    d, meta = built
    line, colour = d.render()
    line.save(ART / f'{name}-line.png')
    colour.save(ART / f'{name}-colour.png')
    (ART / f'{name}.geometry.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1, default=float))
    strokes = sum(1 for op in d.ops if op[0] == 'stroke')
    print(name, 'strokes', strokes)


if __name__ == '__main__':
    save('a1-board', board_picture())
    save('a2-modules', modules_picture())
