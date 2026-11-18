"""第一版风格 × E1-A 握持：三个合并候选（2026-11-18）。

用户：「风格类似第一版id，但是像现在最新版一样符合手握的人体工学」；
「在现有元器件能够合理装配进去的情况下，尽量做成像最终板那样的握持设计」。

不变量（来自 E1-A）：握把棱面截面与尺寸、前倾 8°、主板位置、L/R 在正面左棱面拇指落点（z82 / z68）、
V/S 在背面指腹处（z66 / z48）、背面食指凹鞍。
换成第一版的：平顶喇叭口头部（头顶不再有键）、暖浅灰机身 + 炭灰键、头下一道蓝色指示线（装饰，板上没有灯）。
坐标同 E1-A：+X 掌侧、+Y 后、+Z 上，底面 Z=0，正面 −Y；v = y + tan(前倾)·z。
"""
import sys, pathlib
import numpy as np

ID = pathlib.Path(__file__).resolve().parents[2] / '20261116-智慧呆毛-人机外观优化' / 'scripts'
sys.path.insert(0, str(ID))
from zhdm_cool import N, lin, plane, rrect, groove           # noqa: E402
from zhdm_cool3 import SlimFrontKeys, Slim, Facet, chain, S2  # noqa: E402
from zhdm_form import smin, smax                               # noqa: E402

f32 = np.float32
SIDE = ('R', 'L', 'B', 'F1', 'F2', 'CFL', 'CFR', 'CBL', 'CBR')

# 第一版配色：暖浅灰机身、炭灰按键、蓝色指示线（selected-ID01-six-views）
PAL_V1 = dict(metal=(206, 202, 194), dark=(214, 210, 203), key=(66, 68, 72), accent=(64, 150, 255), grip=(70, 72, 76))
SPEC_V1 = dict(metal=(0.10, 22), dark=(0.08, 18), key=(0.30, 60), accent=(0.3, 40), grip=(0.03, 8))


def ease_in(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t


class FlareBase(SlimFrontKeys):
    """E1-A 握把；头部各棱面在 z0 以上按 t² 向外张开成喇叭口，顶上一刀平顶。"""
    K = 1.6
    PAL = PAL_V1
    SPEC = SPEC_V1
    MAT = {}
    CREASES = ()
    FLARE = dict(z0=89.0, z1=113.0, R=7.5, L=4.0, B=7.5, F=4.0)
    TOP = ((0.0, -0.10, 1.0), (0.0, 0.0, 115.5))      # 平顶：法线略朝前（随前倾）
    CAP = 2.2                                          # 顶盘分缝离顶面的距离（照片里平顶是一圈圆盘）
    LINE = dict(z=88.0, hw=0.45, half=5.0)             # 头下指示线（正面中线两侧各 5）

    def define(self):
        d = Slim.define(self)
        for k in ('VIS', 'BT', 'TL'):                  # 去掉 E1 的凿刃头
            d.pop(k)
        d['TOP'] = (N(*self.TOP[0]), self.TOP[1])
        return d

    def flare_amt(self, z):
        f = self.FLARE
        return ease_in((z - f['z0']) / (f['z1'] - f['z0']))

    def planes(self, x, y, z):
        d, v = Facet.planes(self, x, y, z)
        f = self.FLARE
        s = self.flare_amt(z)
        amt = dict(R=f['R'], L=f['L'], B=f['B'], F1=f['F'], F2=f['F'],
                   CFL=(f['F'] + f['L']) * S2, CFR=(f['F'] + f['R']) * S2, CBL=(f['B'] + f['L']) * S2, CBR=(f['B'] + f['R']) * S2)
        for k in SIDE:
            d[k] = d[k] - f32(amt[k]) * s
        return d, v

    def extra_regions(self, x, y, z, v, n, d, prts, pact, alb, spec, gloss, seam, holes):
        super().extra_regions(x, y, z, v, n, d, prts, pact, alb, spec, gloss, seam, holes)
        L = self.LINE
        front = n[:, 1] < -0.55
        m = front & (np.abs(z - L['z']) < L['hw']) & (np.abs(x) < L['half'])
        alb[m] = lin(self.PAL['accent']); spec[m] = 0.3
        nt = np.asarray(N(*self.TOP[0]), float); p0 = np.asarray(self.TOP[1], float)
        ztop = p0[2] - (nt[0] * (x - p0[0]) + nt[1] * (v - p0[1])) / nt[2]
        side = np.abs(n[:, 2]) < 0.85
        seam *= np.where(side, groove(z - (ztop - self.CAP), 0.30, 0.7), 1.0)


class V1A(FlareBase):
    key = 'V1A'
    P = dict(SlimFrontKeys.P, name='V1-A 棱面喇叭', short='棱面喇叭', axis='头部 = 第一版喇叭口（棱面）',
             note='E1-A 握把原样；头部的棱面在 z89 以上顺势张开成喇叭口（掌侧、背侧张 7.5，拇指侧、正面张 4），顶上平切成一圈平顶盘；暖浅灰 + 炭灰键。')


class V1B(FlareBase):
    """圆口喇叭：棱面握把 + 椭圆喇叭头，大圆角融合，最接近第一版打印件。"""
    key = 'V1B'
    P = dict(SlimFrontKeys.P, name='V1-B 圆口喇叭', short='圆口喇叭', axis='头部 = 第一版喇叭口（圆口）',
             note='E1-A 握把原样；头部换成第一版那样的椭圆平顶喇叭口，圆心偏向掌侧和背侧，用大圆角和棱面握把融合；暖浅灰 + 炭灰键。')
    HEAD = dict(z0=84.0, z1=115.5, cx=(1.0, 2.6), cv=(1.0, 2.4), a=(11.0, 23.5), b=(10.0, 21.5), k=4.0)
    FLARE = dict(z0=200.0, z1=201.0, R=0.0, L=0.0, B=0.0, F=0.0)

    def field(self, x, y, z):
        base = super().field(x, y, z)
        h = self.HEAD
        v = y + f32(self.t) * z
        t = np.clip((z - h['z0']) / (h['z1'] - h['z0']), 0.0, 1.0)
        e = t * t
        cx = h['cx'][0] + (h['cx'][1] - h['cx'][0]) * e
        cv = h['cv'][0] + (h['cv'][1] - h['cv'][0]) * e
        a = h['a'][0] + (h['a'][1] - h['a'][0]) * e
        b = h['b'][0] + (h['b'][1] - h['b'][0]) * e
        q = np.sqrt(((x - cx) / a) ** 2 + ((v - cv) / b) ** 2)
        ell = (q - 1.0) * np.minimum(a, b)
        top = plane(x, v, z, N(*self.TOP[0]), self.TOP[1])
        head = smax(smax(ell, top, 1.8), h['z0'] - 6.0 - z, 1.0)
        return smin(base, head, h['k'])


class V1C(FlareBase):
    """虎口托：喇叭口主要往掌侧和背侧张（像握把上沿搭在虎口上），拇指侧几乎不张，不挡 L/R；掌侧一块炭灰握感区。"""
    key = 'V1C'
    P = dict(SlimFrontKeys.P, name='V1-C 虎口托', short='虎口托', axis='头部 = 偏置喇叭口 + 握感区',
             note='喇叭口偏向掌侧（张 9）和背侧（张 8），搭在虎口上；拇指侧只张 1.5、正面 2.5，不挡 L/R；平顶朝后仰 6°；掌侧一块炭灰握感区（第一版的软胶面）。')
    FLARE = dict(z0=87.0, z1=113.0, R=9.0, L=1.5, B=8.0, F=2.5)
    TOP = ((0.0, 0.10, 1.0), (0.0, 0.0, 115.0))
    PANEL = dict(z=(22.0, 80.0), r=7.0)

    def extra_regions(self, x, y, z, v, n, d, prts, pact, alb, spec, gloss, seam, holes):
        super().extra_regions(x, y, z, v, n, d, prts, pact, alb, spec, gloss, seam, holes)
        # 掌侧握感区：圆角长条，嵌在掌侧面中段
        P_ = self.PANEL
        palm = n[:, 0] > 0.55
        zc = (P_['z'][0] + P_['z'][1]) / 2; hz = (P_['z'][1] - P_['z'][0]) / 2
        rr = rrect(v - 2.0, z - zc, 0.0, 0.0, 9.0, hz, P_['r'])
        m = palm & (rr < 0)
        alb[m] = lin(self.PAL['grip']); spec[m] = self.SPEC['grip'][0]; gloss[m] = self.SPEC['grip'][1]
        seam *= np.where(palm, groove(rr, 0.28, 0.6), 1.0)


V1 = {c.key: c for c in (V1A, V1B, V1C)}
