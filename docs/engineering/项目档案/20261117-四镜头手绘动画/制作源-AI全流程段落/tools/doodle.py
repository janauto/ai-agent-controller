"""Hand-drawn marker doodle primitives for style 4 (black marker line art, white interiors, one orange accent).

Every picture is written twice from the same strokes: a pure black-on-white line drawing (what the pen traces)
and a flat-colour version (same lines over flat fills). Both are rendered supersampled and downsampled together,
so the lines register exactly when line_first.py aligns them.
"""
import math
import numpy as np
from PIL import Image, ImageDraw

ORANGE = (240, 138, 36)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
SS = 3  # supersampling factor


def resample(points, step, closed=False):
    pts = [np.asarray(p, float) for p in points]
    if closed:
        pts = pts + [pts[0]]
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        seg = b - a
        n = max(1, int(math.ceil(np.linalg.norm(seg) / step)))
        for k in range(1, n + 1):
            out.append(a + seg * k / n)
    arr = np.array(out)
    if closed:
        arr = arr[:-1]
    return arr


class Doodle:
    def __init__(self, width, height, seed=1, wobble=1.3, line=5.5):
        self.w, self.h = width, height
        self.rng = np.random.default_rng(seed)
        self.wobble, self.line = wobble, line
        self.ops = []  # ('fill', polygon, colour) | ('stroke', points, width) | ('dot', centre, r, colour)

    # -- geometry --------------------------------------------------------------------------------------------
    def _wobble(self, pts, closed):
        if len(pts) < 3 or self.wobble <= 0:
            return pts
        seg = np.diff(np.vstack([pts, pts[:1]]) if closed else pts, axis=0)
        lengths = np.linalg.norm(seg, axis=1)
        s = np.concatenate([[0], np.cumsum(lengths)])[:len(pts)]
        total = s[-1] + (lengths[-1] if closed else 0)
        tang = np.gradient(pts, axis=0)
        if closed:
            tang = np.roll(pts, -1, axis=0) - np.roll(pts, 1, axis=0)
        norm = np.stack([-tang[:, 1], tang[:, 0]], 1)
        norm /= np.maximum(np.linalg.norm(norm, axis=1, keepdims=True), 1e-9)
        if closed:
            k1, k2 = self.rng.integers(2, 5), self.rng.integers(5, 9)
            f = (0.65 * np.sin(2 * math.pi * k1 * s / total + self.rng.uniform(0, 6.3))
                 + 0.35 * np.sin(2 * math.pi * k2 * s / total + self.rng.uniform(0, 6.3)))
        else:
            l1, l2 = self.rng.uniform(140, 260), self.rng.uniform(45, 80)
            f = (0.65 * np.sin(2 * math.pi * s / l1 + self.rng.uniform(0, 6.3))
                 + 0.35 * np.sin(2 * math.pi * s / l2 + self.rng.uniform(0, 6.3)))
            taper = np.minimum(1, np.minimum(s, s[-1] - s) / 18 + 0.25)
            f = f * taper
        return pts + norm * (f * self.wobble)[:, None]

    def path(self, points, closed=False, width=None, wobble=True):
        pts = resample(points, 3.0, closed)
        if wobble:
            pts = self._wobble(pts, closed)
        self.ops.append(('stroke', pts, closed, width or self.line))
        return pts

    def fill(self, points, colour):
        self.ops.append(('fill', resample(points, 3.0, True), colour))

    # -- shapes ----------------------------------------------------------------------------------------------
    def rect(self, x0, y0, x1, y1, r=0, width=None, fill=None):
        pts = rounded_rect(x0, y0, x1, y1, r)
        if fill:
            self.fill(pts, fill)
        return self.path(pts, closed=True, width=width)

    def circle(self, cx, cy, r, width=None, fill=None, n=None):
        n = n or max(24, int(r * 1.2))
        pts = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        if fill:
            self.fill(pts, fill)
        return self.path(pts, closed=True, width=width)

    def polygon(self, pts, width=None, fill=None):
        if fill:
            self.fill(pts, fill)
        return self.path(pts, closed=True, width=width)

    def arrow_line(self, a, b, head=22, width=None):
        """A dimension line with an open arrowhead at both ends (each head is its own stroke)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]])
        self.path([a, b], width=width)
        for tip, sign in ((a, 1), (b, -1)):
            self.path([tip + sign * d * head + n * head * 0.55, tip, tip + sign * d * head - n * head * 0.55], width=width)

    def blob(self, cx, cy, r, arms=(), legs='stand', look=(0, 0)):
        """The style-4 character: a solid black round blob, two white dot eyes, a small white smile, stick limbs.

        arms: list of polylines (each a list of points) starting near the body edge; legs: 'stand' or list of polylines.
        """
        self.circle(cx, cy, r, fill=BLACK, width=self.line)
        ex, ey = r * 0.30 + look[0], -r * 0.12 + look[1]
        er = r * 0.13
        for sx in (-1, 1):
            self.circle(cx + sx * ex, cy + ey, er, fill=WHITE, width=max(2.5, self.line * 0.5), n=18)
        # smile: a closed crescent so the white mouth stays its own region inside the black body
        mx, my = cx + look[0] * 0.8, cy + r * 0.30 + look[1] * 0.5
        top = [(mx + r * 0.30 * math.cos(t), my - r * 0.06 + r * 0.10 * math.sin(t)) for t in np.linspace(0.15, math.pi - 0.15, 9)]
        bottom = [(mx + r * 0.30 * math.cos(t), my - r * 0.06 + r * 0.22 * math.sin(t)) for t in np.linspace(math.pi - 0.15, 0.15, 9)]
        self.polygon(top + bottom, fill=WHITE, width=max(2.5, self.line * 0.5))
        for arm in arms:
            self.path(arm, width=self.line * 0.95)
        if legs == 'stand':
            for sx in (-1, 1):
                hip = (cx + sx * r * 0.38, cy + r * 0.92)
                foot = (cx + sx * r * 0.50, cy + r * 1.75)
                self.path([hip, foot, (foot[0] + sx * r * 0.28, foot[1])], width=self.line * 0.95)
        else:
            for leg in legs:
                self.path(leg, width=self.line * 0.95)

    def ip(self, cx, cy, r, look=(-1.0, 0.0)):
        """The user's IP (Figma 『ip汇报』 node 792:1710, 2026-11-20): a solid black round body and two big white eyes
        with black pupils turned to where it looks; the eye on the look side is a little flatter (as in the Figma
        hero), no mouth, no limbs. look: direction (any length) the pupils and eyes turn to."""
        lx, ly = look
        n = math.hypot(lx, ly) or 1.0
        lx, ly = lx / n, ly / n
        self.circle(cx, cy, r, fill=BLACK, width=self.line)
        sx_, sy_ = lx * r * 0.10, ly * r * 0.07                 # the eyes slide a little toward the look
        flat = -1 if lx < 0 else 1                              # the flatter eye sits on the look side
        for side in (-1, 1):                                    # sizes read off the Figma hero (eye ~0.38 r, flat 0.42 x 0.26 r)
            rx, ry, k = (0.42, 0.26, 0.76) if side == flat else (0.38, 0.38, 0.52)
            ex, ey = cx + side * 0.42 * r + sx_, cy - 0.12 * r + sy_
            pts = [(ex + rx * r * math.cos(t), ey + ry * r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 32, endpoint=False)]
            self.polygon(pts, fill=WHITE, width=max(2.5, self.line * 0.5))
            pr = min(rx, ry) * r * k
            m = 0.68 if side == flat else 0.80                 # leave a thin white rim beyond the pupil, as in Figma
            px, py = ex + lx * (rx * r - pr) * m, ey + ly * (ry * r - pr) * m
            self.circle(px, py, pr, fill=BLACK, width=max(2.0, self.line * 0.4), n=18)

    def v_hand(self, hand, angle=0.0, size=1.0):
        """A closed white mitten with two fingers up (the V / "two fingers wide" gesture)."""
        pts = [(-15, 12), (-18, 0), (-13, -8), (-20, -50), (-15, -57), (-8, -54), (-3, -12), (3, -12), (9, -55),
               (16, -58), (21, -51), (14, -6), (18, 2), (14, 13), (0, 17)]
        self.polygon(_place(pts, hand, angle, size), fill=WHITE, width=max(3.5, self.line * 0.8))

    def thumbs_up(self, hand, angle=0.0, size=1.0):
        pts = [(-20, 24), (-21, -4), (-12, -10), (-13, -44), (-5, -50), (2, -44), (3, -12), (20, -10), (24, 0),
               (23, 24), (2, 28)]
        self.polygon(_place(pts, hand, angle, size), fill=WHITE, width=max(3.5, self.line * 0.8))

    # -- render ----------------------------------------------------------------------------------------------
    def render(self):
        W, H = self.w * SS, self.h * SS
        line = Image.new('L', (W, H), 255)
        colour = Image.new('RGB', (W, H), WHITE)
        dl, dc = ImageDraw.Draw(line), ImageDraw.Draw(colour)
        for op in self.ops:
            if op[0] == 'fill':
                dc.polygon([tuple(p * SS) for p in op[1]], fill=op[2])
        for op in self.ops:
            if op[0] == 'stroke':
                _, pts, closed, width = op
                p = [tuple(q * SS) for q in pts]
                if closed:
                    p = p + p[:2]
                w = max(1, int(round(width * SS)))
                for d in (dl, dc):
                    d.line(p, fill=0 if d is dl else BLACK, width=w, joint='curve')
                    r = w / 2
                    for q in (p[0], p[-1]):
                        d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=0 if d is dl else BLACK)
        line = line.resize((self.w, self.h), Image.LANCZOS)
        colour = colour.resize((self.w, self.h), Image.LANCZOS)
        # keep the line drawing strictly black-on-white: snap the antialiased edge to the nearest of the two
        line = line.point(lambda v: 0 if v < 140 else 255)
        return line.convert('RGB'), colour


def _place(pts, at, angle, size):
    c, s_ = math.cos(angle), math.sin(angle)
    return [(at[0] + size * (x * c - y * s_), at[1] + size * (x * s_ + y * c)) for x, y in pts]


def rounded_rect(x0, y0, x1, y1, r):
    if r <= 0:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for a in np.linspace(a0, a0 + 90, 7):
            pts.append((cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))))
    return pts
