"""E1-A MD R1 按键接线空间核对：J5–J8 焊盘相对键座的位置、键座背后到板 B 面的距离、板长边到壳壁的过线间隙。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python key_wiring.py [--bt 1.2]
只读保存后的原生 FCStd；输出 out/BT*/key_wiring.json。
焊盘坐标（板坐标，Gerber 原点，B 面）取自
hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes/E20C-手工装配与样板验收.md，
装配时以实板丝印为准。线束本身的体积和弯折不在这里核。
"""
import sys, json
sys.path.insert(0, __import__('os').path.dirname(__file__))
from md_common import *   # noqa

BT = float(sys.argv[sys.argv.index('--bt') + 1]) if '--bt' in sys.argv else P['BT']
TAG = f'BT{BT:.1f}'
meta = json.loads((OUT / TAG / 'build_meta.json').read_text())
st = meta['stack']


def frame_of(d):
    o = np.asarray(d['o'], float); n = np.asarray(d['n'], float); n /= np.linalg.norm(n)
    u = np.asarray(d['u'], float); u -= (u @ n) * n; u /= np.linalg.norm(u)
    return Frame(o, u, np.cross(n, u), n)


fr = {k: frame_of(meta['frames'][k]) for k in 'LRVS'}
doc = App.openDocument(str(OUT / TAG / f'ZHDM_E1A_MD_R1_{TAG}.FCStd'))
S = {o.Label: o.Shape.copy() for o in doc.Objects if o.TypeId == 'Part::Feature'}
App.closeDocument(doc.Name)
seatF, seatB, pcb = S['ZHDM_E1A_020_前键座'], S['ZHDM_E1A_021_后键座'], S['PCB_E24R7']
tub, lid = S['ZHDM_E1A_001_前壳'], S['ZHDM_E1A_002_后盖']


def loc(f, p):
    q = np.asarray(p) - f.o
    return [round(float(q @ f.u), 2), round(float(q @ f.w), 2), round(float(q @ f.n), 2)]


PADS = {'J5.1 KEY_LEFT': (18.001, 75.301), 'J5.2 GND': (21.001, 75.301), 'J6.1 KEY_RIGHT': (21.100, 66.599), 'J6.2 GND': (21.100, 69.601),
        'J7.1 KEY_VOICE': (21.199, 59.700), 'J7.2 GND': (21.199, 56.700), 'J8.1 KEY_DRAW': (4.501, 41.001), 'J8.2 GND': (4.501, 38.001)}
rep = dict(BT=BT, pad_source='E20C-手工装配与样板验收.md（板坐标，B 面）', pads={}, switch_to_pcb={}, front_seat_back_to_B_plane=[], board_edge_gap=[])

for k, (bx, by) in PADS.items():
    w = b2w(bx, by, 0.0); vx = Part.Vertex(V(*w))
    rep['pads'][k] = dict(world=[round(float(x), 2) for x in w], in_R_frame=loc(fr['R'], w),
                          to_front_seat=round(seatF.distToShape(vx)[0], 2), to_back_seat=round(seatB.distToShape(vx)[0], 2))

for k in 'LRVS':
    d = S[f'SW_{k}_SKHLAJA010'].distToShape(pcb)
    p = np.array(d[1][0][0])
    rep['switch_to_pcb'][k] = dict(gap=round(d[0], 2), at_local_uws=loc(fr[k], p))

# 前键座背面（s = S_PB）沿 −n 到板 B 面（bz=0 平面）的距离，按 R 帧网格
R = board_R(); bzax = R[:, 2]; o0 = b2w(0, 0, 0)
wl = loc(fr['R'], fr['L'].o)[1]
for ww in np.arange(-11.0, wl + 11.01, 4.0):
    for uu in (-5.5, 0.0, 5.5):
        p = fr['R'].p(uu, ww, st['S_PB']); n = fr['R'].n
        t = float(((o0 - p) @ bzax) / ((-n) @ bzax))
        rep['front_seat_back_to_B_plane'].append(dict(u=uu, w=round(float(ww), 1), gap=round(t, 2)))

# 板两条长边（bx=0 掌侧、bx=24 拇指侧）中线到壳壁：V/S 的线从这里绕到 B 面
for edge in (0.0, 24.0):
    for by in (38, 46, 54, 62, 70, 78):
        vx = Part.Vertex(V(*b2w(edge, by, BT / 2)))
        rep['board_edge_gap'].append(dict(bx=edge, by=by, to_tub=round(tub.distToShape(vx)[0], 2), to_lid=round(lid.distToShape(vx)[0], 2)))

g = [r['gap'] for r in rep['front_seat_back_to_B_plane']]
e = [r['to_tub'] for r in rep['board_edge_gap']]
rep['summary'] = dict(
    J5J6_to_front_seat=[min(rep['pads'][k]['to_front_seat'] for k in rep['pads'] if k[:2] in ('J5', 'J6')),
                        max(rep['pads'][k]['to_front_seat'] for k in rep['pads'] if k[:2] in ('J5', 'J6'))],
    front_seat_back_gap_min_max=[min(g), max(g)], board_edge_to_tub_min_max=[min(e), max(e)])
(OUT / TAG / 'key_wiring.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
print(TAG, json.dumps(rep['summary'], ensure_ascii=False), json.dumps(rep['switch_to_pcb'], ensure_ascii=False))
