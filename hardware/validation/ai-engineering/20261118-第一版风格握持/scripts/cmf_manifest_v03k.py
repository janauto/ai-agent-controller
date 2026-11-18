"""给第一版改键位（V0.3K）的零件清单配 CMF：外壳、键帽上材质，其余零件归「内部参考」（渲染时隐藏），Z 轴朝上。
运行：python3 cmf_manifest_v03k.py <v03k manifest.json> <带 CMF 的胖握把 manifest.json> <输出 manifest.json>
材质参数直接取胖握把示范版那份，保证三版渲染用同一套 CMF；原版没有分模装饰环。
"""
import sys, json

src, ref, out = sys.argv[1:4]
m = json.load(open(src, encoding='utf-8')); r = json.load(open(ref, encoding='utf-8'))
MAT = {'FRONT_SHELL': ('外壳', '云雾白·细砂哑光', '前壳（原版）'), 'REAR_SHELL': ('外壳', '石墨灰·软触感', '后壳（原版）'),
       'KEY_LEFT_LINK': ('按键', '曜石黑·高光', 'L 键帽与传力件'), 'KEY_RIGHT_LINK': ('按键', '曜石黑·高光', 'R 键帽与传力件'),
       'KEY_V_BACK': ('按键', '曜石黑·高光', 'V 背键键帽'), 'KEY_S_BACK': ('按键', '曜石黑·高光', 'S 背键键帽')}
COLOR = {'云雾白·细砂哑光': '#e5e7ea', '石墨灰·软触感': '#3d4045', '曜石黑·高光': '#0a0b0d', '内部参考': '#4d8c73'}
parts = []
for p in m['parts']:
    g, mat, lab = MAT.get(p['name'], ('内部参考', '内部参考', p['label'] + '（内部）'))
    parts.append(dict(p, group=g, material=mat, label=lab, color=COLOR[mat]))
json.dump(dict(source='cmf_manifest_v03k.py', parts=parts, materials={k: v for k, v in r['materials'].items() if k != '香槟金·阳极拉丝'},
               hide_layers=['内部参考'], z_up=True), open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(parts), 'parts', sum(1 for p in parts if p['group'] != '内部参考'), 'visible')
