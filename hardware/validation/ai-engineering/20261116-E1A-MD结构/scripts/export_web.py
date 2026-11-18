"""E1-A MD R1 键模块网格导出：给 Three.js 装配动画页（scripts/key_assembly_web.html）用。

运行：/Applications/FreeCAD.app/Contents/Resources/bin/python export_web.py
只读保存后的原生 FCStd（键叠层与板厚无关，取 BT1.6），输出 out/web/key_mesh.json，
再由 build_web.py 嵌进单文件 HTML。

坐标：每个模块用下键的键帧（前键 R、后键 S）做模块坐标，x = u、y = w、z = n（键面外法线），单位 mm。
每个零件导出两份：整件 full，和剖开一半的 sec（只留 u ≤ 0 一侧，剖面是 CAD 求交得到的真实截面）。
开关拆成本体（含卡脚）和按杆两件，按杆才能单独动；卡脚剪前的那一截（安装面下 3.5，目录值）另成一件。
"""
import sys, os, json, base64
sys.path.insert(0, os.path.dirname(__file__))
from md_common import *   # noqa

TAG = 'BT1.6'
meta = json.loads((OUT / TAG / 'build_meta.json').read_text())
st = meta['stack']
sw = P['sw']


def frame_of(d):
    o = np.asarray(d['o'], float); n = np.asarray(d['n'], float); n /= np.linalg.norm(n)
    u = np.asarray(d['u'], float); u -= (u @ n) * n; u /= np.linalg.norm(u)
    return Frame(o, u, np.cross(n, u), n)


fr = {k: frame_of(meta['frames'][k]) for k in 'LRVS'}
doc = App.openDocument(str(OUT / TAG / f'ZHDM_E1A_MD_R1_{TAG}.FCStd'))
S = {o.Label: o.Shape.copy() for o in doc.Objects if o.TypeId == 'Part::Feature'}
App.closeDocument(doc.Name)

Q = 0.004   # 量化步长 mm（Int16 → ±131 mm）

MODS = {
    'front': dict(k0='R', keys=dict(L='ZHDM_E1A_010_键帽L', R='ZHDM_E1A_011_键帽R'), shell='ZHDM_E1A_001_前壳', other='ZHDM_E1A_002_后盖',
                  seat='ZHDM_E1A_020_前键座', screws=['M2x5_键座前_1', 'M2x5_键座前_2'], screw_uw=meta['front_screws'], uv=(-9.0, 9.0, -13.0, 27.0)),
    'back': dict(k0='S', keys=dict(V='ZHDM_E1A_012_键帽V', S='ZHDM_E1A_013_键帽S'), shell='ZHDM_E1A_002_后盖', other='ZHDM_E1A_001_前壳',
                 seat='ZHDM_E1A_021_后键座', screws=['M2x5_键座后_1', 'M2x5_键座后_2'], screw_uw=meta['back_screws'], uv=(-12.0, 12.0, -8.0, 25.0)),
}
ROT = dict(L=False, R=False, V=True, S=True)     # V/S 开关竖放，卡脚沿 w 排


def mesh(shape, f0, tol):
    pts, tris = shape.tessellate(tol)
    p = np.array([[v.x, v.y, v.z] for v in pts], float)
    M = np.stack([f0.u, f0.w, f0.n], 1)
    q = (p - f0.o) @ M
    t = np.array(tris, np.int64).reshape(-1, 3)
    if len(t):
        a, b, c = q[t[:, 0]], q[t[:, 1]], q[t[:, 2]]
        vol = np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6
        if vol < 0:
            t = t[:, [0, 2, 1]]
    qi = np.round(q / Q).astype(np.int16)
    assert np.abs(q).max() < 32000 * Q, np.abs(q).max()
    idx = t.astype(np.uint32 if len(q) > 65535 else np.uint16)
    return dict(p=base64.b64encode(qi.tobytes()).decode(), i=base64.b64encode(idx.tobytes()).decode(),
                v=int(len(q)), t=int(len(t)), i32=bool(len(q) > 65535))


def two(shape, f0, tol, half):
    out = dict(full=mesh(shape, f0, tol))
    c = shape.common(half)
    out['sec'] = mesh(c, f0, tol) if c.Volume > 1e-6 else None
    return out


rep = dict(source=f'out/{TAG}/ZHDM_E1A_MD_R1_{TAG}.FCStd', quant=Q, stack=st,
           sw=dict(H_body=sw['H_body'], H_tot=sw['H_tot'], travel=sw['travel'], force_N=sw['force_N'], lead_len=sw['lead_len'],
                   lead_trim=sw['lead_trim'], pitch=sw['pitch'], hole=sw['hole']), plate_t=P['plate_t'], modules={})
stats = {}
for mk, m in MODS.items():
    f0 = fr[m['k0']]
    half = box_local(f0, -90, 0, -140, 140, -80, 40)
    parts = {}
    loc = lambda p: [round(float((np.asarray(p) - f0.o) @ a), 4) for a in (f0.u, f0.w, f0.n)]
    patch = S[m['shell']].common(box_local(f0, *m['uv'], -6.6, 1.0))
    parts['shell'] = two(patch, f0, 0.02, half)
    parts['seat'] = two(S[m['seat']], f0, 0.01, half)
    for i, nm in enumerate(m['screws']):
        parts[f'screw{i}'] = two(S[nm], f0, 0.01, half)
    keys = {}
    for k, cap in m['keys'].items():
        fk = fr[k]
        parts[f'cap{k}'] = two(S[cap], f0, 0.008, half)
        swS = S[f'SW_{k}_SKHLAJA010']
        s_split = st['S_MF'] + sw['H_body'] - 0.005
        parts[f'stem{k}'] = two(swS.common(box_local(fk, -5, 5, -5, 5, s_split, 0.0)), f0, 0.005, half)
        parts[f'body{k}'] = two(swS.common(box_local(fk, -6, 6, -6, 6, -20, s_split)), f0, 0.005, half)
        s_cut = st['S_MF'] - P['plate_t'] - sw['lead_trim']          # 剪后脚端 −9.75
        s_raw = st['S_MF'] - sw['lead_len']                          # 目录：安装面下 3.5 → −10.85
        exts, tips = [], []
        for sg in (-1, 1):
            if ROT[k]:
                exts.append(box_local(fk, -0.4, 0.4, sg * sw['pitch'] / 2 - 0.25, sg * sw['pitch'] / 2 + 0.25, s_raw, s_cut))
                tips.append(loc(fk.p(0, sg * sw['pitch'] / 2, s_cut)))
            else:
                exts.append(box_local(fk, sg * sw['pitch'] / 2 - 0.25, sg * sw['pitch'] / 2 + 0.25, -0.4, 0.4, s_raw, s_cut))
                tips.append(loc(fk.p(sg * sw['pitch'] / 2, 0, s_cut)))
        parts[f'lead{k}'] = two(fuse_all(exts), f0, 0.005, half)
        keys[k] = dict(o=loc(fk.o), rotated=ROT[k], lead_tips=tips, s_cut=s_cut, s_raw=s_raw)
    ghost = {g: mesh(S[g], f0, 0.12) for g in (m['shell'], m['other'])}
    rep['modules'][mk] = dict(k0=m['k0'], keys=keys, screw_uw=m['screw_uw'], uv=m['uv'], parts=parts,
                              ghost=dict(shell=ghost[m['shell']], other=ghost[m['other']]))
    stats[mk] = {n: (v['full']['t'], v['sec']['t'] if v['sec'] else 0) for n, v in parts.items()}
    stats[mk]['ghost'] = (ghost[m['shell']]['t'], ghost[m['other']]['t'])

(OUT / 'web').mkdir(exist_ok=True)
js = json.dumps(rep, ensure_ascii=False, separators=(',', ':'))
(OUT / 'web' / 'key_mesh.json').write_text(js)
print(json.dumps(stats, ensure_ascii=False))
print('keys', json.dumps({mk: v['keys'] for mk, v in rep['modules'].items()}, ensure_ascii=False))
print('bytes', len(js))
