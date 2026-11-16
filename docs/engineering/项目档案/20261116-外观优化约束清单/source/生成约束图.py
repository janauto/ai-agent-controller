"""由 E24-R7 STEP 实体包络 + R7 焊盘回读生成两面约束图（SVG）和逐位号包络 JSON。

只读输入：
  source/E24-R7-STEP实体包络.json   由 读取PCB包络.py 从用户提供的 E24-R7 STEP 读出（SHA 977e1b1c…）
  hardware/validation/ai-engineering/20261106-E24手工焊接方案/all.json   R7 在线 PCB 焊盘回读（单位 mil）
STEP 里没有真实模型的器件（J1、J3、J4、F1）按资料包络补入，并在输出里标明来源。
运行：python3 -I 生成约束图.py   （在本文件所在目录或任意目录均可）
"""
import json, math, pathlib, collections

HERE = pathlib.Path(__file__).resolve().parent
TASK = HERE.parent
REPO = TASK.parents[3]
solids = json.load(open(HERE / 'E24-R7-STEP实体包络.json'))
pads = json.load(open(REPO / 'hardware/validation/ai-engineering/20261106-E24手工焊接方案/all.json'))['result']
BOARD_T = 1.2  # STEP 板厚；实板订单页显示 1.6，见清单第 1 节

# ---- 焊盘中心（mm）与面 ----
pad_info = {}
for des, v in pads.items():
    xs = [p[0] * 0.0254 for p in v['p']]; ys = [p[1] * 0.0254 for p in v['p']]
    pad_info[des] = {'side': 'A' if v['l'] == 1 else 'B', 'cx': sum(xs) / len(xs), 'cy': sum(ys) / len(ys),
                     'pad_bbox': [min(xs), min(ys), max(xs), max(ys)]}

# ---- STEP 实体按位号合并 ----
groups = collections.defaultdict(list)
for s in solids['solids']:
    parts = s['parent'].split('/')
    groups[parts[1] if len(parts) > 1 else s['name']].append(s['bbox'])

def union(bs):
    return [min(b[0] for b in bs), min(b[1] for b in bs), min(b[2] for b in bs),
            max(b[3] for b in bs), max(b[4] for b in bs), max(b[5] for b in bs)]

comps = {}
board_bbox = None
for key, bs in groups.items():
    u = union(bs)
    if (u[3] - u[0]) > 20 and (u[4] - u[1]) > 90 and abs(u[5] - u[2] - BOARD_T) < 0.01:
        board_bbox = u; continue
    side = 'A' if u[2] >= BOARD_T - 0.02 else ('B' if u[5] <= 0.02 else '?')
    if side == '?':  # 跨板面的占位块（J1 USB 处 0.76 mm 小方块），由下方资料包络取代
        continue
    des = key
    if key not in pad_info:  # 未命名占位块：按同面最近焊盘中心归位
        cx, cy = (u[0] + u[3]) / 2, (u[1] + u[4]) / 2
        cand = [(math.hypot(p['cx'] - cx, p['cy'] - cy), d) for d, p in pad_info.items()
                if (p['side'] == side or side == '?')]
        dist, des = min(cand)
        if dist > 1.5:
            des = key
    h = (u[5] - BOARD_T) if side == 'A' else (-u[2] if side == 'B' else u[5] - u[2])
    comps[des] = {'side': side, 'bbox_xy': [round(u[0], 2), round(u[1], 2), round(u[3], 2), round(u[4], 2)],
                  'height_mm': round(h, 2), 'source': 'STEP 名义模型（本机探测）', 'step_key': key}

# ---- STEP 中是占位小块、需按资料覆盖的器件 ----
overrides = {
    'J1': {'side': 'B', 'bbox_xy': [12 - 4.47, 0.0, 12 + 4.47, 7.35], 'height_mm': 3.20,
           'source': 'SOFNG MC-311D 资料 L7.35×W8.94×H3.20；口前沿与板边齐平为推断，STEP 只有占位块'},
    'J3': {'side': 'A', 'bbox_xy': [10.0, 51.5, 14.0, 56.45], 'height_mm': 2.91,
           'source': 'JST SM02B-SRSS-TB 公开 STEP 4.0×4.95×2.911；位置按焊盘中心，开口方向待实物确认'},
    'J4': {'side': 'A', 'bbox_xy': [17.5, 51.5, 21.5, 56.45], 'height_mm': 2.91,
           'source': '同 J3'},
    'F1': {'side': 'A', 'bbox_xy': [8.4, 9.15, 11.6, 13.65], 'height_mm': 1.0,
           'source': '1812 PTC，高度 1.0 为推断上限，待 Bourns 手册核对；STEP 只有占位块'},
}
for d, o in overrides.items():
    comps[d] = dict(o)
# 只有焊盘、没有器件本体的焊线点
for d in ['J2', 'J5', 'J6', 'J7', 'J8']:
    p = pad_info[d]
    comps[d] = {'side': p['side'], 'bbox_xy': [round(v, 2) for v in p['pad_bbox']], 'height_mm': 0.0,
                'source': '裸焊盘，焊线后需留线头与固定空间', 'pad_only': True}

holes = {
    'mount_2p2': [(5.0, 14.5), (19.0, 14.5), (12.0, 72.5)],
    'mic_0p5': [(4.71, 68.5)],
    'npth_0p65_usb_peg_inferred': [(9.11, 6.40), (14.89, 6.40)],
    'pth_0p6_usb_shell_leg_inferred': [(7.68, 2.32), (16.32, 2.32), (7.68, 6.35), (16.32, 6.35)],
}
outline = [(2, 0), (22, 0), (24, 9.5), (24, 94.5), (0, 94.5), (0, 9.5)]

out = {
    'note': '坐标 mm，Gerber/STEP 原点（板包围盒左下角）；X 横向，Y 从 USB 端到天线端；A=顶层(ESP32 面)，B=底层。高度从对应 PCB 表面量起，不含焊料与公差。',
    'step_sha256': solids['source_sha256'], 'board_thickness_step_mm': BOARD_T,
    'board_thickness_order_page_mm': 1.6, 'outline': outline, 'holes': holes,
    'module_overhang_mm': round(comps['U1']['bbox_xy'][3] - 94.487, 2),
    'components': dict(sorted(comps.items(), key=lambda kv: -kv[1]['bbox_xy'][1])),
}
(TASK / 'E24-R7两面器件包络.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))

# ---- SVG ----
S = 7.0  # px / mm
M = 70   # 左右留白
TOP = 120
YMAX = 108
W_view = 24 * S
gap = 320
width = M + W_view + gap + W_view + 260
height = int(TOP + YMAX * S + 120)

def X(x, ox): return ox + x * S
def Y(y): return TOP + (YMAX - y) * S

def color(h, pad_only=False):
    if pad_only: return '#ffffff'
    if h >= 2.5: return '#d1495b'
    if h >= 1.4: return '#edae49'
    if h >= 0.9: return '#66a182'
    return '#9bc1d9'

svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="PingFang SC, Hiragino Sans GB, sans-serif">',
       f'<rect width="{width}" height="{height}" fill="#fbfaf7"/>',
       '<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#c23b22" stroke-width="1.2" opacity="0.45"/></pattern></defs>',
       f'<text x="{M}" y="36" font-size="20" font-weight="600" fill="#222">E24-R7 实板两面约束图（外观优化用）</text>',
       f'<text x="{M}" y="62" font-size="12" fill="#555">STEP SHA {solids["source_sha256"][:12]}… · 坐标 mm（Gerber 原点）· 两面都按从 A 面看过去的方向画，不镜像 · 高度从对应板面量起，不含焊料与公差</text>']

def view(ox, side, title):
    svg.append(f'<text x="{ox}" y="{TOP - 14}" font-size="15" font-weight="600" fill="#222">{title}</text>')
    # 天线净空区（MD 经验值）
    svg.append(f'<rect x="{X(3, ox)}" y="{Y(106)}" width="{18 * S}" height="{11.5 * S}" fill="url(#hatch)" stroke="#c23b22" stroke-dasharray="4 3"/>')
    pts = ' '.join(f'{X(x, ox):.1f},{Y(y):.1f}' for x, y in outline)
    svg.append(f'<polygon points="{pts}" fill="#e9e4d8" stroke="#333" stroke-width="1.5"/>')
    # 网格刻度
    for yy in range(0, 101, 10):
        svg.append(f'<line x1="{X(-1.2, ox)}" y1="{Y(yy)}" x2="{X(0, ox)}" y2="{Y(yy)}" stroke="#888"/>')
        svg.append(f'<text x="{X(-1.6, ox)}" y="{Y(yy) + 4}" font-size="10" fill="#777" text-anchor="end">{yy}</text>')
    for d, c in comps.items():
        if c['side'] != side: continue
        x0, y0, x1, y1 = c['bbox_xy']
        if c.get('pad_only'):
            svg.append(f'<rect x="{X(x0 - 0.75, ox):.1f}" y="{Y(y1 + 0.75):.1f}" width="{(x1 - x0 + 1.5) * S:.1f}" height="{(y1 - y0 + 1.5) * S:.1f}" fill="#fff" stroke="#6a4c93" stroke-width="1.3" stroke-dasharray="3 2"/>')
        else:
            dash = ' stroke-dasharray="3 2"' if d in overrides else ''
            svg.append(f'<rect x="{X(x0, ox):.1f}" y="{Y(y1):.1f}" width="{(x1 - x0) * S:.1f}" height="{(y1 - y0) * S:.1f}" fill="{color(c["height_mm"])}" stroke="#333" stroke-width="0.6"{dash} opacity="0.9"/>')
        big = (x1 - x0) * (y1 - y0) > 4 or c.get('pad_only') or d.startswith(('J', 'U', 'SW'))
        if big:
            lab = d if c.get('pad_only') else f'{d} {c["height_mm"]:.2f}'
            svg.append(f'<text x="{X((x0 + x1) / 2, ox):.1f}" y="{Y((y0 + y1) / 2) + 3:.1f}" font-size="9" text-anchor="middle" fill="#111">{lab}</text>')
    for (hx, hy) in holes['mount_2p2']:
        svg.append(f'<circle cx="{X(hx, ox)}" cy="{Y(hy)}" r="{2.5 * S}" fill="none" stroke="#c23b22" stroke-dasharray="3 2"/>')
        svg.append(f'<circle cx="{X(hx, ox)}" cy="{Y(hy)}" r="{1.1 * S}" fill="#fbfaf7" stroke="#333"/>')
    hx, hy = holes['mic_0p5'][0]
    svg.append(f'<circle cx="{X(hx, ox)}" cy="{Y(hy)}" r="{0.6 * S}" fill="#1d3557"/>')
    for (hx, hy) in holes['npth_0p65_usb_peg_inferred'] + holes['pth_0p6_usb_shell_leg_inferred']:
        svg.append(f'<circle cx="{X(hx, ox)}" cy="{Y(hy)}" r="{0.35 * S}" fill="#333"/>')

oxA = M
oxB = M + W_view + gap
view(oxA, 'A', 'A 面（顶层，ESP32/麦克风/J3 J4/J2）')
view(oxB, 'B', 'B 面（底层，USB/SW5–7/IMU/J5–J8），透视不镜像')

# 注释（A 面右侧）
ax = oxA + W_view + 14
notes_A = [
    (100.5, 'U1 天线超出板边约 6.72（STEP）'),
    (96.5, '斜线区 X3–21 / Y94.5–106：不放金属、线束、开关'),
    (88, 'U1 模组本体 3.11 高'),
    (68.5, '● U3 底进声，声孔 Ø0.5 贯穿到 B 面'),
    (55.5, 'J3 喇叭 / J4 马达 SH1.0 卧式 2.91 高'),
    (53.0, 'J2 电池三线直焊（左起 VBAT GND NTC）'),
    (21, 'Y≈13–28 两面基本空板'),
    (11, 'U9/F1、USB 插脚焊点'),
]
for yy, t in notes_A:
    svg.append(f'<text x="{ax}" y="{Y(yy) + 4}" font-size="11" fill="#333">{t}</text>')
bx = oxB + W_view + 14
notes_B = [
    (83, 'J5 L 键线（18–21, 75.3）'),
    (75.3, ''),
    (68.1, 'J6 R 键线 · 声孔出口在此面'),
    (58.2, 'J7 V 键线'),
    (50.5, 'SW5 维修 / SW6 BOOT / SW7 复位 1.55'),
    (41.5, 'U2 IMU · J8 S 键线'),
    (24, 'Y≈12–36 整宽无器件（最大平面区）'),
    (4, 'J1 USB-C 3.20 高，口朝 −Y'),
]
for yy, t in notes_B:
    if t: svg.append(f'<text x="{bx}" y="{Y(yy) + 4}" font-size="11" fill="#333">{t}</text>')

# 图例
ly = height - 70
legend = [('#d1495b', '≥2.5 mm'), ('#edae49', '1.4–2.5'), ('#66a182', '0.9–1.4'), ('#9bc1d9', '&lt;0.9')]
lx = M
for c, t in legend:
    svg.append(f'<rect x="{lx}" y="{ly}" width="16" height="12" fill="{c}" stroke="#333" stroke-width="0.6"/>')
    svg.append(f'<text x="{lx + 22}" y="{ly + 11}" font-size="11" fill="#333">{t}</text>')
    lx += 100
svg.append(f'<rect x="{lx}" y="{ly}" width="16" height="12" fill="#fff" stroke="#6a4c93" stroke-dasharray="3 2"/><text x="{lx + 22}" y="{ly + 11}" font-size="11" fill="#333">裸焊线盘</text>')
lx += 100
svg.append(f'<circle cx="{lx + 8}" cy="{ly + 6}" r="7" fill="none" stroke="#c23b22" stroke-dasharray="3 2"/><text x="{lx + 22}" y="{ly + 11}" font-size="11" fill="#333">Ø2.2 安装孔 + R2.5 禁区</text>')
svg.append(f'<text x="{M}" y="{ly + 34}" font-size="11" fill="#555">虚线框器件（J1/J3/J4/F1）在 STEP 里只有占位块，按资料补入；板厚按 STEP 1.2，实板订单页为 1.6，待卡尺确认。不是制造图。</text>')
svg.append('</svg>')
(TASK / 'E24-R7两面约束图.svg').write_text('\n'.join(svg))
print('components', len(comps), 'overhang', out['module_overhang_mm'])
