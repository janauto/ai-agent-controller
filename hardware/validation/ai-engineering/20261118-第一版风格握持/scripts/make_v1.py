"""三个合并候选：装入核对 + 零件互相干涉、草稿、正式渲染、排版。
运行：python3 make_v1.py --fit | --draft [V1A …] | （无参数）正式 | --compose
渲染器、装入核对、干涉核对都复用 20261116-智慧呆毛-人机外观优化/scripts（E1-A 同一套）。
"""
import sys, json, time, pathlib, warnings
import numpy as np
from PIL import Image, ImageDraw

np.seterr(all='ignore'); warnings.filterwarnings('ignore')
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from form_v1 import V1, ID                      # noqa: E402
sys.path.insert(0, str(ID))
from render import render, orbit_eye            # noqa: E402
from layout import Layout, MARGIN, BT           # noqa: E402
from make_renders import font, VIEWS            # noqa: E402
from make_round3 import measure, overlaps       # noqa: E402
from zhdm_cool3 import COOL4                    # noqa: E402

OUT = HERE.parent / 'out' / 'id'
OUT.mkdir(parents=True, exist_ok=True)
REG = dict(V1)
REG_ALL = dict(REG, E1A=COOL4['E1A'])
W, H, SS = 760, 1000, 2
BG = (246, 244, 240)
TGT = (2.0, -4.0, 60.0)


def check(keys):
    rep = {}
    for k in keys:
        F = REG_ALL[k](); L = Layout(F); fit = L.fit_report(); ov = overlaps(L)
        bad = [r for r in fit if not r['pass_margin']]
        rep[k] = dict(fit=fit, overlaps=ov)
        print(k, F.P['name'], f"装入 {len(fit) - len(bad)}/{len(fit)}", '未过:', [(r['part'], r['fail_points']) for r in bad],
              '| 干涉:', [(o['a'], o['b'], o['depth_mm']) for o in ov], flush=True)
    return rep


def draft(keys):
    d = OUT / 'draft'; d.mkdir(exist_ok=True)
    w, h = 300, 400
    views = [('hero', -28, 13), ('side', 90, 3), ('front', 0, 3), ('back', 152, 14), ('left', -90, 3)]
    sheet = Image.new('RGB', (w * len(views), h * len(keys)), BG)
    for r, k in enumerate(keys):
        F = REG_ALL[k]()
        for c, (vn, yaw, pitch) in enumerate(views):
            sheet.paste(render(F, orbit_eye(TGT, yaw, pitch, 430), TGT, fov=20, W=w, H=h, ss=1), (c * w, r * h))
        ImageDraw.Draw(sheet).text((10, r * h + 8), F.P['name'], font=font(22, True), fill=(30, 30, 30))
        print(k, 'draft', flush=True)
    sheet.save(d / ('draft-' + '-'.join(keys) + '.png'))


def main(keys):
    t0 = time.time()
    rep = {'generated': time.strftime('%Y-%m-%d %H:%M'), 'margin_mm': MARGIN, 'board_thickness_mm': BT, 'variants': {}}
    old = OUT / '尺寸与装入核对.json'
    if old.exists():
        rep['variants'] = {k: v for k, v in json.load(open(old))['variants'].items() if k in REG}
    for k in keys:
        F = REG[k](); L = Layout(F); fit = L.fit_report(); ov = overlaps(L)
        rep['variants'][k] = dict(name=F.P['name'], axis=F.P['axis'], note=F.P['note'], battery=F.P['battery']['label'],
                                  dims=measure(F), key_faces_deg=F.key_faces(), key_az_deg=F.key_az(),
                                  keys_front=F.P.get('keys_front'), back_keys=F.P['keys_back'],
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
    cell_h = H + 190
    sh = Image.new('RGB', (W * len(keys), 150 + cell_h), BG); d = ImageDraw.Draw(sh)
    d.text((40, 30), '第一版风格 × E1-A 握持 · 三个候选', font=font(40, True), fill=(30, 30, 30))
    d.text((40, 88), '握把、前倾、L/R 拇指侧和 V/S 背键都按 E1-A；头部换成第一版的平顶喇叭口，头顶不再有键。实际几何渲染，未实握、未打样。',
           font=font(22), fill=(90, 90, 90))
    for i, k in enumerate(keys):
        c = rep['variants'][k]; b = c['dims']['bbox']; s = c['dims']['sections']
        x0 = i * W; y0 = 140
        sh.paste(Image.open(OUT / f'{k}_hero.png'), (x0, y0))
        yt = y0 + H + 8
        d.text((x0 + 40, yt), c['name'], font=font(30, True), fill=(30, 30, 30))
        d.text((x0 + 40, yt + 44), f"{b['W']:.0f} × {b['D']:.0f} × {b['H']:.0f} mm · 握把周长 {s['z34']['girth']:.0f}", font=font(21), fill=(60, 60, 60))
        ok = c['fit_pass'] and not c['overlaps']
        d.text((x0 + 40, yt + 76), f"元器件装入 {'通过' if ok else '未通过'}（余量 {MARGIN:.1f}）", font=font(20), fill=(60, 60, 60))
    sh.save(OUT / '00-三候选总览.png')
    for k in keys:
        c = rep['variants'][k]; b = c['dims']['bbox']; s = c['dims']['sections']
        sh = Image.new('RGB', (W * 5, H + 300), BG); d = ImageDraw.Draw(sh)
        d.text((40, 30), c['name'], font=font(40, True), fill=(30, 30, 30))
        d.text((40, 90), c['note'], font=font(24), fill=(80, 80, 80))
        labels = [v['label'] for v in VIEWS.values()] + ['内部布置（X 光，掌侧）']
        files = [f'{k}_{vn}.png' for vn in VIEWS] + [f'{k}_xray.png']
        for i, (f, lab) in enumerate(zip(files, labels)):
            sh.paste(Image.open(OUT / f), (i * W, 140))
            d.text((i * W + 40, 140 + H + 12), lab, font=font(24), fill=(70, 70, 70))
        npass = sum(r['pass_margin'] for r in c['fit'])
        line = (f"外形 {b['W']:.0f}×{b['D']:.0f}×{b['H']:.0f} mm　握把 z34：{s['z34']['width']:.0f}×{s['z34']['depth']:.0f}，周长 {s['z34']['girth']:.0f}　"
                f"颈部 z74：{s['z74']['width']:.0f}×{s['z74']['depth']:.0f}，周长 {s['z74']['girth']:.0f}　L/R 朝左前 "
                + ' / '.join(f'{v:.0f}°' for v in c['key_az_deg'].values())
                + f"　装入 {npass}/{len(c['fit'])}（余量 {MARGIN:.1f} mm，板厚按 {BT}），零件互相干涉 {len(c['overlaps'])} 处")
        d.text((40, 140 + H + 60), line, font=font(22), fill=(60, 60, 60))
        d.text((40, 140 + H + 96), '渲染来自实际隐式几何（光线步进），不是生成图；蓝线为装饰，板上没有灯；未实握、未打样、未做结构细节。',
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
