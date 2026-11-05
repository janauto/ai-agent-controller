#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from pathlib import Path
import hashlib, html, json, shutil, struct, zipfile

root = Path(__file__).resolve().parent
entries = json.loads((root / 'sources.json').read_text())
assert len(entries) == 20
notes = {
 '01':'基准轮廓：连续肩面与温和掌托。',
 '02':'头部偏柔方，侧面更平稳。',
 '03':'头部凹面偏明显；若选用，需要收浅并核对触及。',
 '04':'视觉头部更紧凑，握柄较修长。',
 '05':'前侧凹面较明显；需要避免局部硌手与侵入板框。',
 '06':'下段掌托更饱满，优先观察侧视轮廓。',
 '07':'中段收腰更明确。',
 '08':'肩部微倾；实际倾角需建模确定。',
 '09':'宽横向键面，指腹覆盖关系需试握。',
 '10':'斜向键面分缝，左右按压区域需核对。',
 '11':'头部凹面偏明显；可借鉴梯形键区，不直接照搬顶面。',
 '12':'双键曲率稍有变化，触觉区别尚未验证。',
 '13':'偏轴包覆较鲜明；不同视角的灰色包覆边界需在 CAD 中统一。',
 '14':'后握面增加均衡包边，分件完整性较明确。',
 '15':'侧面以缓和 S 形分件线变化。',
 '16':'后握面覆盖较完整，前面变化较克制。',
 '17':'肩部曲率转折较明确，仍需控制顶部留白。',
 '18':'纵向光影变化较明显，后续可检查曲面连续性。',
 '19':'掌跟较平稳，接触边缘需试握。',
 '20':'侧面较轻薄；不能据图判定 PCB 装得下。'
}
cards, rows, checks = [], [], []
for e in entries:
    assert e['source'] and not e['error'], e
    src = Path(e['source'])
    raw = src.read_bytes()
    assert raw[:8] == b'\x89PNG\r\n\x1a\n'
    width, height = struct.unpack('>II', raw[16:24])
    name = 'ID-' + e['id'] + '.png'
    target = root / name
    if target.exists():
        assert target.read_bytes() == raw
    else:
        shutil.copy2(src, target)
    digest = hashlib.sha256(raw).hexdigest()
    checks.append({'id':e['id'],'name':e['name'],'file':name,'width':width,'height':height,'sha256':digest,'bytes':len(raw),'review_note':notes[e['id']]})
    escname, escnote = html.escape(e['name']), html.escape(notes[e['id']])
    cards.append(f'<article id="id{e["id"]}"><a class="picture" href="{name}" target="_blank" rel="noopener"><img src="{name}" alt="ID {e["id"]} {escname}" loading="lazy"></a><div class="meta"><span class="num">{e["id"]}</span><h2>{escname}</h2></div><p>{escnote}</p><a class="open" href="{name}" target="_blank" rel="noopener">查看原图 ↗</a></article>')
    rows.append(f'| {e["id"]} | [{e["name"]}]({name}) | {notes[e["id"]]} |')
assert len({x['sha256'] for x in checks}) == 20
page = '''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>20 份手柄 ID 概念 · V16</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f1ed;color:#292c2a;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif}header{max-width:1520px;margin:auto;padding:54px 32px 24px}.eyebrow{font-size:12px;letter-spacing:3px;color:#717770}h1{font-size:clamp(28px,4vw,48px);font-weight:500;margin:15px 0}header p{max-width:850px;line-height:1.9;color:#646a64}.nav{display:flex;gap:8px;flex-wrap:wrap;margin:22px 0}.nav a{padding:8px 12px;background:white;color:#48564a;border-radius:30px;text-decoration:none;font-size:13px}.notice{padding:16px 20px;border-left:3px solid #89998a;background:#e8ece5;font-size:14px;line-height:1.8}main{max-width:1520px;margin:auto;padding:12px 32px 60px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px}article{background:#fff;border-radius:15px;overflow:hidden;padding-bottom:22px;box-shadow:0 4px 15px #27332905;scroll-margin-top:20px}.picture{display:block;background:#eee}.picture img{display:block;width:100%;height:auto}.meta{display:flex;align-items:center;gap:12px;margin:20px 22px 8px}.num{font-variant-numeric:tabular-nums;color:#768878;font-size:24px}h2{font-size:17px;font-weight:500;margin:0}article p{font-size:13px;color:#72766f;line-height:1.8;margin:0 22px 15px;min-height:46px}.open{font-size:13px;color:#465d4b;margin:0 22px;text-decoration:none}footer{padding:0 32px 40px;max-width:1520px;margin:auto;color:#888;font-size:13px}@media(max-width:1000px){main{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:620px){main{grid-template-columns:1fr;padding:8px 16px 32px}header{padding:30px 18px 20px}}@media print{main{grid-template-columns:repeat(2,1fr)}article{break-inside:avoid}.nav,.open{display:none}}
</style></head><body><header><div class="eyebrow">SOFT MINIMAL · ID EXPLORATION / V16</div><h1>20 份手柄 ID 概念</h1><p>沿连续头部、贴掌握柄与融合背键展开。统一白灰材质，比较肩部、拇指面、掌托、分件与曲率的变化。点击任意图片查看原图，直接用编号反馈喜欢的部分。</p><nav class="nav">NAV</nav><div class="notice">这是同一外观方向的系列细化，并非 20 个完全不同的产品。图片均为 AI 概念示意；不同视角存在近似，固定 PCB 装配、真实按键触及和手感尚未验证。03、11 的头部凹面偏明显，已保留并注明。</div></header><main>CARDS</main><footer>2026-11-03 · 20 张独立生成原图 · CAD / PCB 未修改 · 选定后再深化</footer></body></html>'''
nav = ''.join(f'<a href="#id{e["id"]}">{e["id"]}</a>' for e in entries)
(root/'index.html').write_text(page.replace('NAV',nav).replace('CARDS','\n'.join(cards)),encoding='utf-8')
(root/'verification.json').write_text(json.dumps({'image_count':20,'unique_files':20,'png_headers_checked':True,'image_content_review':'Visual review during generation; conceptual inconsistencies noted per image','items':checks},ensure_ascii=False,indent=2),encoding='utf-8')
readme = '# 20 份手柄 ID 图 · V16\n\n使用内置 image_gen 独立生成，共 20 张 PNG。打开 index.html 按编号浏览，点击图片查看原图；prompts.json 保留全部提示词。\n\n这是当前设计方向的细化系列，部分变化较克制，并非 20 个完全不同的产品。固定 PCB、人体工学触及、键程、误触和制造均未通过本轮验证。各图不是精确工程正投影，尤其 03/11 的头部凹面需重新收浅，13 的跨视图分件需要统一。\n\n| 编号 | 原图 | 观察说明 |\n|---|---|---|\n'+'\n'.join(rows)+'\n'
(root/'README.md').write_text(readme,encoding='utf-8')
share = [root/f'ID-{i:02}.png' for i in range(1,21)]+[root/n for n in ['index.html','README.md','prompts.json','verification.json']]
with zipfile.ZipFile(root/'ID-20-concepts-V16.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for p in share:z.write(p,p.name)
with zipfile.ZipFile(root/'ID-20-concepts-V16.zip') as z:
    assert z.testzip() is None
    assert len([n for n in z.namelist() if n.endswith('.png')]) == 20
assert (root/'index.html').read_text().count('<article id=') == 20
print(json.dumps({'images':20,'gallery':'index.html','zip':'ID-20-concepts-V16.zip','zip_bytes':(root/'ID-20-concepts-V16.zip').stat().st_size,'sizes':sorted({(c['width'],c['height']) for c in checks})}))
