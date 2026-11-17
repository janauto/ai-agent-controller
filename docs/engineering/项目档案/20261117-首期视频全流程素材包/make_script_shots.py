#!/usr/bin/env python3
"""按飞书《首期修改版》脚本的时间段，整理「00-首期脚本镜头」目录。

- 从素材包已有原件复制本段最常用的几张，方便剪辑直接拿；
- 生成「原方案-圈出握把」底图（在 3D 原型单品正面图上画手绘红圈）；
- 抽风场景候选只用真实失败记录，不合成假界面。
需先运行 prepare_pack.py 与 record_demos.mjs（stills）。
用法：python3 make_script_shots.py [素材包目录]
"""
from __future__ import annotations

import csv
import math
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HOME = Path.home()
PACK = Path(sys.argv[1]) if len(sys.argv) > 1 else HOME / "CodexLocal/AI控制器-全流程素材包-20261117"
S = PACK / "00-首期脚本镜头"
rows = list(csv.DictReader(open(PACK / "素材清单-原件.csv", encoding="utf-8-sig")))
by_ref = {r["素材库编号"]: r for r in rows if r["素材库编号"]}
by_title = {r["标题"]: r for r in rows}


def cp(row: dict, dest_dir: Path, name: str) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    src = PACK / row["包内文件"]
    shutil.copy2(src, dest_dir / f"{name}{src.suffix}")


# 01 开场 0–3s：产品图（两版外观都备着，等拍板）
d = S / "01-开场0-3s"
cp(by_ref["A073"], d, "备选-智慧呆毛拇指弧-认可外观（AI概念图）")
cp(by_ref["A078"], d, "备选-智慧呆毛-真实CAD预览")
cp(by_title["背键版C·同模型六视图（飞书文档配图原件）"], d, "C背键版-六视图（飞书文档同图·原件1800宽）")

# 02 改一点亿点 3–17s
d = S / "02-改一点亿点3-17s"
d.mkdir(parents=True, exist_ok=True)
front = Image.open(S / "01-开场0-3s/C背键版-3D原型单品-正面.png").convert("RGB")
front.save(d / "3-8s-原方案-正面（干净底图）.png")
ring = front.copy()
dr = ImageDraw.Draw(ring)
cx, cy, rx, ry = 735, 640, 235, 335
pts = []
for i in range(0, 241):
    t = -math.pi / 2 + i / 240 * math.pi * 2.12
    wob = 1 + 0.03 * math.sin(i * 0.025 + 0.6)
    pts.append((cx + math.cos(t) * rx * wob + i * 0.12, cy + math.sin(t) * ry * wob - i * 0.08))
dr.line(pts, fill=(226, 72, 61), width=11, joint="curve")
ring.save(d / "3-8s-原方案-圈出握把.png")
cp(by_title["被退回的生成图·握把错位"], d, "8-12s-真实AI生成图-多出一只手（被退回的首批ID01）")

# 03 产品设想 17–25s
cp(by_title["交互海报·一次修改六个动作（飞书文档配图原件）"], S / "03-产品设想17-25s", "交互海报-一次修改六个动作（飞书文档同图·原件4K）")

# 05 同事实测 50–80s：抽风场景候选（全是真实失败记录）
d = S / "05-同事实测50-80s/抽风场景候选（真实失败记录）"
cp(by_ref["A084"], d, "候选1-PCB自动分割后对象失效")
cp(by_ref["A088"], d, "候选2-电源改版后出现孤立地岛")
cp(by_ref["A092"], d, "候选3-修完重开DRC冒出158个错误")
cp(by_ref["A104"], d, "候选4-既有图文里的失败截图")
cp(by_title["被退回的生成图·握把错位"], d, "候选5-外观生成按键和握把对不上")

print("脚本镜头目录已整理：", S)
