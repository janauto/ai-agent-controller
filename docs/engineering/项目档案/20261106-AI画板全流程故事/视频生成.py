"""生成竖版短视频《AI 画板十日记》（1080×1920，30fps，中文配音 + 烧录字幕）。

用法：python3 视频生成.py <临时目录> [音色]   例：python3 视频生成.py /tmp/v zh-CN-YunxiNeural
依赖：edge-tts（微软神经网络语音，需联网；默认音色晓晓 zh-CN-XiaoxiaoNeural）、ffmpeg、Pillow、Noto Sans CJK SC（~/Library/Fonts）。
配音仍是 AI 合成，只是更接近真人；要换真人配音，按「视频分镜与字幕.json」的 say 文本逐段录音后替换 tts()。
本机 ffmpeg 没有 drawtext/subtitles 滤镜，所以字幕和卡片全部用 Pillow 画好再逐帧送进 ffmpeg。
画面全部取自项目真实阶段截图，片中标注「阶段截图快放 · 非连续录屏」。
"""
import asyncio, json, pathlib, subprocess, sys, time, wave, array
import edge_tts

HERE = pathlib.Path(__file__).resolve().parent
ASSET = HERE / "素材"
VASSET = ASSET / "视频"
TMP = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "_tmp"
TMP.mkdir(parents=True, exist_ok=True)
OUT = HERE / "AI画板十日记-竖版.mp4"
VOICE = sys.argv[2] if len(sys.argv) > 2 else "zh-CN-XiaoxiaoNeural"
RATE = "+6%"   # 语速微调，让总长保持在两分钟内

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FONT_DIR = pathlib.Path.home() / "Library/Fonts"
def font(weight, size):
    return ImageFont.truetype(str(FONT_DIR / f"NotoSansCJKsc-{weight}.otf"), size)
SERIF = "/System/Library/Fonts/Supplemental/Songti.ttc"
def serif(size):
    return ImageFont.truetype(SERIF, size, index=0)  # Songti SC Black

BG = (13, 21, 18)
PANEL = (21, 31, 27)
INK = (234, 240, 236)
MUTED = (150, 165, 157)
MASK = (92, 199, 150)
PIT = (255, 110, 122)
SILK = (242, 201, 76)
LINE = (40, 54, 47)

BOX = (60, 230, 1020, 1210)  # 图片区域
CAP_Y = 1270

# ---------- 分镜 ----------
# img: 图片文件；card: 自绘卡片；caption: 屏幕字幕（【】内高亮）；say: 配音文本
SEGS = [
    dict(ch="AI 画板十日记", card="cover", say="我们让 ChatGPT 从一张白纸开始，给一个手持 AI 控制器，画一块电路板。",
         caption="让 ChatGPT 从一张白纸开始，给手持 AI 控制器【画一块电路板】"),
    dict(ch="从 0 到 1", card="flow",
         say="第一步，让它直接操作嘉立创 EDA，自己放元件、自己连线。",
         caption="第一步：AI 直接操作嘉立创 EDA\n【自己放元件、自己连线】"),
    dict(ch="从 0 到 1", img=ASSET / "sch-machine.jpg", shot=True,
         say="它画的第一版原理图，机器能懂，人看不懂。",
         caption="第一版原理图：【机器能懂，人看不懂】"),
    dict(ch="从 0 到 1", img=ASSET / "sch-human.jpg", shot=True,
         say="我们要求它按功能分成八个模块，配上中文标题，才变成人能审的图。",
         caption="分成 8 个功能模块、配上中文标题，【人才看得懂】"),
    dict(ch="从 0 到 1", montage=[VASSET / f"layout-{f}.jpg" for f in
         ["f008", "f015", "f022", "f029", "f036", "f043", "f050", "f064", "f071", "f085"]], shot=True, cover=(960, 820),
         say="接着，把五十多个元件塞进两指宽的板子，一根一根地布线。",
         caption="50 多个元件，塞进【两指宽】的板子，一根根布线"),
    dict(ch="踩坑", img=ASSET / "fail.jpg", shot=True, cover=(960, 820),
         say="坑一个接一个。动了一根线，另一根悄悄断了。",
         caption="坑一：动一根线\n【另一根悄悄断了】"),
    dict(ch="踩坑", card="pits",
         say="它说改好了，刷新一看，又变回去了。超时以为失败，重做一次，结果画了两遍。",
         caption="坑二：说改好了，【刷新又回来了】\n坑三：超时重做，【同样的东西画了两遍】"),
    dict(ch="踩坑", img=VASSET / "drc-crop.jpg", shot=True,
         say="软件检查一度报出两百多条错误，最后清到了零。",
         caption="检查一度报出【217 条】错误\n最后清到 0"),
    dict(ch="踩坑", card="zero",
         say="但零错误，不等于能用。我们又请另一个 AI 来审稿，它也会看错手册。最后一律以原厂资料为准。",
         caption="另一个 AI 来审稿，它也会看错手册\n最后一律【以原厂资料为准】"),
    dict(ch="从 0 到 1", img=ASSET / "cam.jpg", shot=False,
         say="一路登记了三十个坑。第八天，首板送去打样。",
         caption="一路登记了【30 个坑】，第 8 天，首板送去打样",
         note="制造文件预览，非实物照片"),
    dict(ch="最意外的一课", card="twist",
         say="最意外的一课，出现在下单的时候。",
         caption="最意外的一课，出现在【下单】的时候"),
    dict(ch="最意外的一课", card="mic",
         say="AI 选型只看性能。麦克风缺货，要等十天；换成现货，单价从八块五，涨到二十八块。",
         caption="AI 选型只看性能，麦克风缺货\n换成现货，单价【¥8.50 → ¥28.13】"),
    dict(ch="最意外的一课", card="moq",
         say="USB 插座，最少要买八百个；精密电阻只能海外代购，要等两周。",
         caption="USB 插座【最少买 800 个】\n精密电阻海外代购【要等两周】"),
    dict(ch="最意外的一课", img=ASSET / "j2.jpg", shot=False,
         say="电池插座找不到替代，干脆不装，电池线直接焊上去。",
         caption="电池插座买不到，干脆不装，【电池线直接焊】"),
    dict(ch="最意外的一课", card="lesson",
         say="原来，交期、起订量和价格，应该在选型的第一步就考虑进去。",
         caption="交期、起订量、价格\n应该在【选型第一步】就考虑"),
    dict(ch="现状", img=ASSET / "vias.jpg", shot=True, cover=(960, 820),
         say="现在的板子还不完美。一百九十二个过孔，看着密密麻麻；音频干扰还在整改；首板也还没上电。",
         caption="【192 个过孔】，看着密密麻麻\n音频干扰在整改，首板还没上电"),
    dict(ch="下一版", card="next",
         say="下一步，试试四层板来减少过孔，先规划走线，再把现货和交期写进选型规则。",
         caption="下一版：四层板、先规划走线\n【现货和交期写进选型规则】"),
    dict(ch="AI 画板十日记", card="end",
         say="AI 能把板子画出来。能不能买到、造得出、用得好，还要一步步验证。",
         caption="AI 能把板子画出来\n买得到、造得出、用得好\n【还要一步步验证】"),
]

# ---------- 文字工具 ----------
def parse(text):
    """把 【】 高亮拆成 (字符, 是否高亮) 序列。"""
    out, hi = [], False
    for c in text:
        if c == "【": hi = True; continue
        if c == "】": hi = False; continue
        out.append((c, hi))
    return out

def wrap(chars, f, maxw):
    """按“词”换行：连续的英文/数字/金额算一个词，标点跟随前一个词，避免把 EDA、¥8.50 拆开。"""
    WORD = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.%¥-–→")
    PUNCT = set("，。、；：！？）”")
    tokens = []
    for c, hi in chars:
        if c == "\n":
            tokens.append([("\n", hi)]); continue
        if tokens and tokens[-1][0][0] != "\n" and (
                (c in WORD and all(x in WORD for x, _ in tokens[-1])) or c in PUNCT):
            tokens[-1].append((c, hi))
        else:
            tokens.append([(c, hi)])
    lines, cur, curw = [], [], 0
    for tok in tokens:
        if tok[0][0] == "\n":
            lines.append(cur); cur, curw = [], 0; continue
        tw = sum(f.getlength(c) for c, _ in tok)
        if curw + tw > maxw and cur:
            lines.append(cur); cur, curw = [], 0
        cur.extend(tok); curw += tw
    if cur: lines.append(cur)
    return lines

def draw_rich(d, x, y, text, f, maxw, color=INK, hcolor=SILK, lh=1.5, align="left"):
    lines = wrap(parse(text), f, maxw)
    size = f.size
    for line in lines:
        lw = sum(f.getlength(c) for c, _ in line)
        cx = x + (maxw - lw) / 2 if align == "center" else x
        for c, hi in line:
            d.text((cx, y), c, font=f, fill=hcolor if hi else color)
            cx += f.getlength(c)
        y += size * lh
    return y

# ---------- 底板 ----------
def base(seg, idx, total):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # 顶栏
    d.text((60, 92), "AI 画板十日记", font=font("Bold", 34), fill=INK)
    tag = seg["ch"]
    tf = font("Medium", 28)
    tw = tf.getlength(tag)
    d.rounded_rectangle((1020 - tw - 36, 86, 1020, 136), radius=6, outline=MASK, width=3)
    d.text((1020 - tw - 18, 92), tag, font=tf, fill=MASK)
    # 进度条：像一排焊盘
    n = total
    gap = 6
    pw = (960 - gap * (n - 1)) / n
    for i in range(n):
        x0 = 60 + i * (pw + gap)
        d.rectangle((x0, 168, x0 + pw, 176), fill=SILK if i <= idx else LINE)
    # 字幕
    draw_rich(d, 60, CAP_Y, seg["caption"], font("Bold", 62), 960, lh=1.5)
    # 底注
    foot = "阶段截图快放 · 非连续录屏" if seg.get("shot") else seg.get("note", "")
    if foot:
        d.text((60, 1800), foot, font=font("Regular", 28), fill=MUTED)
    d.text((1020 - font("Regular", 28).getlength("ChatGPT 设计 · 嘉立创 EDA"), 1800),
           "ChatGPT 设计 · 嘉立创 EDA", font=font("Regular", 28), fill=MUTED)
    return im

# ---------- 卡片 ----------
def card(kind):
    bw, bh = BOX[2] - BOX[0], BOX[3] - BOX[1]
    im = Image.new("RGB", (bw, bh), PANEL)
    d = ImageDraw.Draw(im)
    if kind == "cover":
        hero = Image.open(ASSET / "hero.jpg").convert("RGB")
        hero = hero.crop((0, 0, 585, 800))  # 左侧主视图
        hero = hero.resize((bw, round(hero.height * bw / hero.width)), Image.LANCZOS)
        im.paste(hero.crop((0, 0, bw, min(bh, hero.height))), (0, 0))
        ov = Image.new("RGBA", (bw, 330), (13, 21, 18, 225))
        im.paste(ov, (0, bh - 330), ov)
        d = ImageDraw.Draw(im)
        d.text((40, bh - 300), "让 AI 从零", font=serif(92), fill=INK)
        d.text((40, bh - 185), "画一块电路板", font=serif(92), fill=MASK)
        d.text((bw - 330, 30), "概念渲染，非实物", font=font("Regular", 26), fill=(60, 60, 60))
    elif kind == "flow":
        boxes = [("ChatGPT", "读需求、选零件、写操作步骤"), ("嘉立创 EDA 官方接口", "AI 直接在软件里放元件、连线"),
                 ("原理图 → 电路板 → 制造文件", "每一步保存、重开、再检查")]
        y = 60
        for i, (a, b) in enumerate(boxes):
            d.rounded_rectangle((60, y, bw - 60, y + 210), radius=10, outline=MASK if i != 1 else SILK, width=4)
            d.text((100, y + 38), a, font=font("Black", 56), fill=INK)
            d.text((100, y + 126), b, font=font("Medium", 38), fill=MUTED)
            y += 210
            if i < 2:
                d.polygon([(bw / 2 - 26, y + 30), (bw / 2 + 26, y + 30), (bw / 2, y + 70)], fill=MASK)
                y += 100
        d.text((60, bh - 70), "不是生成一张图片，是在专业软件里真画", font=font("Medium", 36), fill=SILK)
    elif kind == "pits":
        rows = [("EDA-006", "动一根线，另一根悄悄断了"), ("EDA-007", "说改好了，刷新又回来了"),
                ("EDA-002", "超时重做，画了两遍"), ("EDA-016", "说是双层板，厚度却不对"),
                ("EDA-012", "0 个错误 ≠ 能用"), ("EDA-028", "AI 审 AI，也会看错")]
        d.text((50, 50), "已登记 30 个坑，节选：", font=font("Medium", 38), fill=MUTED)
        y = 150
        for code, t in rows:
            d.rounded_rectangle((50, y, 270, y + 70), radius=6, outline=PIT, width=3)
            d.text((70, y + 12), code, font=font("Bold", 36), fill=PIT)
            d.text((300, y + 8), t, font=font("Bold", 44), fill=INK)
            y += 130
    elif kind == "zero":
        d.text((60, 200), "DRC", font=font("Black", 80), fill=MUTED)
        d.text((60, 300), "0 个错误", font=font("Black", 150), fill=MASK)
        d.text((60, 500), "≠ 能用", font=font("Black", 150), fill=PIT)
        draw_rich(d, 60, 740, "检查只查它会查的东西：零件对不对、装不装得进外壳、通电后会怎样，它都不管。",
                  font("Medium", 40), bw - 120, color=MUTED, lh=1.55)
    elif kind == "twist":
        d.text((60, 300), "板子画完了，", font=serif(96), fill=INK)
        d.text((60, 440), "去下单——", font=serif(96), fill=INK)
        d.text((60, 600), "买不到。", font=serif(140), fill=PIT)
    elif kind == "mic":
        d.text((60, 70), "麦克风", font=font("Bold", 56), fill=INK)
        d.text((60, 170), "设计时指定的型号", font=font("Medium", 36), fill=MUTED)
        d.text((60, 220), "缺货 · 等 7–10 个工作日", font=font("Black", 64), fill=PIT)
        d.line((60, 360, bw - 60, 360), fill=LINE, width=3)
        d.text((60, 400), "换成现货 · 4 小时发货", font=font("Medium", 40), fill=MUTED)
        d.text((60, 470), "¥8.50", font=font("Black", 130), fill=MUTED)
        d.text((60 + font("Black", 130).getlength("¥8.50 "), 470), "→", font=font("Black", 130), fill=MUTED)
        d.text((60, 640), "¥28.13", font=font("Black", 170), fill=SILK)
        d.text((60, 860), "价格为 2026-11-04 商城页面查询时点", font=font("Regular", 30), fill=MUTED)
    elif kind == "moq":
        d.text((60, 70), "USB 插座", font=font("Bold", 56), fill=INK)
        d.text((60, 150), "最少起订", font=font("Medium", 40), fill=MUTED)
        d.text((60, 200), "800 个", font=font("Black", 150), fill=SILK)
        d.text((60, 380), "我们只做 1 块板", font=font("Medium", 40), fill=MUTED)
        d.line((60, 480, bw - 60, 480), fill=LINE, width=3)
        d.text((60, 520), "0.1% 精密电阻", font=font("Bold", 56), fill=INK)
        d.text((60, 600), "国内无货 · 海外代购", font=font("Medium", 40), fill=MUTED)
        d.text((60, 650), "8–14 天", font=font("Black", 150), fill=PIT)
        d.text((60, 860), "最后放宽到 0.5%，重新核算误差", font=font("Medium", 36), fill=MUTED)
    elif kind == "lesson":
        items = [("交期", "多久能到"), ("起订量", "最少买多少"), ("单价", "一块板花多少"), ("替代", "有没有国产现货")]
        d.text((60, 70), "选型第一步就该问的：", font=font("Bold", 50), fill=INK)
        y = 200
        for a, b in items:
            d.rounded_rectangle((60, y, bw - 60, y + 150), radius=8, fill=(26, 40, 34))
            d.text((100, y + 38), a, font=font("Black", 64), fill=SILK)
            d.text((420, y + 50), b, font=font("Medium", 46), fill=INK)
            y += 180
    elif kind == "next":
        items = ["四层板，减少过孔", "人先规划走线通道", "把“好看”写进规则", "现货和交期写进选型", "焊板、上电、实测"]
        d.text((60, 70), "下一版", font=font("Black", 70), fill=MASK)
        y = 220
        for i, t in enumerate(items):
            d.ellipse((60, y + 12, 104, y + 56), outline=MASK, width=5)
            d.text((140, y), t, font=font("Bold", 54), fill=INK)
            y += 140
    elif kind == "end":
        hero = Image.open(ASSET / "cam.jpg").convert("RGB")
        hero = hero.resize((round(hero.width * bh / hero.height), bh), Image.LANCZOS)
        im.paste(hero, ((bw - hero.width) // 2, 0))
        band = Image.new("RGBA", (bw, 170), (13, 21, 18, 235))
        im.paste(band, (0, bh - 170), band)
        d = ImageDraw.Draw(im)
        d.text((40, bh - 150), "首板打样中", font=font("Black", 56), fill=SILK)
        d.text((40, bh - 70), "未焊接 · 未上电 · 制造文件预览，非实物照片", font=font("Medium", 32), fill=INK)
    return im

def fit(img, cover=None):
    """cover=(宽, 高)：按该画幅从中心裁满后放大；否则完整放进图片区。"""
    bw, bh = BOX[2] - BOX[0], BOX[3] - BOX[1]
    if cover:
        cw, ch = cover
        r = cw / ch
        if img.width / img.height > r:
            nw = img.height * r; x0 = (img.width - nw) / 2
            img = img.crop((round(x0), 0, round(x0 + nw), img.height))
        else:
            nh = img.width / r; y0 = (img.height - nh) / 2
            img = img.crop((0, round(y0), img.width, round(y0 + nh)))
        return img.resize((cw, ch), Image.LANCZOS)
    s = min(bw / img.width, bh / img.height)
    return img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)

def zoomed(img, t):
    """t∈[0,1]，在图片自身矩形内缓慢放大 1.00→1.06。"""
    z = 1 + 0.06 * t
    w, h = img.size
    cw, ch = w / z, h / z
    box = ((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2)
    return img.resize((w, h), Image.BICUBIC, box=box)

# ---------- 配音 ----------
def tts(i, text):
    mp3 = TMP / f"s{i:02d}-{VOICE}.mp3"
    wav = TMP / f"s{i:02d}.wav"
    for attempt in range(3):
        try:
            if not mp3.exists() or mp3.stat().st_size == 0:
                asyncio.run(asyncio.wait_for(edge_tts.Communicate(text, VOICE, rate=RATE).save(str(mp3)), 60))
            break
        except Exception as e:
            mp3.unlink(missing_ok=True)
            if attempt == 2:
                raise
            print(f"第 {i} 段合成失败（{e}），重试"); time.sleep(2)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-af", "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse",
                    "-ac", "1", "-ar", "44100",
                    "-sample_fmt", "s16", str(wav)], check=True)
    with wave.open(str(wav)) as w:
        n = w.getnframes()
        data = array.array("h", w.readframes(n))
    return data

def main():
    rate = 44100
    pad_before, pad_after = 0.25, 0.45
    audio = array.array("h")
    plan = []
    for i, seg in enumerate(SEGS):
        a = tts(i, seg["say"])
        dur = pad_before + len(a) / rate + pad_after
        nframes = round(dur * FPS)
        dur = nframes / FPS
        audio.extend([0] * round(pad_before * rate))
        audio.extend(a)
        target = round(sum(p[1] for p in plan) * rate + dur * rate) if plan else round(dur * rate)
        target = round((sum(p[1] for p in plan) + dur) * rate)
        audio.extend([0] * max(0, target - len(audio)))
        del audio[target:]
        plan.append((seg, dur, nframes))
    full_wav = TMP / "voice.wav"
    with wave.open(str(full_wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(audio.tobytes())

    total = sum(p[1] for p in plan)
    print(f"总时长 {total:.1f}s，{len(plan)} 个镜头")
    silent = TMP / "silent.mp4"
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                           str(silent)], stdin=subprocess.PIPE)
    timeline = []
    t0 = 0.0
    for idx, (seg, dur, nframes) in enumerate(plan):
        bg = base(seg, idx, len(plan))
        bw, bh = BOX[2] - BOX[0], BOX[3] - BOX[1]
        if "card" in seg:
            pics = [card(seg["card"])]
        elif "montage" in seg:
            pics = [fit(Image.open(p).convert("RGB"), seg.get("cover")) for p in seg["montage"]]
        else:
            pics = [fit(Image.open(seg["img"]).convert("RGB"), seg.get("cover"))]
        for k in range(nframes):
            t = k / max(1, nframes - 1)
            if len(pics) > 1:
                pic = pics[min(len(pics) - 1, int(t * len(pics)))]
                frame_pic = pic
            else:
                frame_pic = zoomed(pics[0], t) if "card" not in seg else pics[0]
            fr = bg.copy()
            x = BOX[0] + (bw - frame_pic.width) // 2
            y = BOX[1] + (bh - frame_pic.height) // 2
            fr.paste(frame_pic, (x, y))
            # 淡入淡出（前后各 6 帧）
            fade = min(1.0, (k + 1) / 6, (nframes - k) / 6)
            if fade < 1:
                fr = Image.blend(Image.new("RGB", (W, H), BG), fr, fade)
            ff.stdin.write(fr.tobytes())
        timeline.append(dict(start=round(t0, 2), end=round(t0 + dur, 2), caption=seg["caption"], say=seg["say"]))
        t0 += dur
        if idx == 0:
            bg_preview = bg.copy(); bg_preview.paste(pics[0], (BOX[0], BOX[1])); bg_preview.save(TMP / "cover.png")
    ff.stdin.close(); ff.wait()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent), "-i", str(full_wav),
                    "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest",
                    "-movflags", "+faststart", str(OUT)], check=True)
    (HERE / "视频分镜与字幕.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    # SRT 字幕，便于平台单独上传或再剪辑
    def ts(s):
        h, r = divmod(s, 3600); m, r = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(r):02d},{int(round((r - int(r)) * 1000)):03d}"
    srt = []
    for i, tl in enumerate(timeline, 1):
        srt.append(f"{i}\n{ts(tl['start'])} --> {ts(tl['end'])}\n{tl['caption'].replace('【','').replace('】','')}\n")
    (HERE / "AI画板十日记-竖版.srt").write_text("\n".join(srt), encoding="utf-8")
    print("输出", OUT)

if __name__ == "__main__":
    main()
