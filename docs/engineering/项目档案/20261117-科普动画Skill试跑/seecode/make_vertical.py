"""把 SeeCode 导出的流程框视频排成 1080×1920 竖版：上方大标题，中间放大流程，底部小字标注。

用法：python3 -I make_vertical.py <diagram.mp4> <out.mp4>
依赖：Pillow、ffmpeg。本机 ffmpeg 没有 drawtext，所以标题先用 Pillow 画成底图。
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BG = (246, 244, 240)
INK = (24, 28, 36)
MUTED = (96, 104, 116)
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"

TITLE = "圈一下，说一句，AI 就改"
SUB = "你点确认之前，什么都不会改"
FOOT = "交互设想 · 网页原型演示"

# 源视频 1920×1452，流程框所在的竖条
CROP = (700, 0, 520, 1452)  # x, y, w, h
DIAGRAM_TOP = 360
DIAGRAM_H = 1400


def card(path: Path) -> None:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    bold = ImageFont.truetype(FONT, 78, index=2)  # 索引 2 = W6 粗体
    regular = ImageFont.truetype(FONT, 44, index=0)
    small = ImageFont.truetype(FONT, 32, index=0)
    for text, font, color, y in ((TITLE, bold, INK, 150), (SUB, regular, MUTED, 258), (FOOT, small, MUTED, 1820)):
        w = d.textlength(text, font=font)
        d.text(((W - w) / 2, y), text, font=font, fill=color)
    img.save(path)


def main() -> None:
    src, out = sys.argv[1], sys.argv[2]
    with tempfile.TemporaryDirectory() as tmp:
        bg = Path(tmp) / "card.png"
        card(bg)
        x, y, w, h = CROP
        vf = (
            f"[1:v]crop={w}:{h}:{x}:{y},scale=-2:{DIAGRAM_H}:flags=lanczos[d];"
            f"[0:v][d]overlay=(W-w)/2:{DIAGRAM_TOP}:shortest=1,format=yuv420p"
        )
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", str(bg), "-i", src,
             "-filter_complex", vf, "-c:v", "libx264", "-crf", "18", "-preset", "slow",
             "-r", "30", "-movflags", "+faststart", out],
            check=True,
        )


if __name__ == "__main__":
    main()
