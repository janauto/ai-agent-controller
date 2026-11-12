#!/usr/bin/env python3
"""把过程截图、三维渲染帧和文字卡片合成一段 1920×1080 的无声视频。

用法：build_video.py <分镜.json> <输出.mp4> [--frames-only]
分镜是一个场景列表，每个场景一种类型：
  card   {title, lines[], seconds, tone?}            文字卡片
  image  {file, caption, seconds, zoom?, focus?}     单张截图，缓慢推近（focus 为画面内 0–1 的关注点）
  seq    {files[], caption, fps, hold?}              连续帧（三维动画、布线过程）
本机 ffmpeg 没有字幕滤镜，所以文字全部用 PIL 画进画面。截图是阶段截图，不是连续录屏。
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
FONT_DIR = Path(os.path.expanduser("~/Library/Fonts"))
def font(size, weight="Medium"):
    for cand in (FONT_DIR / f"NotoSansCJKsc-{weight}.otf", Path("/System/Library/Fonts/Hiragino Sans GB.ttc"), Path("/System/Library/Fonts/STHeiti Medium.ttc")):
        if cand.exists():
            return ImageFont.truetype(str(cand), size)
    raise SystemExit("找不到中文字体")

INK, PAPER, MUTED, ACCENT, DARK = (28, 30, 34), (239, 238, 233), (110, 110, 104), (226, 104, 38), (22, 23, 26)


def fit(im, box_w, box_h, cover=False):
    r = (max if cover else min)(box_w / im.width, box_h / im.height)
    return im.resize((max(1, round(im.width * r)), max(1, round(im.height * r))), Image.LANCZOS)


def caption_bar(frame, text, sub=None):
    if not text:
        return frame
    d = ImageDraw.Draw(frame, "RGBA")
    f1, f2 = font(40, "Bold"), font(26, "Regular")
    bar_h = 112 if sub else 86
    d.rectangle([0, H - bar_h, W, H], fill=(18, 19, 22, 232))
    d.rectangle([0, H - bar_h, 10, H], fill=ACCENT + (255,))
    d.text((44, H - bar_h + 18), text, font=f1, fill=(255, 255, 255, 255))
    if sub:
        d.text((46, H - bar_h + 70), sub, font=f2, fill=(200, 200, 196, 255))
    return frame


def wrap(d, text, f, max_w):
    out, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=f) > max_w and cur:
            out.append(cur); cur = ch
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def card(sc):
    dark = sc.get("tone") == "dark"
    im = Image.new("RGB", (W, H), DARK if dark else PAPER)
    d = ImageDraw.Draw(im)
    fg, mu = ((245, 244, 240), (165, 165, 160)) if dark else (INK, MUTED)
    y = 250 if len(sc.get("lines", [])) > 3 else 330
    if sc.get("kicker"):
        d.text((160, y - 78), sc["kicker"], font=font(30, "Bold"), fill=ACCENT)
    ft = font(sc.get("size", 84), "Black")
    for ln in wrap(d, sc["title"], ft, W - 320):
        d.text((160, y), ln, font=ft, fill=fg); y += int(ft.size * 1.22)
    y += 34
    d.rectangle([160, y, 300, y + 8], fill=ACCENT); y += 56
    fl = font(40, "Regular")
    for ln in sc.get("lines", []):
        for part in wrap(d, ln, fl, W - 320):
            d.text((160, y), part, font=fl, fill=mu if ln.startswith("　") else fg); y += 62
    if sc.get("foot"):
        d.text((160, H - 110), sc["foot"], font=font(26, "Regular"), fill=mu)
    return [im] * round(sc["seconds"] * FPS)


def image(sc, base):
    src = Image.open(base / sc["file"]).convert("RGB")
    n = round(sc["seconds"] * FPS)
    z0, z1 = 1.0, sc.get("zoom", 1.08)
    fx, fy = sc.get("focus", [0.5, 0.5])
    canvas_h = H - (112 if sc.get("sub") else 86)
    big = fit(src, W * z1, canvas_h * z1, cover=True)       # 按最大放大倍数准备底图，避免推近时发虚
    ar = W / canvas_h
    frames = []
    for i in range(n):
        t = i / max(1, n - 1); t = t * t * (3 - 2 * t)
        z = z0 + (z1 - z0) * t
        vh = min(big.height, big.height / z, big.width / z / ar); vw = vh * ar
        cx = 0.5 * big.width + (fx - 0.5) * big.width * t; cy = 0.5 * big.height + (fy - 0.5) * big.height * t
        x0 = min(max(0, cx - vw / 2), big.width - vw); y0 = min(max(0, cy - vh / 2), big.height - vh)
        crop = big.crop((round(x0), round(y0), round(x0 + vw), round(y0 + vh))).resize((W, canvas_h), Image.BILINEAR)
        fr = Image.new("RGB", (W, H), DARK); fr.paste(crop, (0, 0))
        frames.append(caption_bar(fr, sc.get("caption"), sc.get("sub")))
    return frames


def seq(sc, base):
    rep = max(1, round(FPS / sc.get("fps", 15)))
    canvas_h = H - (112 if sc.get("sub") else 86)
    frames = []
    files = sc["files"]
    for f in files:
        src = Image.open(base / f).convert("RGB")
        bg = Image.new("RGB", (W, H), sc.get("bg") and tuple(sc["bg"]) or src.getpixel((4, 4)))
        im = fit(src, W, canvas_h, cover=sc.get("cover", True))
        bg.paste(im, ((W - im.width) // 2, (canvas_h - im.height) // 2))
        fr = caption_bar(bg, sc.get("caption"), sc.get("sub"))
        frames += [fr] * rep
    frames += [frames[-1]] * round(sc.get("hold", 0.8) * FPS)
    return frames


def build(story_path, out_path, frames_only=False):
    story = json.load(open(story_path))
    base = Path(story_path).parent
    tmp = Path(tempfile.mkdtemp(prefix="aipen-video-"))
    n = 0
    timeline = []
    for sc in story["scenes"]:
        fr = {"card": card, "image": lambda s: image(s, base), "seq": lambda s: seq(s, base)}[sc["type"]](sc)
        timeline.append({"t": round(n / FPS, 2), "type": sc["type"], "text": sc.get("title") or sc.get("caption"), "seconds": round(len(fr) / FPS, 2)})
        last = None
        for im in fr:
            p = tmp / f"{n:06d}.jpg"
            if im is last:
                shutil.copy(tmp / f"{n - 1:06d}.jpg", p)
            else:
                im.save(p, quality=92)
            last = im; n += 1
    print(f"{n} 帧，{n / FPS:.1f} 秒")
    Path(out_path).with_suffix(".timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1))
    if not frames_only:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(tmp / "%06d.jpg"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", out_path], check=True)
        print(out_path, round(Path(out_path).stat().st_size / 1e6, 1), "MB")
    shutil.rmtree(tmp)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], "--frames-only" in sys.argv)
