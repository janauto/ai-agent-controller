#!/usr/bin/env python3
"""把一组图片做成 GIF：make_gif.py <输出.gif> <宽> <每帧毫秒> [--hold N] [--caption 文本] 图1 图2 …
用 PIL 自己做，不依赖 ffmpeg 的字幕滤镜（本机没有）。"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT = "/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Medium.otf"  # 本机没有 PingFang.ttc
args = sys.argv[1:]
out, width, ms = args[0], int(args[1]), int(args[2])
rest = args[3:]
hold, caption, crop = 0, None, None
while rest and rest[0].startswith("--"):
    k = rest.pop(0)
    if k == "--hold": hold = int(rest.pop(0))
    elif k == "--caption": caption = rest.pop(0)
    elif k == "--crop": crop = tuple(int(v) for v in rest.pop(0).split(","))
frames = []
for f in rest:
    im = Image.open(f).convert("RGB")
    if crop: im = im.crop(crop)
    h = round(im.height * width / im.width)
    im = im.resize((width, h), Image.LANCZOS)
    if caption:
        d = ImageDraw.Draw(im, "RGBA")
        font = ImageFont.truetype(FONT, max(14, width // 44))
        tw = d.textlength(caption, font=font)
        pad = font.size // 2
        d.rectangle([0, h - font.size - 2 * pad, tw + 3 * pad, h], fill=(20, 22, 26, 200))
        d.text((pad * 1.5, h - font.size - pad * 1.2), caption, font=font, fill=(255, 255, 255, 255))
    frames.append(im)
frames += [frames[-1]] * hold
pal = [f.quantize(colors=160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
pal[0].save(out, save_all=True, append_images=pal[1:], duration=ms, loop=0, optimize=True)
print(out, len(frames), "帧", round(Path(out).stat().st_size / 1e6, 2), "MB")
