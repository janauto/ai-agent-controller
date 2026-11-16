"""生成三个候选的渲染图、X 光布置图、尺寸与装入核对报告。
运行：python3 make_renders.py [--fast]
"""
import sys, json, time, pathlib, hashlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

np.seterr(all='ignore')
import warnings
warnings.filterwarnings('ignore')

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / 'out'
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(HERE))
from zhdm_form import Form, CANDIDATES
from render import render, orbit_eye
from layout import Layout, MARGIN, WALL, CLEAR, BT

FAST = '--fast' in sys.argv
SS = 1 if FAST else 2
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def font(sz, bold=False):
    return ImageFont.truetype(FONT, sz, index=1 if bold else 0)


def measure(F):
    xs = np.arange(-35, 40, 0.4); ys = np.arange(-35, 30, 0.4); zs = np.arange(-1, 126, 0.4)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    d = F.field(X.astype(np.float32), Y.astype(np.float32), Z.astype(np.float32))
    ins = d < 0
    ix = np.where(ins.any(axis=(1, 2)))[0]; iy = np.where(ins.any(axis=(0, 2)))[0]; iz = np.where(ins.any(axis=(0, 1)))[0]
    dims = dict(W=float(xs[ix[-1]] - xs[ix[0]]), D=float(ys[iy[-1]] - ys[iy[0]]), H=float(zs[iz[-1]] - zs[iz[0]]))

    def section(z):
        k = int(round((z - zs[0]) / 0.4))
        m = ins[:, :, k]
        if not m.any():
            return None
        w = float((m.any(axis=1).sum()) * 0.4); dd = float((m.any(axis=0).sum()) * 0.4)
        # 周长：边界像素计数近似 → 用多边形近似更稳：按角度取半径
        cx = (X[:, :, k][m]).mean(); cy = (Y[:, :, k][m]).mean()
        ang = np.linspace(0, 2 * np.pi, 360, endpoint=False)
        r = np.linspace(0, 40, 801)
        pts = []
        for a in ang:
            px = cx + r * np.cos(a); py = cy + r * np.sin(a)
            dv = F.field(px.astype(np.float32), py.astype(np.float32), np.full_like(px, z, dtype=np.float32))
            j = np.where(dv < 0)[0]
            pts.append((px[j[-1]], py[j[-1]]) if len(j) else (cx, cy))
        pts = np.array(pts)
        per = float(np.linalg.norm(np.diff(np.vstack([pts, pts[:1]]), axis=0), axis=1).sum())
        return dict(width=round(w, 1), depth=round(dd, 1), girth=round(per, 1))
    secs = {f'z{z}': section(z) for z in (20, 34, 56, 74, 100)}
    return dict(bbox={k: round(v, 1) for k, v in dims.items()}, sections=secs)


def key_face_angle(F):
    """L/R 键区中心（头帽局部 x=中缝, y=−8 处）的外法线与水平面的夹角；正值 = 朝上前方。"""
    cp = F.P['cap']
    rx, ry, rz = F.cap_r
    lx, ly = cp['split'], -8.0
    lz = rz * np.sqrt(max(0.0, 1 - (lx / rx) ** 2 - (ly / ry) ** 2))
    p = (F.cap_c + F.cap_R @ np.array([lx, ly, lz])).astype(np.float32)
    e = 0.05
    g = np.array([F.field(*(p + np.eye(3, dtype=np.float32)[i] * e)[:, None]) - F.field(*(p - np.eye(3, dtype=np.float32)[i] * e)[:, None]) for i in range(3)]).ravel()
    g /= np.linalg.norm(g)
    return round(float(np.degrees(np.arcsin(g[2]))), 1)


VIEWS = {
    'hero': dict(yaw=-28, pitch=13, label='前 3/4（拇指侧）'),
    'back': dict(yaw=152, pitch=14, label='后 3/4（背键）'),
    'side': dict(yaw=90, pitch=3, label='掌侧轮廓'),
    'front': dict(yaw=0, pitch=3, label='正面'),
}


def main():
    t0 = time.time()
    tgt = (2.0, -2.0, 58.0)
    report = {'generated': time.strftime('%Y-%m-%d %H:%M'), 'margin_mm': MARGIN, 'wall_mm': WALL,
              'clear_mm': CLEAR, 'board_thickness_mm': BT, 'candidates': {}}
    for key in 'ABC':
        F = Form(key)
        L = Layout(F)
        fit = L.fit_report()
        m = measure(F)
        report['candidates'][key] = dict(name=CANDIDATES[key]['name'], note=CANDIDATES[key]['note'],
                                         battery=CANDIDATES[key]['battery']['label'],
                                         dims=m, key_face_up_deg=key_face_angle(F),
                                         back_keys=CANDIDATES[key]['keys_back'],
                                         fit_pass=all(r['pass_margin'] for r in fit), fit=fit)
        for vn, v in VIEWS.items():
            im = render(F, orbit_eye(tgt, v['yaw'], v['pitch'], 430), tgt, fov=20, W=760, H=1000, ss=SS)
            im.save(OUT / f'{key}_{vn}.png')
        print(key, 'done', round(time.time() - t0, 1), 's', flush=True)
    # X 光：A
    F = Form('A'); L = Layout(F)
    for vn, yaw, pitch in (('xray_front', 25, 10), ('xray_side', 90, 3)):
        im = render(F, orbit_eye(tgt, yaw, pitch, 430), tgt, fov=20, W=760, H=1000, ss=SS, xray=L.xray_fn(), xray_alpha=0.16)
        im.save(OUT / f'A_{vn}.png')
    print('xray done', round(time.time() - t0, 1), 's')
    (OUT / '尺寸与装入核对.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
    compose(report)
    print('all done', round(time.time() - t0, 1), 's')


def compose(report):
    BG = (246, 244, 240)
    # 1) 总览：三个候选的前 3/4
    W, H = 760, 1000
    sheet = Image.new('RGB', (W * 3, H + 300), BG)
    d = ImageDraw.Draw(sheet)
    d.text((40, 30), '智慧呆毛 · 人机外观优化初稿（三个候选）', font=font(40, True), fill=(30, 30, 30))
    d.text((40, 88), '同一识别特征：拇指弧白灰分区、低位前双键、同色背双键、掌侧无键、头部只用塑料。渲染来自实际隐式几何，未实握、未打样。',
           font=font(22), fill=(90, 90, 90))
    for i, key in enumerate('ABC'):
        c = report['candidates'][key]
        im = Image.open(OUT / f'{key}_hero.png')
        sheet.paste(im, (i * W, 140))
        b = c['dims']['bbox']; s34 = c['dims']['sections']['z34']; s74 = c['dims']['sections']['z74']
        y0 = 140 + H + 10
        d.text((i * W + 40, y0), c['name'], font=font(32, True), fill=(30, 30, 30))
        d.text((i * W + 40, y0 + 46), f"{b['W']:.0f} × {b['D']:.0f} × {b['H']:.0f} mm（宽×深×高）", font=font(22), fill=(60, 60, 60))
        d.text((i * W + 40, y0 + 78), f"腹部周长 {s34['girth']:.0f} · 颈部周长 {s74['girth']:.0f} mm · 键面法线仰角 {c['key_face_up_deg']:.0f}°",
               font=font(20), fill=(60, 60, 60))
        d.text((i * W + 40, y0 + 108), f"电池占位 {c['battery']} · 装入核对 {'通过' if c['fit_pass'] else '未通过'}",
               font=font(20), fill=(60, 60, 60))
    sheet.save(OUT / '00-三候选总览.png')

    # 2) 每个候选：四视图
    for key in 'ABC':
        c = report['candidates'][key]
        sh = Image.new('RGB', (W * 4, H + 300), BG)
        d = ImageDraw.Draw(sh)
        d.text((40, 30), f"候选 {c['name']}", font=font(40, True), fill=(30, 30, 30))
        d.text((40, 90), c['note'], font=font(24), fill=(80, 80, 80))
        for i, (vn, v) in enumerate(VIEWS.items()):
            sh.paste(Image.open(OUT / f'{key}_{vn}.png'), (i * W, 140))
            d.text((i * W + 40, 140 + H + 12), v['label'], font=font(24), fill=(70, 70, 70))
        b = c['dims']['bbox']; s = c['dims']['sections']
        line = (f"外形 {b['W']:.0f}×{b['D']:.0f}×{b['H']:.0f} mm　腹部 z34：{s['z34']['width']:.0f}×{s['z34']['depth']:.0f}，周长 {s['z34']['girth']:.0f}　"
                f"颈部 z74：{s['z74']['width']:.0f}×{s['z74']['depth']:.0f}，周长 {s['z74']['girth']:.0f}　头部 z100：宽 {s['z100']['width']:.0f}　"
                f"背键 V/S 中心高 {c['back_keys']['V'][1]:.0f}/{c['back_keys']['S'][1]:.0f} mm")
        d.text((40, 140 + H + 60), line, font=font(22), fill=(60, 60, 60))
        d.text((40, 140 + H + 96), '渲染来自实际隐式几何（光线步进），不是生成图；未实握、未打样、未做结构细节。', font=font(20), fill=(120, 120, 120))
        sh.save(OUT / f'{key}-四视图.png')

    # 3) X 光布置（A）
    c = report['candidates']['A']
    sh = Image.new('RGB', (W * 2 + 760, H + 250), BG)
    d = ImageDraw.Draw(sh)
    d.text((40, 30), '候选 A · 内部布置与装入核对（X 光）', font=font(40, True), fill=(30, 30, 30))
    d.text((40, 90), 'E24-R7 板刚体摆放（A 面朝后、B 面朝前，前倾 2.5°），不缩放不镜像；外设为占位包络。', font=font(24), fill=(80, 80, 80))
    sh.paste(Image.open(OUT / 'A_xray_front.png'), (0, 140))
    sh.paste(Image.open(OUT / 'A_xray_side.png'), (W, 140))
    from layout import COL
    items = [('pcb', 'E24-R7 主板（板厚按 1.6）'), ('module', 'ESP32-S3 模组 / 天线端'), ('usb', 'USB-C（底面开口）'),
             ('conn', 'J3/J4 SH1.0 插座'), ('plug', 'SH 插头（开口方向待实物）'), ('battery', f"电池占位 {c['battery']}"),
             ('speaker', '扬声器 1510（竖放，含凸耳预留）'), ('motor', '马达 LD0832AA'), ('switch', 'SKHLAJA010 ×4（L/R 头部，V/S 背部）')]
    x0 = W * 2 + 30; y = 170
    for k, t in items:
        col = tuple(int(255 * v) for v in COL[k])
        d.rectangle([x0, y, x0 + 28, y + 28], fill=col, outline=(60, 60, 60))
        d.text((x0 + 42, y), t, font=font(22), fill=(50, 50, 50)); y += 46
    y += 20
    nfit = len(c['fit']); npass = sum(r['pass_margin'] for r in c['fit'])
    for t in [f'装入核对：{npass}/{nfit} 件通过',
              f'每件四周至少 {MARGIN:.1f} mm（壁厚 {WALL} + 间隙 {CLEAR}）',
              'L/R 开关位于板 Y≤92，天线区只有塑料',
              '背键开关在后壳内侧，键帽+间隙 2.2 mm',
              '名义包络检查，不含公差链、线束、筋柱',
              '与装配路径；未打样']:
        d.text((x0, y), t, font=font(22), fill=(60, 60, 60)); y += 38
    d.text((40, 140 + H + 12), '前右 3/4', font=font(24), fill=(70, 70, 70))
    d.text((W + 40, 140 + H + 12), '掌侧', font=font(24), fill=(70, 70, 70))
    sh.save(OUT / 'A-内部布置X光.png')


if __name__ == '__main__':
    main()
