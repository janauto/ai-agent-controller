#!/usr/bin/env python3
"""把登记过的阶段截图做成带说明文字的幻灯动图。阶段截图，非连续录屏。
用法：slideshow_gif.py <输出.gif> <每张秒数> <帧号,帧号,…>   （帧号取自 frames.json）"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
HERE = Path(__file__).parent
FONT = "/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Medium.otf"
out, secs, ids = sys.argv[1], float(sys.argv[2]), [int(v) for v in sys.argv[3].split(",")]
frames = {f["n"]: f for f in json.load(open(HERE / "frames.json"))}
W, H, BAR = 960, 600, 76
font, small = ImageFont.truetype(FONT, 21), ImageFont.truetype(FONT, 15)
ims = []
for k, n in enumerate(ids):
    f = frames[n]
    src = Image.open(HERE / "frames" / f["file"]).convert("RGB")
    r = min(W / src.width, (H - BAR) / src.height)
    src = src.resize((round(src.width * r), round(src.height * r)), Image.LANCZOS)
    im = Image.new("RGB", (W, H), (22, 23, 26))
    im.paste(src, ((W - src.width) // 2, (H - BAR - src.height) // 2))
    d = ImageDraw.Draw(im)
    d.rectangle([0, H - BAR, W, H], fill=(239, 238, 233))
    text, lines, cur = f["caption"], [], ""
    for ch in text:                                  # 按宽度折行
        if d.textlength(cur + ch, font=font) > W - 150:
            lines.append(cur); cur = ch
        else:
            cur += ch
    lines.append(cur)
    for i, ln in enumerate(lines[:2]):
        d.text((18, H - BAR + 10 + i * 28), ln, font=font, fill=(28, 30, 34))
    d.text((W - 118, H - 26), f"{k + 1}/{len(ids)} · 阶段截图", font=small, fill=(110, 110, 104))
    ims.append(im.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE))
ims[0].save(out, save_all=True, append_images=ims[1:], duration=int(secs * 1000), loop=0, optimize=True)
print(out, len(ims), "张", round(Path(out).stat().st_size / 1e6, 2), "MB")
