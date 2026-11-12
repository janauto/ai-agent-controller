#!/usr/bin/env python3
"""生成图文文稿：把渲染图、阶段截图缩到合适大小放进 assets/，写出 index.html。
运行：python3 build_article.py     （在本目录）"""
import json, shutil
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
T = HERE.parent.parent
A = HERE / "assets"; A.mkdir(exist_ok=True)
FR = T / "过程素材" / "frames"; ST = T / "过程素材" / "render" / "still"; GIF = T / "交付" / "动图"


def img(src, name, w=1500, q=84, crop=None):
    im = Image.open(src).convert("RGB")
    if crop:
        im = im.crop(tuple(int(v * s) for v, s in zip(crop, (im.width, im.height, im.width, im.height))))
    if im.width > w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    im.save(A / name, quality=q, optimize=True)
    return f"assets/{name}", im.width, im.height


pics = {
    "hero": img(ST / "hero.jpg", "hero.jpg", crop=(0.02, 0.2, 0.98, 0.8)),
    "xray": img(ST / "xray.jpg", "xray.jpg", crop=(0.02, 0.2, 0.92, 0.75)),
    "v1": img(FR / "001-v1-schematic.jpg", "v1.jpg"),
    "sch": img(FR / "010-schematic-full.jpg", "sch.jpg"),
    "placed": img(FR / "013-pcb-placed.jpg", "placed.jpg"),
    "empty": img(FR / "020-autoroute-2-empty.jpg", "empty.jpg"),
    "stuck": img(FR / "025-route-2layer-stuck.png", "stuck.jpg", w=1380),
    "done": img(FR / "026-route-4layer-done.png", "done.jpg", w=1500),
    "eda": img(FR / "027-eda-4layer-poured.jpg", "eda.jpg", crop=(0.16, 0.1, 0.83, 0.71)),
    "host": img(FR / "028-host-tip-panel.jpg", "host.jpg"),
}
for g, n in (("3D-03-爆炸展开.gif", "explode.gif"), ("3D-04-笔尖里的笔芯与压感.gif", "tip.gif")):
    shutil.copy(GIF / g, A / n)
    pics[n[:-4] + "_gif"] = (f"assets/{n}", 800, 450)

# ── 截面容量图（两层、改布局之前的数据：x、顶层通道、底层通道、必须穿过的网络数）──
CAP = [(20,10,8,2),(21,1,10,8),(22,6,11,7),(23,8,16,8),(24,8,16,9),(25,8,16,10),(26,8,21,10),(27,4,17,13),(28,11,13,25),(29,29,13,23),
       (30,29,13,23),(31,26,14,23),(32,29,10,23),(33,29,12,22),(34,29,25,22),(35,29,29,22),(36,29,22,22),(37,18,22,22),(38,18,22,22),(39,18,29,22),
       (40,29,29,22),(41,29,29,22),(42,29,22,22),(43,18,22,21),(44,18,22,20),(45,18,29,20),(46,10,14,20),(47,10,12,22),(48,10,12,17),(49,18,14,16),
       (50,18,14,16),(51,18,12,14),(52,29,22,14),(53,29,22,14),(54,29,29,14),(55,18,29,14),(56,18,29,13),(57,17,22,13),(58,17,22,12),(59,17,19,14),(60,17,21,14)]
W, H, L, R, TOP, BOT = 760, 330, 46, 14, 26, 44
x0, x1, ymax = 19.5, 60.5, 60
sx = lambda x: L + (x - x0) / (x1 - x0) * (W - L - R)
sy = lambda v: TOP + (1 - v / ymax) * (H - TOP - BOT)
bw = (W - L - R) / (x1 - x0) * 0.78
svg = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="沿笔身各截面的走线容量与需求" class="chart">']
for v in (0, 20, 40, 60):
    svg.append(f'<line x1="{L}" x2="{W - R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" class="grid"/><text x="{L - 8}" y="{sy(v) + 4:.1f}" class="tick" text-anchor="end">{v}</text>')
for x, t, b, n in CAP:
    hot = " hot" if x in (46, 47, 48) else ""
    svg.append(f'<rect x="{sx(x) - bw / 2:.1f}" y="{sy(b):.1f}" width="{bw:.1f}" height="{sy(0) - sy(b):.1f}" class="bot{hot}"/>')
    svg.append(f'<rect x="{sx(x) - bw / 2:.1f}" y="{sy(t + b):.1f}" width="{bw:.1f}" height="{sy(b) - sy(t + b):.1f}" class="topc{hot}"/>')
pts = []
for x, t, b, n in CAP:
    pts += [f"{sx(x - 0.5):.1f},{sy(n):.1f}", f"{sx(x + 0.5):.1f},{sy(n):.1f}"]
svg.append(f'<polyline points="{" ".join(pts)}" class="need"/>')
for x in range(20, 61, 5):
    svg.append(f'<text x="{sx(x):.1f}" y="{H - BOT + 16}" class="tick" text-anchor="middle">{x}</text>')
svg.append(f'<text x="{(L + W - R) / 2:.1f}" y="{H - 6}" class="axis" text-anchor="middle">离笔尖的距离（mm）</text>')
svg.append(f'<text x="{L - 34}" y="{TOP - 10}" class="axis">通道数 / 网络数</text>')
svg.append(f'<line x1="{sx(47):.1f}" x2="{sx(47):.1f}" y1="{sy(22) - 6:.1f}" y2="{sy(36):.1f}" class="lead"/><text x="{sx(47) + 6:.1f}" y="{sy(38):.1f}" class="note">x=47：22 条通道，22 个网络</text>')
svg.append(f'<text x="{sx(24):.1f}" y="{sy(33):.1f}" class="note2" text-anchor="middle">主控</text><text x="{sx(41):.1f}" y="{sy(59.5) + 2:.1f}" class="note2" text-anchor="middle">L 键</text><text x="{sx(53.5):.1f}" y="{sy(59.5) + 2:.1f}" class="note2" text-anchor="middle">R 键</text>')
svg.append("</svg>")
CHART = "\n".join(svg)


def fig(key, cap, cls="", alt=None):
    src, w, h = pics[key]
    return f'<figure class="{cls}"><img src="{src}" width="{w}" height="{h}" loading="lazy" alt="{alt or cap}"><figcaption>{cap}</figcaption></figure>'


HTML = f'''<title>AI 笔 P1 全流程实录</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=ZCOOL+XiaoWei&family=Noto+Sans+SC:wght@400;500;700&family=JetBrains+Mono:wght@400;600&display=swap">
<style>
/* 版式：一栏正文（约 34 个汉字宽），图和图表可以比正文宽；颜色只有纸、墨、圆珠笔蓝三样，另有“未验证”的琥珀色 */
:root {{
  --paper: #f5f6f8; --sheet: #ffffff; --ink: #151a22; --soft: #58616e; --rule: #d6dbe2;
  --blue: #1d4ed8; --blue-soft: #e4ebfb; --amber: #a15c00; --amber-soft: #fbf0dc; --green: #17754a;
  --bar-a: #b9c2cf; --bar-b: #8e99a8;
  --display: "ZCOOL XiaoWei", "Songti SC", "Noto Serif SC", serif;
  --body: "Noto Sans SC", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  --mono: "JetBrains Mono", "SF Mono", Menlo, Consolas, monospace;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --paper: #0f1216; --sheet: #171b21; --ink: #e7eaef; --soft: #9aa4b2; --rule: #2b323c;
  --blue: #86a8ff; --blue-soft: #1b2743; --amber: #f0b45a; --amber-soft: #33270f; --green: #62cf98;
  --bar-a: #4a5565; --bar-b: #6a7688; color-scheme: dark }} }}
:root[data-theme="dark"] {{
  --paper: #0f1216; --sheet: #171b21; --ink: #e7eaef; --soft: #9aa4b2; --rule: #2b323c;
  --blue: #86a8ff; --blue-soft: #1b2743; --amber: #f0b45a; --amber-soft: #33270f; --green: #62cf98;
  --bar-a: #4a5565; --bar-b: #6a7688; color-scheme: dark }}
body {{ background: var(--paper); color: var(--ink); font-family: var(--body); font-size: 17px; line-height: 1.85;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 0 72px; }}
.wrap {{ max-width: 1040px; margin: 0 auto; display: flex; flex-direction: column; gap: 56px; }}
.col {{ max-width: 660px; margin: 0 auto; width: 100%; display: flex; flex-direction: column; gap: 18px; min-width: 0; }}
header.top {{ padding-top: 56px; display: flex; flex-direction: column; gap: 18px; }}
.kicker {{ font-family: var(--mono); font-size: 13px; color: var(--soft); letter-spacing: .04em; }}
h1 {{ font-family: var(--display); font-weight: 400; font-size: clamp(34px, 6.4vw, 62px); line-height: 1.16; margin: 0; text-wrap: balance; }}
h1 em {{ font-style: normal; color: var(--blue); }}
.lede {{ font-size: 19px; color: var(--soft); max-width: 640px; margin: 0; }}
h2 {{ font-family: var(--display); font-weight: 400; font-size: clamp(25px, 4vw, 34px); line-height: 1.3; margin: 0; text-wrap: balance; }}
h2 .no {{ font-family: var(--mono); font-size: 14px; color: var(--blue); display: block; letter-spacing: .06em; margin-bottom: 4px; }}
p {{ margin: 0; }}
a {{ color: var(--blue); }}
code {{ font-family: var(--mono); font-size: .88em; background: var(--blue-soft); padding: 1px 5px; border-radius: 3px; }}
figure {{ margin: 0; display: flex; flex-direction: column; gap: 8px; }}
figure img {{ width: 100%; height: auto; display: block; border: 1px solid var(--rule); background: var(--sheet); }}
figcaption {{ font-size: 14px; color: var(--soft); line-height: 1.6; }}
.pair {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 20px; }}
.facts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); border-top: 1px solid var(--ink); border-bottom: 1px solid var(--rule); }}
.facts div {{ padding: 14px 14px 14px 0; display: flex; flex-direction: column; gap: 2px; }}
.facts b {{ font-family: var(--mono); font-weight: 600; font-size: 24px; font-variant-numeric: tabular-nums; }}
.facts span {{ font-size: 13.5px; color: var(--soft); line-height: 1.5; }}
.facts .zero b {{ color: var(--amber); }}
blockquote {{ margin: 0; padding: 4px 0 4px 18px; border-left: 3px solid var(--blue); color: var(--ink); font-size: 16.5px; }}
blockquote cite {{ display: block; font-style: normal; font-size: 13.5px; color: var(--soft); margin-top: 6px; }}
ul, ol {{ margin: 0; padding-left: 1.3em; display: flex; flex-direction: column; gap: 8px; }}
.tablebox {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; font-size: 15px; line-height: 1.6; min-width: 520px; }}
th, td {{ text-align: left; padding: 9px 12px 9px 0; border-bottom: 1px solid var(--rule); vertical-align: top; }}
th {{ font-weight: 500; color: var(--soft); font-size: 13.5px; }}
td.n {{ font-family: var(--mono); font-variant-numeric: tabular-nums; white-space: nowrap; }}
.tag {{ display: inline-block; font-size: 12.5px; padding: 1px 8px; border-radius: 99px; white-space: nowrap; }}
.tag.no {{ background: var(--amber-soft); color: var(--amber); }}
.tag.ok {{ background: var(--blue-soft); color: var(--blue); }}
.chartbox {{ background: var(--sheet); border: 1px solid var(--rule); padding: 14px 10px 6px; overflow-x: auto; }}
.chart {{ width: 100%; min-width: 560px; height: auto; display: block; }}
.chart .grid {{ stroke: var(--rule); stroke-width: 1; }}
.chart .tick {{ font: 11px var(--mono); fill: var(--soft); }}
.chart .axis {{ font: 12px var(--body); fill: var(--soft); }}
.chart .bot {{ fill: var(--bar-b); }} .chart .topc {{ fill: var(--bar-a); }}
.chart .bot.hot, .chart .topc.hot {{ fill: var(--amber); }} .chart .topc.hot {{ opacity: .6; }}
.chart .need {{ fill: none; stroke: var(--blue); stroke-width: 2.4; stroke-linejoin: round; }}
.chart .lead {{ stroke: var(--ink); stroke-width: 1; }}
.chart .note {{ font: 500 13px var(--body); fill: var(--ink); paint-order: stroke; stroke: var(--sheet); stroke-width: 5px; stroke-linejoin: round; }} .chart .note2 {{ font: 12px var(--body); fill: var(--soft); }}
.legend {{ display: flex; flex-wrap: wrap; gap: 6px 18px; font-size: 13.5px; color: var(--soft); }}
.legend i {{ display: inline-block; width: 14px; height: 10px; margin-right: 6px; vertical-align: baseline; }}
.legend .l1 {{ background: var(--bar-a); }} .legend .l2 {{ background: var(--bar-b); }} .legend .l3 {{ background: var(--blue); height: 3px; vertical-align: middle; }}
.cmp {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 0; border: 1px solid var(--rule); background: var(--sheet); }}
.cmp div {{ padding: 16px 18px; display: flex; flex-direction: column; gap: 4px; }}
.cmp div + div {{ border-left: 1px solid var(--rule); }}
.cmp b {{ font-family: var(--mono); font-size: 22px; }}
.cmp span {{ font-size: 14px; color: var(--soft); line-height: 1.55; }}
.end {{ border-top: 1px solid var(--rule); padding-top: 20px; font-size: 14px; color: var(--soft); line-height: 1.7; }}
@media (max-width: 560px) {{ body {{ font-size: 16px; }} .cmp div + div {{ border-left: 0; border-top: 1px solid var(--rule); }} }}
</style>

<div class="wrap">
<header class="top">
  <div class="kicker">AIPEN-P1 · 2026-11-11 21:28 → 11-12 · Claude Fable 5.2</div>
  <h1>一句话需求，<em>AI</em> 把一支笔从原理图做到外壳</h1>
  <p class="lede">原理图、四层电路板、固件、电脑端软件、三维外壳，全部由 Claude Fable 5.2 在两个自然日内完成。这支笔还没有打样，下面每一处“没验证”都会标出来。</p>
  {fig("hero", "外壳渲染图（CAD 模型渲染，不是实物照片）。笔身 Φ14 × 158.4 mm，22 mm 长锥笔尖，顶面一道 6.9 mm 宽的平面。", alt="AI 笔 P1 外壳渲染图")}
  <div class="facts">
    <div><b>65</b><span>个器件，46 个网络</span></div>
    <div><b>145.4×10</b><span>毫米，四层主板</span></div>
    <div><b>1411</b><span>段走线，177 个过孔</span></div>
    <div><b>0</b><span>条嘉立创 DRC 报错，飞线为零</span></div>
    <div><b>34 · 44 · 282</b><span>固件、上位机、联调模拟的测试项，全部通过</span></div>
    <div class="zero"><b>0</b><span>块实物板。没有打样，没有任何实测</span></div>
  </div>
</header>

<section class="col">
  <h2><span class="no">01</span>起点是一句话</h2>
  <blockquote>这个网站是我在嘉立创进行第一版 AI 创作，我目前要把它改版成 AI 笔。请你帮我实现，ID 结构、硬件、软件，需要硬件可以正常运行。硬件选型考虑成本，焊接容易程度。<cite>用户原话，2026-11-11</cite></blockquote>
  <p>第一版是一个握持式控制器：ESP32-S3 模组、六轴、麦克风、功放、振动马达，73 个器件。AI 先把它读懂，再问了四个问题定方向。用户的回答是：笔形 AI 控制器（空中指向、圈选、按住说话、左右键），Φ14 细圆笔配裸芯片，加振动和小扬声器，自己手焊。</p>
  <p>做到一半用户又补了三条：笔里塞一段笔芯能写字；写字时能感应落笔；外形参考 Apple Pencil 的气质。</p>
</section>

<section class="col">
  <h2><span class="no">02</span>选型：把“好焊”和“便宜”落到每一颗料</h2>
  <p>手焊这个条件决定了很多事。第一版里的 BGA 充电芯片、升降压加电感、触觉驱动芯片全部去掉，换成有引脚的封装。必须用热风的只剩三颗：主控、六轴、麦克风。</p>
  <div class="tablebox"><table>
    <tr><th>功能</th><th>器件</th><th>为什么选它</th></tr>
    <tr><td>主控</td><td>ESP32-S3-PICO-1-N8R8</td><td>晶振、Flash、PSRAM 都在芯片里，外围只剩去耦和复位阻容</td></tr>
    <tr><td>六轴 / 麦克风</td><td>BMI270 / ICS-43434</td><td>第一版已经上板验证，驱动和指向算法直接复用</td></tr>
    <tr><td>功放</td><td>NS4168</td><td>I2S 直入，1.27 mm 脚距，烙铁能焊</td></tr>
    <tr><td>充电 / 稳压</td><td>TP4057 / ME6217</td><td>都是 SOT-23，线性方案，没有电感</td></tr>
    <tr><td>笔尖压感</td><td>DRV5055A3 线性霍尔</td><td>笔芯后退时磁铁靠近，不接触；一颗三脚料</td></tr>
  </table></div>
  <p>“距离传感器感应笔迹”这条没有做进主板，只留了外接焊盘。笔迹还原目前只有“压感加六轴”这一条路，属于实验性质。</p>
</section>

<section class="col">
  <h2><span class="no">03</span>原理图：AI 直接操作嘉立创</h2>
  <p>AI 通过一个桥接插件在嘉立创 EDA 专业版里执行脚本：放器件、连线、加网络名、分模块框。每次写入前校验文档编号，写完读回网表逐项比对。</p>
  <p>踩过的坑都留了记录。比如按立创编号取器件，会随机命中别人上传的同名库，只好全部换成官方系统库重放。</p>
</section>
<div class="pair">
  {fig("v1", "起点：嘉立创里的第一版原理图（阶段截图）")}
  {fig("sch", "AI 笔 P1 原理图全景：八个功能分区。网表读回零差异，原理图 DRC 零条目。")}
</div>

<section class="col">
  <h2><span class="no">04</span>电路板：10 毫米宽，换了五种办法</h2>
  <p>板子要塞进 Φ11.8 的圆形内腔，只有 10 mm 宽，145 mm 长。主控在笔尖一端，再往前就是天线，所以 25 个网络只能朝笔尾一个方向出线。</p>
  <ol>
    <li><b>整板自动布线</b>：跑了 28 分钟，进度条到 100%，板上一条线都没有。没全通就整体丢弃。</li>
    <li><b>分批自动布线</b>：33 个网络布通，最后 11 个被先布的线堵死，它不会拆线重布。</li>
    <li><b>自己写寻路布线器</b>：逐个网络找路，在两三个网络之间来回震荡。</li>
    <li><b>协商拥塞</b>：所有线先挤在一起，被挤占的地方逐轮涨价，各自让开。第一次显示“全部布通”。</li>
    <li><b>改四层</b>：见下文。</li>
  </ol>
  <p>第四种办法的“全部布通”是假的。写进嘉立创，DRC 报了 226 条未连通。原因是程序把主控引脚预先引出的短线算成了“已经连上”，14 个网络其实根本没布。</p>
</section>
<div class="pair">
  {fig("placed", "65 个器件摆进笔形板框：左边笔尖，右边笔尾 USB（阶段截图，早期布局）")}
  {fig("empty", "整板自动布线跑完 28 分钟后的结果：一条线都没留下（阶段截图）")}
</div>

<section class="col">
  <h2><span class="no">05</span>先算账，再谈算法</h2>
  <p>修掉假收敛之后，协商布线反而不收敛了，47 轮过去始终有二十八九个网络互相压线。AI 没有继续调参数，而是写了一个截面容量核算：沿笔身每毫米切一刀，数这一刀上两层各能并排过几条线，有多少网络必须穿过去。</p>
</section>
<div class="col" style="max-width:800px">
  <div class="chartbox">{CHART}</div>
  <div class="legend"><span><i class="l1"></i>顶层通道</span><span><i class="l2"></i>底层通道</span><span><i class="l3"></i>必须穿过的网络数</span><span>两层板，改布局之前；x=28 处主控引脚本身占着位置，读数偏紧</span></div>
</div>
<section class="col">
  <p>离笔尖 47 mm 的地方，两个顶键之间，顶面是状态灯和三颗电阻，底面同一位置是六轴和两颗电容。通道 22 条，要过的网络 22 个。换什么算法都布不通，只能改布局。</p>
  <p>于是改成“中脊”布局：器件沿中线排，两侧留给过路的线。同时把寻路内核用 C 重写，一轮从 100 多秒降到 2 秒左右，十个核同时试不同参数。信号线从 0.2 mm 改成 6 mil。冲突网络从 28 个降到 9 到 13 个，然后再也降不下去。</p>
  <p>最后做了一次对照：同一份布局，同一个程序，只改层数。</p>
  <div class="cmp">
    <div><b>两层</b><span>150 轮不收敛，最少时还有 13 个网络互相压线</span></div>
    <div><b>四层</b><span>内层一整层做地，内层二走线。28 轮收敛</span></div>
  </div>
  <p>改四层是 AI 在用户不在场时提出的，事后由用户确认。代价是板子更贵，差价没有核过。好处是多了一整层完整的地，对裸芯片加板载天线的窄板来说，射频和音频都更稳。AI 没有声称“两层一定布不通”，只说它的程序在两层上收不拢。</p>
</section>
<div class="pair">
  {fig("stuck", "两层卡住时的样子：带白芯的线还在互相压（程序绘图）。上为顶层，下为底层。")}
  {fig("done", "四层布通后的前半段：自上而下是顶层、底层、内层二（程序绘图）")}
</div>
{fig("eda", "写进嘉立创之后的四层主板。走线 1411 段，过孔 177 个，四层铺地。DRC 零条目，飞线为零，设计规则的各项下限没有放宽。")}

<section class="col">
  <h2><span class="no">06</span>固件和电脑端软件：交给并行的子任务</h2>
  <p>画板的同时，AI 派出子任务移植固件、改电脑端的调试软件，自己负责复核。固件在 ESP-IDF v5.2.3 下四个档位编译 0 警告。测试全部由主任务重新跑过一遍：固件电脑端 34/34，上位机 44/44，固件对上位机的联调模拟 282/282。</p>
  <p>子任务还反过来查出了原理图的一个问题：电源开关关着、插 USB 充电时，检测分压会向没上电的主控引脚灌电流。核对属实，加了一颗 100k 电阻。</p>
</section>
<div class="pair">
  {fig("host", "电脑端的“书写 / 笔尖压感”面板：读数、基线、噪声、模式、阈值。连的是虚拟笔，数据是模拟的。")}
  {fig("tip_gif", "笔尖内部：笔芯、带磁铁的滑块、板底的霍尔（CAD 动画）")}
</div>

<section class="col">
  <h2><span class="no">07</span>外壳：跟着电路板走的参数化模型</h2>
  <p>外壳用 FreeCAD 脚本建模，直接读取电路板的布局数据。板子上的按键、状态灯、麦克风挪了位置，外壳重新生成一遍就跟上了。最终版 9 个打印件与电路板、电池、马达的占位体干涉为零。</p>
  <p>一根纯白圆杆，没有长缝，没有笔夹。电路板从笔尾整体推入。尺寸都是名义值，没有做打印公差，也没有人握过它。</p>
</section>
<div class="pair">
  {fig("xray", "外壳半透明后的内部：笔芯、主控、按键、马达、电池、扬声器、USB")}
  {fig("explode_gif", "爆炸展开（CAD 动画）")}
</div>

<section class="col">
  <h2><span class="no">08</span>AI 自己犯过的错</h2>
  <p>这部分比成果更值得看。每一条都是被嘉立创的 DRC 或者测试抓出来的，不是 AI 自己发现的。</p>
  <ul>
    <li><b>“布通了”是假的。</b>三次。扇出短线被算成已连接；板底的电容把正上方顶层引脚的短线算到自己头上；自查脚本不认“线从焊盘上穿过”和“十字交叉”。</li>
    <li><b>一个结论只对了一半。</b>过孔不被连通性检查承认，AI 先归因于“尺寸取整后低于规则下限”。后来发现尺寸正好的新建过孔同样不算数，要对它再改写一次才行。真正起作用的是那次改写。</li>
    <li><b>先布线，后想起查高度。</b>两个 2 mm 高的按键靠边放，会顶到圆形内壁。只能取消布线重来。</li>
    <li><b>猜不如看图。</b>串口两条线 40 轮布不通，AI 先猜是通道太窄，把主控挪了 1 mm，没用。把障碍图画出来才看到两条线必须交叉。</li>
    <li><b>地焊盘被围死。</b>先布信号再补地过孔，12 个地焊盘四周全是线。后来把“每个地焊盘就近打孔”也放进协商。</li>
  </ul>
  <p>由此定下的规矩：程序的结论只当线索，写入之前过独立自查，最后以嘉立创 DRC 和飞线数为准。两者不一致时，先怀疑自己的脚本。</p>
</section>

<section class="col">
  <h2><span class="no">09</span>现在到哪一步，哪些还没做</h2>
  <div class="tablebox"><table>
    <tr><th>项目</th><th>状态</th><th>依据或缺口</th></tr>
    <tr><td>原理图</td><td><span class="tag ok">完成</span></td><td>网表读回零差异，原理图 DRC 零条目</td></tr>
    <tr><td>四层主板</td><td><span class="tag ok">完成</span></td><td>嘉立创 DRC 零条目，飞线为零；Gerber、坐标、BOM 已导出</td></tr>
    <tr><td>固件 / 上位机</td><td><span class="tag ok">测试通过</span></td><td>34/34、44/44、282/282，全部在电脑上跑，没有接实物</td></tr>
    <tr><td>外壳模型</td><td><span class="tag ok">完成</span></td><td>干涉检查为零；名义尺寸，没有打印</td></tr>
    <tr><td>物理叠层</td><td><span class="tag no">未定义</span></td><td>编辑器里没有按四层设置叠层，板厚以下单时的选择为准</td></tr>
    <tr><td>射频</td><td><span class="tag no">未验证</span></td><td>馈线没有做阻抗计算，天线匹配位默认直通</td></tr>
    <tr><td>笔尖压感</td><td><span class="tag no">未验证</span></td><td>阈值和量程是估的；霍尔由 GPIO 供电，基线可能漂</td></tr>
    <tr><td>续航</td><td><span class="tag no">估算</span></td><td>按手册典型值相加，连续指向约 4 到 5 小时</td></tr>
    <tr><td>整机</td><td><span class="tag no">未打样</span></td><td>没有实物，没有任何实测</td></tr>
  </table></div>
  <p>下一步是打样、手焊、上电，把上面的“未验证”一条条变成实测数据。到那时才能说这支笔能用。</p>
</section>

<div class="col end">
  本文的图分三类：嘉立创和电脑端软件的阶段截图（不是连续录屏）、程序绘制的布线图、CAD 模型的渲染图和动画。没有任何一张是实物照片。<br>
  全部工作由 Claude Fable 5.2 在 Claude Code 里完成，其中固件移植和上位机由它派出的子任务完成、主任务复跑测试。用户做的决定：四个方向问题、两条补充需求、一句外形参考、是否接受四层。
</div>
</div>
'''
(HERE / "artifact.html").write_text(HTML)                 # 发布成网页用：发布时平台会自动补上文档骨架
(HERE / "index.html").write_text('<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n</head>\n<body style="margin:0">\n' + HTML + '</body>\n</html>\n')   # 本地双击打开用
print("index.html", len(HTML), "字符；assets：", sorted(p.name for p in A.iterdir()), "共", round(sum(p.stat().st_size for p in A.iterdir()) / 1e6, 2), "MB")
