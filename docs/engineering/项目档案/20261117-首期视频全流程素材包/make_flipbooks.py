#!/usr/bin/env python3
"""用素材包里已拷贝的原件合成快闪视频（MP4 1920×1080）和动图（GIF 960 宽）。

只读素材包内文件，输出到各阶段的「合成快闪」子目录。每帧右下角带类型小标（概念图/真实截图等），
方便成片保持「概念标概念、截图标截图」。
用法：python3 make_flipbooks.py [素材包目录]
"""
from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HOME = Path.home()
PACK = Path(sys.argv[1]) if len(sys.argv) > 1 else HOME / "CodexLocal/AI控制器-全流程素材包-20261117"
W, H = 1920, 1080
BG = (242, 241, 238)
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"

rows = list(csv.DictReader(open(PACK / "素材清单-原件.csv", encoding="utf-8-sig")))
by_ref = {r["素材库编号"]: r for r in rows if r["素材库编号"]}
by_title = {r["标题"]: r for r in rows}


def pick(pred) -> list[dict]:
    return [r for r in rows if pred(r)]


def frame(row: dict, tag: str, out: Path) -> None:
    im = Image.open(PACK / row["包内文件"]).convert("RGB")
    pad = 60
    s = min((W - 2 * pad) / im.width, (H - 2 * pad - 30) / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H), BG)
    canvas.paste(im, ((W - im.width) // 2, (H - 30 - im.height) // 2))
    d = ImageDraw.Draw(canvas)
    f = ImageFont.truetype(FONT, 24)
    text = tag or row["类型"]
    tw = d.textlength(text, font=f)
    d.rounded_rectangle((W - tw - 56, H - 58, W - 24, H - 18), radius=10, fill=(255, 255, 255), outline=(200, 198, 192))
    d.text((W - tw - 40, H - 53), text, font=f, fill=(90, 88, 84))
    canvas.save(out, quality=95)


def build(name: str, stage_dir: str, seq: list[tuple[dict, float, str]]) -> None:
    out_dir = PACK / stage_dir / "合成快闪"
    out_dir.mkdir(parents=True, exist_ok=True)
    mp4, gif = out_dir / f"{name}.mp4", out_dir / f"{name}.gif"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        lines = []
        for i, (row, dur, tag) in enumerate(seq):
            p = td / f"{i:03d}.jpg"
            frame(row, tag, p)
            lines += [f"file '{p}'", f"duration {dur}"]
        lines.append(f"file '{td / f'{len(seq) - 1:03d}.jpg'}'")
        (td / "list.txt").write_text("\n".join(lines))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(td / "list.txt"),
                        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "18", "-preset", "slow",
                        "-movflags", "+faststart", str(mp4)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-vf",
                        "fps=10,scale=960:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=sierra2_4a",
                        str(gif)], check=True)
    total = sum(d for _, d, _ in seq)
    print(f"{stage_dir}/合成快闪/{name}  {len(seq)} 帧  {total:.1f}s")


ids30 = pick(lambda r: r["分组"] == "30个概念")
build("AI首批30个外观概念-快闪", "02-AI首次生成外观", [(r, 0.35, "AI 概念图 · 2026-09-08") for r in ids30])

idproc = pick(lambda r: r["分组"] == "ID过程15轮")
build("外观迭代15轮-快闪", "03-外观迭代与CMF", [(r, 0.6, "AI 概念图 · 迭代过程") for r in idproc])
v16 = pick(lambda r: r["分组"] == "V16系列20款")
build("V16系列20款-快闪", "03-外观迭代与CMF", [(r, 0.35, "AI 概念图 · V16 系列") for r in v16])

eda = pick(lambda r: r["分组"] == "EDA阶段截图")
build("AI画原理图与PCB-阶段截图快闪", "05-AI画原理图与PCB",
      [(r, 0.7, "真实截图 · 非连续录屏") for r in eda])

# 全流程一条龙：对应脚本 25–50s「外观方案、代码、PCB电路板、检查……」
chain = [
    (by_ref["A021"], 1.2, "用户手绘 · 起点"),
    (by_title["AI首批30个外观概念·ID07"], 0.5, "AI 概念图"),
    (by_title["AI首批30个外观概念·ID15"], 0.5, "AI 概念图"),
    (by_title["AI首批30个外观概念·ID23"], 0.5, "AI 概念图"),
    (by_ref["A022"], 1.0, "AI 概念图 · ID-01"),
    (by_title["交互海报·一次修改六个动作（飞书文档配图原件）"], 1.4, "交互原型 · 概念演示"),
    (by_ref["A081"], 1.0, "真实截图 · AI 画原理图"),
    (by_ref["A084"], 1.0, "真实截图 · 失败"),
    (by_ref["A092"], 1.0, "真实截图 · 复核 DRC 158"),
    (by_ref["A096"], 1.2, "真实截图 · DRC 0"),
    (by_ref["A042"], 0.7, "AI 概念图 · 外观迭代"),
    (by_ref["A073"], 1.0, "AI 概念图 · 认可外观"),
    (by_ref["A079"], 1.2, "CAD 渲染 · 按真实电路板做外壳"),
    (by_title["灵动岛POC·01-创作-CAD改模-应用后"], 1.0, "网页 POC · 未接样机"),
    (by_title["E24联调板·手工焊接分区图"], 1.0, "工程示意 · 联调板"),
]
build("全流程一条龙-快闪", "00-首期脚本镜头/04-全流程25-50s", chain)
