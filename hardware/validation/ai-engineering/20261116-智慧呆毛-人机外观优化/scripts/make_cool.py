"""第二轮（炫酷方向 D1/D2/D3）：渲染、X 光、尺寸与装入核对、排版。
运行：python3 make_cool.py [--fast]
"""
import sys, json, time, pathlib, warnings
import numpy as np
from PIL import Image, ImageDraw

np.seterr(all='ignore'); warnings.filterwarnings('ignore')
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / 'out' / 'round2'
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))
from zhdm_cool import COOL
from render import render, orbit_eye
from layout import Layout, MARGIN, WALL, CLEAR, BT, COL
from make_renders import font, VIEWS

SS = 1 if '--fast' in sys.argv else 2
W, H = 760, 1000
BG = (246, 244, 240)


def measure(F):
    xs = np.arange(-35, 40, 0.4); ys = np.arange(-48, 36, 0.4); zs = np.arange(-1, 126, 0.4)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    ins = F.field(X.astype(np.float32), Y.astype(np.float32), Z.astype(np.float32)) < 0
    ix = np.where(ins.any(axis=(1, 2)))[0]; iy = np.where(ins.any(axis=(0, 2)))[0]; iz = np.where(ins.any(axis=(0, 1)))[0]
    bbox = dict(W=round(float(xs[ix[-1]] - xs[ix[0]]), 1), D=round(float(ys[iy[-1]] - ys[iy[0]]), 1), H=round(float(zs[iz[-1]] - zs[iz[0]]), 1))

    def section(z):
        k = int(round((z - zs[0]) / 0.4)); m = ins[:, :, k]
        cx = X[:, :, k][m].mean(); cy = Y[:, :, k][m].mean()
        ang = np.linspace(0, 2 * np.pi, 360, endpoint=False); r = np.linspace(0, 45, 901)
        pts = []
        for a in ang:
            px = cx + r * np.cos(a); py = cy + r * np.sin(a)
            dv = F.field(px.astype(np.float32), py.astype(np.float32), np.full_like(px, z, dtype=np.float32))
            j = np.where(dv < 0)[0]; pts.append((px[j[-1]], py[j[-1]]))
        pts = np.array(pts)
        per = float(np.linalg.norm(np.diff(np.vstack([pts, pts[:1]]), axis=0), axis=1).sum())
        return dict(width=round(float(np.ptp(pts[:, 0])), 1), depth=round(float(np.ptp(pts[:, 1])), 1), girth=round(per, 1))
    return dict(bbox=bbox, sections={f'z{z}': section(z) for z in (34, 74)})


def main():
    t0 = time.time(); tgt = (2.0, -4.0, 58.0)
    rep = {'generated': time.strftime('%Y-%m-%d %H:%M'), 'margin_mm': MARGIN, 'board_thickness_mm': BT, 'directions': {}}
    for key, C in COOL.items():
        F = C(); L = Layout(F); fit = L.fit_report()
        rep['directions'][key] = dict(name=F.P['name'], note=F.P['note'], battery=F.P['battery']['label'],
                                      dims=measure(F), key_face_up_deg=F.key_face_up(), board_tilt_deg=F.P['board']['tilt'],
                                      back_keys=F.P['keys_back'], fit_pass=all(r['pass_margin'] for r in fit), fit=fit)
        for vn, v in VIEWS.items():
            render(F, orbit_eye(tgt, v['yaw'], v['pitch'], 430), tgt, fov=20, W=W, H=H, ss=SS).save(OUT / f'{key}_{vn}.png')
        render(F, orbit_eye(tgt, 90, 3, 430), tgt, fov=20, W=W, H=H, ss=SS, xray=L.xray_fn(), xray_alpha=0.16).save(OUT / f'{key}_xray.png')
        print(key, round(time.time() - t0, 1), 's', flush=True)
    (OUT / '尺寸与装入核对.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    compose(rep)


def compose(rep):
    keys = list(rep['directions'])
    sh = Image.new('RGB', (W * 3, H + 300), BG); d = ImageDraw.Draw(sh)
    d.text((40, 30), '智慧呆毛 · 第二轮：三个炫酷方向', font=font(40, True), fill=(30, 30, 30))
    d.text((40, 88), '弃用竖立圆柱身 + 圆鼓头；改硬朗截面、斜切头部、前倾站姿、深色撞色。功能布局与 E24-R7 装入不变。实际几何渲染，未实握、未打样。',
           font=font(22), fill=(90, 90, 90))
    for i, k in enumerate(keys):
        c = rep['directions'][k]; b = c['dims']['bbox']; s = c['dims']['sections']
        sh.paste(Image.open(OUT / f'{k}_hero.png'), (i * W, 140))
        y0 = 140 + H + 10
        d.text((i * W + 40, y0), c['name'], font=font(32, True), fill=(30, 30, 30))
        d.text((i * W + 40, y0 + 46), f"{b['W']:.0f} × {b['D']:.0f} × {b['H']:.0f} mm（宽×深×高）", font=font(22), fill=(60, 60, 60))
        d.text((i * W + 40, y0 + 78), f"腹部周长 {s['z34']['girth']:.0f} · 颈部周长 {s['z74']['girth']:.0f} mm · 键面法线仰角 {c['key_face_up_deg']:.0f}°",
               font=font(20), fill=(60, 60, 60))
        d.text((i * W + 40, y0 + 108), f"电池占位 {c['battery']} · 装入核对 {'通过' if c['fit_pass'] else '未通过'}", font=font(20), fill=(60, 60, 60))
    sh.save(OUT / '00-第二轮三方向总览.png')

    for k in keys:
        c = rep['directions'][k]; b = c['dims']['bbox']; s = c['dims']['sections']
        sh = Image.new('RGB', (W * 5, H + 300), BG); d = ImageDraw.Draw(sh)
        d.text((40, 30), f"方向 {c['name']}", font=font(40, True), fill=(30, 30, 30))
        d.text((40, 90), c['note'], font=font(24), fill=(80, 80, 80))
        labels = [v['label'] for v in VIEWS.values()] + ['内部布置（X 光，掌侧）']
        files = [f'{k}_{vn}.png' for vn in VIEWS] + [f'{k}_xray.png']
        for i, (f, lab) in enumerate(zip(files, labels)):
            sh.paste(Image.open(OUT / f), (i * W, 140))
            d.text((i * W + 40, 140 + H + 12), lab, font=font(24), fill=(70, 70, 70))
        npass = sum(r['pass_margin'] for r in c['fit'])
        line = (f"外形 {b['W']:.0f}×{b['D']:.0f}×{b['H']:.0f} mm　腹部 z34：{s['z34']['width']:.0f}×{s['z34']['depth']:.0f}，周长 {s['z34']['girth']:.0f}　"
                f"颈部 z74：{s['z74']['width']:.0f}×{s['z74']['depth']:.0f}，周长 {s['z74']['girth']:.0f}　键面法线仰角 {c['key_face_up_deg']:.0f}°　"
                f"背键 V/S 中心高 {c['back_keys']['V'][1]:.0f}/{c['back_keys']['S'][1]:.0f}　装入 {npass}/{len(c['fit'])}（余量 {MARGIN:.1f} mm，板厚按 {BT}）")
        d.text((40, 140 + H + 60), line, font=font(22), fill=(60, 60, 60))
        d.text((40, 140 + H + 96), '渲染来自实际隐式几何（光线步进），不是生成图；橙/青色为涂装或嵌条，板上没有灯；未实握、未打样、未做结构细节。',
               font=font(20), fill=(120, 120, 120))
        sh.save(OUT / f'{k}-五视图.png')
    print('composed')


if __name__ == '__main__':
    if '--compose' in sys.argv:
        compose(json.load(open(OUT / '尺寸与装入核对.json')))
    else:
        main()
