"""第一版外形上，V/S 挪到背面（后壳，−Z）：按位置算「后壳外表面 → 第一个障碍物」的可用深度。
障碍：主板 B 面（Z −7.4，V0.3 板背由后壳支架托住，板厚变 1.6 时 B 面不动）+ E24R7 B 面器件高度、J5–J8 焊盘上的焊点（按 2.0 高算）、
三条支承带（Y 17/47/75 ±1.2，底面 Z −9.2）、三根螺钉柱（r 2.6）、扬声器占位（X ±10、Y 22–36、底面 Z −15）。
需要的深度 = 键面到开关安装面 7.35 + 键座板 + 板背以外的脚/焊点/线（剪脚 2.3、不剪 3.4，焊点 φ1.6、线 φ1.4 为假设）。
运行：/Applications/FreeCAD.app/Contents/Resources/bin/python v03_back_depth.py → out/v03/背面深度.json
"""
import sys, json, pathlib
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD  # noqa: F401,E402
import Mesh     # noqa: E402
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / 'out' / 'v03'; OUT.mkdir(parents=True, exist_ok=True)
MAIN = pathlib.Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘')
REAR = Mesh.Mesh(str(MAIN / 'hardware/validation/ai-engineering/20261029-pack-v03-printable/print/REAR_SHELL.stl'))
ENV = json.load(open(HERE.parents[4] / 'docs/engineering/项目档案/20261116-外观优化约束清单/E24-R7两面器件包络.json'))
B_FACE = -7.4
PADS = {'J5': [(18.001, 75.301), (21.001, 75.301)], 'J6': [(21.100, 66.599), (21.100, 69.601)],
        'J7': [(21.199, 59.700), (21.199, 56.700)], 'J8': [(4.501, 41.001), (4.501, 38.001)]}
g = lambda bx, by: (bx - 12.0, by + 2.5)          # E24R7 板坐标 → V0.3 全局
obst = []                                          # (x0, x1, y0, y1, z_bottom)
for nm, c in ENV['components'].items():
    if c['side'] != 'B':
        continue
    x0, y0, x1, y1 = c['bbox_xy']; (X0, Y0), (X1, Y1) = g(x0, y0), g(x1, y1)
    obst.append((min(X0, X1), max(X0, X1), min(Y0, Y1), max(Y0, Y1), B_FACE - c['height_mm'], nm))
for nm, ps in PADS.items():
    for bx, by in ps:
        X, Y = g(bx, by); obst.append((X - 1.2, X + 1.2, Y - 1.2, Y + 1.2, B_FACE - 2.0, nm + '焊点'))
for y in (17.0, 47.0, 75.0):
    obst.append((-12.0, 12.0, y - 1.2, y + 1.2, -9.2, f'支承带Y{y:.0f}'))
for x, y in ((-7, 17), (7, 17), (0, 75)):
    obst.append((x - 2.6, x + 2.6, y - 2.6, y + 2.6, -30.0, f'螺钉柱({x},{y})'))
obst.append((-10.0, 10.0, 22.0, 36.0, -15.0, '扬声器'))


def outer_z(x, y):
    h = REAR.nearestFacetOnRay((x, y, -60.0), (0.0, 0.0, 1.0))
    return min(p[2] for p in h.values()) if h else None


def depth(x, y, hu=5.8, hw=4.0):
    """键座板（u 沿 X 半宽 hu、w 沿 Y 半高 hw）投影范围内，外表面到最近障碍的深度。"""
    z0 = outer_z(x, y)
    if z0 is None:
        return None, None, None
    zb, who = B_FACE, '主板B面'
    for x0, x1, y0, y1, z, nm in obst:
        if x1 > x - hu and x0 < x + hu and y1 > y - hw and y0 < y + hw and z < zb:
            zb, who = z, nm
    return round(z0, 2), round(zb - z0, 2), who


need = dict(剪脚=7.35 + 1.2 + 2.3, 不剪=7.35 + 1.2 + 3.4)
rows = []
for y in range(36, 74, 2):
    for x in (-6.0, -3.0, 0.0, 3.0, 6.0):
        z0, d, who = depth(x, float(y))
        if d is not None:
            rows.append(dict(x=x, y=y, outer_z=z0, depth=d, limit=who))
rep = dict(need=need, rows=rows)
(OUT / '背面深度.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
print('需要', need)
for y in range(36, 74, 2):
    r = [e for e in rows if e['y'] == y]
    print(y, ' '.join(f"x{e['x']:+.0f}:{e['depth']:.1f}({e['limit'][:6]})" for e in r))
