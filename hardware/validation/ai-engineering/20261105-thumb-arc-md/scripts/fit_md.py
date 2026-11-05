"""配合与干涉分析（供 HTML 展示）：重新打开已保存的设计版 FCStd，独立于生成脚本计算。
1) 所有实体零件两两求交体积（线束示意管不参与，单列说明）；有交集的导出交集网格。
2) 指定配合对测量最小间隙（distToShape），与设计意图比较给出判定。
用法: FreeCAD python scripts/fit_md.py <任务目录>  → out/fit-report.json、out/interference-mesh.json"""
import sys, os, json, time, itertools
TASK = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(TASK, 'scripts'))
from md_common import *

t0 = time.time()
LOG = open(os.path.join(TASK, 'logs', 'fit-progress.log'), 'w')
def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()

doc = App.openDocument(os.path.join(TASK, 'out', 'ThumbArc_MD_R1.FCStd'))
O = {o.Name: o.Shape for o in doc.Objects if o.TypeId == 'Part::Feature'}
LABEL = {o.Name: o.Label for o in doc.Objects if o.TypeId == 'Part::Feature'}
SOLID = sorted(n for n in O if not n.startswith('W_'))

# 主板：把 215 个子实体拆成「板体」与「元件」两个复合体，便于定位干涉
board = O['R_PCB_R7']
# ---------------------------------------------------------------- 1 两两求交
inter = []; imesh = []
for a, b in itertools.combinations(SOLID, 2):
    sa, sb = O[a], O[b]
    if not sa.BoundBox.intersect(sb.BoundBox):
        continue
    ba, bb_ = sa.optimalBoundingBox(), sb.optimalBoundingBox()
    if not ba.intersect(bb_):
        continue
    t1 = time.time()
    try:
        c = sa.common(sb); v = c.Volume
    except Exception as e:
        log('ERR', a, b, e); inter.append({'a': a, 'b': b, 'error': str(e)}); continue
    dt = round(time.time() - t1, 1)
    log(f'{a} × {b}: {v:.4f} mm3 ({dt}s)')
    if v > 0.01:
        cb = c.BoundBox
        inter.append({'a': a, 'b': b, 'volume_mm3': round(v, 3),
                      'bbox': [round(x, 2) for x in (cb.XMin, cb.XMax, cb.YMin, cb.YMax, cb.ZMin, cb.ZMax)]})
        vv, ff = c.tessellate(0.05)
        imesh.append({'a': a, 'b': b, 'vertices': [[round(q, 3) for q in p] for p in vv], 'triangles': ff})

# ---------------------------------------------------------------- 2 配合对测距
def dist(a, b):
    try:
        return round(O[a].distToShape(O[b])[0], 3)
    except Exception as e:
        return None
FITS = [
    # (配合名称, a, b, 设计意图, 期望最小值, 期望最大值, 类别)
    ('合模面：白壳 ↔ 后盖（止口+卡扣）', 'A_FRONT_SHELL', 'B_REAR_COVER', '合模面贴合，止口单边 0.05、轴向 0.10；卡钩在卡槽内留 0.08', 0.0, 0.0, '贴合'),
    ('主板 ↔ 内支架（夹槽/销/卡钩）', 'R_PCB_R7', 'C_CARRIER', '板落在销台阶上贴合；卡钩下表面距板正面 0.05', 0.0, 0.0, '贴合'),
    ('USB 母座 ↔ 内支架', 'R_USB_C', 'C_CARRIER', '内支架下端避让 USB', 0.3, 99, '间隙'),
    ('USB 母座 ↔ 白壳开孔', 'R_USB_C', 'A_FRONT_SHELL', '母座前沿与壳内侧留间隙', 0.1, 99, '间隙'),
    ('USB 母座 ↔ 后盖开孔', 'R_USB_C', 'B_REAR_COVER', '同上', 0.1, 99, '间隙'),
    ('电池 ↔ 电池泡棉', 'R_BATTERY', 'H_BAT_FOAM', '贴合（0.4 泡棉）', 0.0, 0.0, '贴合'),
    ('电池 ↔ 内支架电池托', 'R_BATTERY', 'C_CARRIER', '四周矮墙单边约 0.5', 0.2, 2.0, '间隙'),
    ('电池 ↔ 后盖（膨胀余量）', 'R_BATTERY', 'B_REAR_COVER', '电芯膨胀余量 ≥ 0.6（6 mm 厚 × 10%）', 0.6, 99, '间隙'),
    ('电池 ↔ 主板', 'R_BATTERY', 'R_PCB_R7', '电池托+泡棉隔开', 0.3, 99, '间隙'),
    ('喇叭 ↔ 音腔喇叭座', 'R_SPEAKER', 'D_SPK_BOX', '座口单边 0.15，底面贴合', 0.0, 0.2, '配合'),
    ('喇叭 ↔ 前腔泡棉圈', 'R_SPEAKER', 'H_SPK_GASKET', '贴合', 0.0, 0.0, '贴合'),
    ('泡棉圈 ↔ 白壳内壁', 'H_SPK_GASKET', 'A_FRONT_SHELL', '泡棉压缩贴合（名义 0，实际预压）', 0.0, 0.3, '贴合'),
    ('音腔 ↔ 主板元件', 'D_SPK_BOX', 'R_PCB_R7', '音腔底板高于正面元件', 0.2, 99, '间隙'),
    ('音腔 ↔ 内支架导轨', 'D_SPK_BOX', 'C_CARRIER', '托在导轨顶面', 0.0, 0.0, '贴合'),
    ('马达 ↔ 后盖马达座', 'R_MOTOR', 'B_REAR_COVER', '背胶贴后盖内壁 0.3；座口单边 0.15', 0.0, 0.35, '配合'),
    ('马达 ↔ 主板', 'R_MOTOR', 'R_PCB_R7', '与板背面元件留空', 0.3, 99, '间隙'),
    ('L 开关 ↔ 白壳开关座', 'R_SW_L', 'A_FRONT_SHELL', '口袋单边 0.10', 0.0, 0.15, '配合'),
    ('R 开关 ↔ 白壳开关座', 'R_SW_R', 'A_FRONT_SHELL', '口袋单边 0.10', 0.0, 0.15, '配合'),
    ('VOICE 开关 ↔ 后盖开关座', 'R_SW_VOICE', 'B_REAR_COVER', '口袋单边 0.10', 0.0, 0.15, '配合'),
    ('DRAW 开关 ↔ 后盖开关座', 'R_SW_DRAW', 'B_REAR_COVER', '口袋单边 0.10', 0.0, 0.15, '配合'),
    ('L 键帽顶柱 ↔ L 开关', 'E_KEY_L', 'R_SW_L', '顶柱与开关顶面预留 0.05', 0.03, 0.1, '行程'),
    ('R 键帽顶柱 ↔ R 开关', 'E_KEY_R', 'R_SW_R', '同上', 0.03, 0.1, '行程'),
    ('VOICE 键帽 ↔ VOICE 开关', 'E_KEY_VOICE', 'R_SW_VOICE', '同上', 0.03, 0.1, '行程'),
    ('DRAW 键帽 ↔ DRAW 开关', 'E_KEY_DRAW', 'R_SW_DRAW', '同上', 0.03, 0.1, '行程'),
    ('L 键帽 ↔ 白壳', 'E_KEY_L', 'A_FRONT_SHELL', '键缝单边 0.15；转轴在轴座内单边 0.10', 0.05, 0.2, '配合'),
    ('R 键帽 ↔ 白壳', 'E_KEY_R', 'A_FRONT_SHELL', '同上', 0.05, 0.2, '配合'),
    ('L 键帽 ↔ R 键帽', 'E_KEY_L', 'E_KEY_R', '中缝 0.35', 0.3, 0.5, '间隙'),
    ('VOICE 键帽 ↔ 后盖', 'E_KEY_VOICE', 'B_REAR_COVER', '键缝单边 0.15；裙边距止挡 0.55', 0.05, 0.2, '配合'),
    ('DRAW 键帽 ↔ 后盖', 'E_KEY_DRAW', 'B_REAR_COVER', '同上', 0.05, 0.2, '配合'),
    ('复位顶杆 ↔ 后盖导向管', 'F_RESET_PUSHER', 'B_REAR_COVER', '导向孔单边 0.10', 0.05, 0.15, '配合'),
    ('复位顶杆 ↔ 主板（SW7）', 'F_RESET_PUSHER', 'R_PCB_R7', '顶杆端面距 SW7 按钮 0.15', 0.05, 0.3, '行程'),
    ('麦克风套 ↔ 主板背面', 'G_MIC_BOOT', 'R_PCB_R7', '贴合，装配预压 0.15', 0.0, 0.0, '贴合'),
    ('麦克风套 ↔ 白壳侧壁', 'G_MIC_BOOT', 'A_FRONT_SHELL', '贴合侧壁进声孔', 0.0, 0.2, '贴合'),
    ('麦克风套 ↔ 内支架', 'G_MIC_BOOT', 'C_CARRIER', '左轨在此断开避让', 0.1, 99, '间隙'),
    ('内支架 ↔ 白壳（定位凸台/销）', 'C_CARRIER', 'A_FRONT_SHELL', '凸台端面距装配耳 0.05；销在耳孔内单边 0.05', 0.0, 0.1, '配合'),
    ('内支架 ↔ 后盖（压筋）', 'C_CARRIER', 'B_REAR_COVER', '压筋端面距装配耳 0.05', 0.0, 0.1, '配合'),
    ('主板 ↔ 白壳', 'R_PCB_R7', 'A_FRONT_SHELL', '主板元件与壳内壁留空', 0.3, 99, '间隙'),
    ('主板 ↔ 后盖', 'R_PCB_R7', 'B_REAR_COVER', '同上', 0.3, 99, '间隙'),
]
fits = []
for name, a, b, intent, lo, hi, cat in FITS:
    t1 = time.time(); d = dist(a, b)
    vol = next((i['volume_mm3'] for i in inter if {i.get('a'), i.get('b')} == {a, b} and 'volume_mm3' in i), 0.0)
    if vol > 0.01:
        verdict = '干涉'
    elif d is None:
        verdict = '未测'
    elif lo - 0.005 <= d <= hi + 0.005:
        verdict = '符合'
    elif d < lo:
        verdict = '偏紧'
    else:
        verdict = '偏松'
    fits.append({'name': name, 'a': a, 'b': b, 'intent': intent, 'expect': [lo, hi], 'category': cat,
                 'min_gap_mm': d, 'interference_mm3': vol, 'verdict': verdict})
    log(f'FIT {name}: gap={d} vol={vol} → {verdict} ({round(time.time()-t1,1)}s)')

rep = {'source': 'out/ThumbArc_MD_R1.FCStd', 'labels': LABEL, 'interference': inter, 'fits': fits,
       'excluded': '线束示意管（W_*）为走线示意，不参与干涉判定；导线实物为柔性件。',
       'seconds': round(time.time() - t0, 1)}
json.dump(rep, open(os.path.join(TASK, 'out', 'fit-report.json'), 'w'), ensure_ascii=False, indent=1)
json.dump(imesh, open(os.path.join(TASK, 'out', 'interference-mesh.json'), 'w'))
log('DONE', rep['seconds'], 's; interferences:', len([i for i in inter if 'volume_mm3' in i]))
