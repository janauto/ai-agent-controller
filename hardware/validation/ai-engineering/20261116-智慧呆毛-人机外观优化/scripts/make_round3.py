"""第三轮（D1 棱刃家族 E1–E6）：装入核对 + 零件互相干涉核对、渲染、排版。
运行：python3 make_round3.py            正式（约每版 3–4 分钟）
      python3 make_round3.py --fit      只跑装入与干涉核对
      python3 make_round3.py --draft [E1 E2 …]   小图草稿（自查轮廓用）
      python3 make_round3.py --compose  只重排版
      加 --r4：第四轮（E1 前键挪到拇指侧），输出 out/round4/
"""
import sys, json, time, pathlib, warnings
import numpy as np
from PIL import Image, ImageDraw

np.seterr(all='ignore'); warnings.filterwarnings('ignore')
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from zhdm_cool3 import COOL3, COOL4
R4 = '--r4' in sys.argv
REG = COOL4 if R4 else COOL3
OUT = HERE.parent / 'out' / ('round4' if R4 else 'round3')
TITLE = (('智慧呆毛 · 第四轮：E1 的 L/R 键挪到拇指侧', '用户圈出 E1 左前上方：「按键尽量放在侧面，符合人体工学」。形体同 E1，只动前键；左为 E1 原样（键在头顶刃面）对照。实际几何渲染，未实握、未打样。')
         if R4 else ('智慧呆毛 · 第三轮：D1 棱刃家族 6 版', '都保留 D1 的硬朗棱面、凿刃头部即 L/R 键、整体前倾；每版只改一条（比例 / 头部 / 棱面 / 附加件 / 识别件）。实际几何渲染，未实握、未打样。'))
SHEET = '00-第四轮E1前键位置总览.png' if R4 else '00-第三轮D1家族总览.png'
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))
from zhdm_cool3 import COOL3, COOL4
from render import render, orbit_eye
from layout import Layout, MARGIN, BT
from make_renders import font, VIEWS

SS = 2
W, H = 760, 1000
BG = (246, 244, 240)
TGT = (2.0, -4.0, 60.0)
MOVABLE = {'battery', 'speaker', 'motor', 'switch', 'plug'}


def measure(F):
    xs = np.arange(-35, 40, 0.4); ys = np.arange(-50, 38, 0.4); zs = np.arange(-1, 136, 0.4)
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


def overlaps(L, tol=0.05):
    """零件之间的 OBB 分离轴检查（只查外购件/占位件与其他件；板上器件之间、插头与插座不查）。"""
    B = L.boxes; out = []
    for i in range(len(B)):
        for j in range(i + 1, len(B)):
            ni, ki, ci, hi, Ri = B[i][:5]; nj, kj, cj, hj, Rj = B[j][:5]
            if not ({ki, kj} & MOVABLE):
                continue
            if {ki, kj} == {'plug', 'conn'}:
                continue
            axes = [Ri[:, a] for a in range(3)] + [Rj[:, a] for a in range(3)]
            for a in range(3):
                for b in range(3):
                    c = np.cross(Ri[:, a], Rj[:, b])
                    if np.linalg.norm(c) > 1e-6:
                        axes.append(c / np.linalg.norm(c))
            depth = np.inf
            for ax in axes:
                ra = sum(hi[a] * abs(float(np.dot(Ri[:, a], ax))) for a in range(3))
                rb = sum(hj[a] * abs(float(np.dot(Rj[:, a], ax))) for a in range(3))
                dist = abs(float(np.dot(cj - ci, ax)))
                depth = min(depth, ra + rb - dist)
                if depth <= tol:
                    break
            if depth > tol:
                out.append(dict(a=ni, b=nj, depth_mm=round(depth, 2)))
    return out


def check(keys):
    rep = {}
    for k in keys:
        F = REG[k](); L = Layout(F); fit = L.fit_report(); ov = overlaps(L)
        bad = [r for r in fit if not r['pass_margin']]
        rep[k] = dict(fit=fit, overlaps=ov)
        print(k, F.P['name'], f"装入 {len(fit) - len(bad)}/{len(fit)}", '未过:', [(r['part'], r['fail_points']) for r in bad],
              '| 干涉:', [(o['a'], o['b'], o['depth_mm']) for o in ov], flush=True)
    return rep


def draft(keys):
    d = OUT / 'draft'; d.mkdir(exist_ok=True)
    w, h = 300, 400
    views = [('hero', -28, 13), ('side', 90, 3), ('front', 0, 3), ('back', 152, 14)]
    sheet = Image.new('RGB', (w * len(views), h * len(keys)), BG)
    for r, k in enumerate(keys):
        F = REG[k]()
        for c, (vn, yaw, pitch) in enumerate(views):
            im = render(F, orbit_eye(TGT, yaw, pitch, 430), TGT, fov=20, W=w, H=h, ss=1)
            sheet.paste(im, (c * w, r * h))
        ImageDraw.Draw(sheet).text((10, r * h + 8), F.P['name'], font=font(22, True), fill=(30, 30, 30))
        print(k, 'draft', flush=True)
    sheet.save(d / ('draft-' + '-'.join(keys) + '.png'))


def main(keys):
    t0 = time.time()
    rep = {'generated': time.strftime('%Y-%m-%d %H:%M'), 'margin_mm': MARGIN, 'board_thickness_mm': BT, 'variants': {}}
    old = OUT / '尺寸与装入核对.json'
    if old.exists():                       # 只重跑部分版本时保留其他版本的结果
        prev = json.load(open(old))['variants']
        rep['variants'] = {k: prev[k] for k in REG if k in prev}
    for k in keys:
        F = REG[k](); L = Layout(F); fit = L.fit_report(); ov = overlaps(L)
        rep['variants'][k] = dict(name=F.P['name'], axis=F.P['axis'], note=F.P['note'], battery=F.P['battery']['label'],
                                  dims=measure(F), key_faces_deg=F.key_faces(), key_face_up_deg=F.key_face_up(),
                                  key_az_deg=F.key_az() if hasattr(F, 'key_az') else None,
                                  keys_front=F.P.get('keys_front'), keys_front_sw=F.P.get('keys_front_sw'),
                                  board_tilt_deg=F.P['board']['tilt'], back_keys=F.P['keys_back'],
                                  fit_pass=all(r['pass_margin'] for r in fit), overlaps=ov, fit=fit)
        for vn, v in VIEWS.items():
            render(F, orbit_eye(TGT, v['yaw'], v['pitch'], 430), TGT, fov=20, W=W, H=H, ss=SS).save(OUT / f'{k}_{vn}.png')
        render(F, orbit_eye(TGT, 90, 3, 430), TGT, fov=20, W=W, H=H, ss=SS, xray=L.xray_fn(), xray_alpha=0.16).save(OUT / f'{k}_xray.png')
        print(k, round(time.time() - t0, 1), 's', flush=True)
        rep['variants'] = {kk: rep['variants'][kk] for kk in REG if kk in rep['variants']}
        (OUT / '尺寸与装入核对.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    compose(rep)


def compose(rep):
    keys = list(rep['variants'])
    cols = 3; rows = (len(keys) + cols - 1) // cols
    cell_h = H + 170
    sh = Image.new('RGB', (W * cols, 150 + rows * cell_h), BG); d = ImageDraw.Draw(sh)
    d.text((40, 30), TITLE[0], font=font(40, True), fill=(30, 30, 30))
    d.text((40, 88), TITLE[1], font=font(22), fill=(90, 90, 90))
    for i, k in enumerate(keys):
        c = rep['variants'][k]; b = c['dims']['bbox']; s = c['dims']['sections']
        x0 = (i % cols) * W; y0 = 140 + (i // cols) * cell_h
        sh.paste(Image.open(OUT / f'{k}_hero.png'), (x0, y0))
        yt = y0 + H + 8
        d.text((x0 + 40, yt), f"{c['name']}　〔改：{c['axis']}〕", font=font(30, True), fill=(30, 30, 30))
        kd = (f"前键朝左前 {list(c['key_az_deg'].values())[0]:.0f}°" if c.get('key_az_deg') else f"键面仰角 {c['key_face_up_deg']:.0f}°")
        d.text((x0 + 40, yt + 44), f"{b['W']:.0f} × {b['D']:.0f} × {b['H']:.0f} mm · 腹部周长 {s['z34']['girth']:.0f} · {kd}",
               font=font(21), fill=(60, 60, 60))
        ok = c['fit_pass'] and not c['overlaps']
        d.text((x0 + 40, yt + 76), f"电池 {c['battery']} · 装入 {'通过' if ok else '未通过'}", font=font(20), fill=(60, 60, 60))
    sh.save(OUT / SHEET)

    for k in keys:
        c = rep['variants'][k]; b = c['dims']['bbox']; s = c['dims']['sections']
        sh = Image.new('RGB', (W * 5, H + 300), BG); d = ImageDraw.Draw(sh)
        d.text((40, 30), f"{c['name']}（D1 家族，改：{c['axis']}）", font=font(40, True), fill=(30, 30, 30))
        d.text((40, 90), c['note'], font=font(24), fill=(80, 80, 80))
        labels = [v['label'] for v in VIEWS.values()] + ['内部布置（X 光，掌侧）']
        files = [f'{k}_{vn}.png' for vn in VIEWS] + [f'{k}_xray.png']
        for i, (f, lab) in enumerate(zip(files, labels)):
            sh.paste(Image.open(OUT / f), (i * W, 140))
            d.text((i * W + 40, 140 + H + 12), lab, font=font(24), fill=(70, 70, 70))
        npass = sum(r['pass_margin'] for r in c['fit'])
        kf = ' / '.join(f'{v:.0f}°' for v in c['key_faces_deg'].values())
        if c.get('key_az_deg'):
            kf += '，朝左前 ' + ' / '.join(f'{v:.0f}°' for v in c['key_az_deg'].values())
        line = (f"外形 {b['W']:.0f}×{b['D']:.0f}×{b['H']:.0f} mm　腹部 z34：{s['z34']['width']:.0f}×{s['z34']['depth']:.0f}，周长 {s['z34']['girth']:.0f}　"
                f"颈部 z74：{s['z74']['width']:.0f}×{s['z74']['depth']:.0f}，周长 {s['z74']['girth']:.0f}　键面法线仰角 {kf}　"
                f"电池 {c['battery']}　装入 {npass}/{len(c['fit'])}（余量 {MARGIN:.1f} mm，板厚按 {BT}），零件互相干涉 {len(c['overlaps'])} 处")
        d.text((40, 140 + H + 60), line, font=font(22), fill=(60, 60, 60))
        d.text((40, 140 + H + 96), '渲染来自实际隐式几何（光线步进），不是生成图；撞色为涂装或嵌条，板上没有灯；未实握、未打样、未做结构细节。',
               font=font(20), fill=(120, 120, 120))
        sh.save(OUT / f'{k}-五视图.png')
    print('composed')


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    keys = args or list(REG)
    if '--fit' in sys.argv:
        check(keys)
    elif '--draft' in sys.argv:
        draft(keys)
    elif '--compose' in sys.argv:
        compose(json.load(open(OUT / '尺寸与装入核对.json')))
    else:
        main(keys)
