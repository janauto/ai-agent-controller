#!/usr/bin/env python3
"""扫描素材包，生成「素材总清单.csv」和离线总览页「打开素材总览.html」。

原件信息取自 prepare_pack.py 写的「素材清单-原件.csv」；本次合成/录制/整理的文件按文件名规则补说明。
用法：python3 build_index.py [素材包目录]
"""
from __future__ import annotations

import csv
import hashlib
import html
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

from PIL import Image

HOME = Path.home()
PACK = Path(sys.argv[1]) if len(sys.argv) > 1 else HOME / "CodexLocal/AI控制器-全流程素材包-20261117"
IMG = {".png", ".jpg", ".jpeg", ".webp"}
VID = {".mp4", ".mov"}

STAGE_INFO = {
    "00-首期脚本镜头": ("按飞书《首期修改版》脚本时间段整理", "开场产品图、3–17s 圈握把底图与示意录屏、交互海报、全流程快闪、抽风场景候选、拍摄准备清单。每段只放最常用的，其余在 01–10 里。"),
    "01-起点·手绘草图": ("2026-09 初", "一张手绘：拇指管键盘区、食指管扳机、无名指管侧键。这是交给 AI 的第一份输入。"),
    "02-AI首次生成外观": ("2026-09-08", "先生成 6 种桌面停放方式，选中「偏心斜立座」；再一次生成 30 个外观概念，挑出 ID-01 出六视图和握持交互。其中一张因握把与按键错位被退回。"),
    "03-外观迭代与CMF": ("2026-11-03 — 11-05", "15 轮外观过程（四方案→低位按键→柔和贴掌→连续头部）、V16 系列 20 款、按真实 PCB 板框重出的 ID07 六视图；CMF 试过石墨细磨砂、铝合金胶囊键，最后认可白灰拇指弧。"),
    "04-交互原型与硬件选型": ("2026-09 — 11-06", "网页交互原型（像鼠标一样用：圈住、按住说话、松开核对、再确认才改）、C 背键版 3D 握持原型、交互海报、灵动岛 POC；主控沿用指定的 ESP32-S3，结构堆叠草案只是占位。"),
    "05-AI画原理图与PCB": ("2026-10-28 — 11-04", "嘉立创EDA 首次 POC → 原理图 → 转 PCB → 自动布线 → 失败（对象失效、孤立地岛）→ Claude 复核、重开 DRC 158 → 修复到 DRC 0；之后 E18–E24 复验、麦克风现货改版、J2 改直焊。"),
    "06-外观定稿与CAD外壳": ("2026-11-05 — 11-16", "白灰拇指弧按真实电路板 3D 做结构：R1 → R2 修形 → 最终试制包（FDM/PLA 试握试装）；11-16 出 E1-A MD-R1 STEP。尚未打印实装。"),
    "07-固件与网页上位机": ("2026-10 — 11-06", "早期 GRIP Capture 上位机 → 网页版实机上位机（WebHID / Web Serial，看四键、调手感、轴向向导、陀螺仪曲线）。固件与上位机链路模拟 24 场景 81 项，修复后 81/81。"),
    "08-联调板局部实测": ("2026-11-06 起", "已有实测记录：USB 4 个 HID + CDC 枚举、BMI270 约 200Hz、遥测约 99Hz；麦克风 POC 16kHz 闭环 5 分钟无溢出。素材库里没有上板实物照片或视频，需要补拍。"),
    "09-附·AI项目管理": ("2026-11-01 — 11-03", "可选：群聊意见自动带图入库、按需找回原件、合流版本看板。和控制器研发并行的 AI 项目管理，留给后续期数。"),
    "10-既有成片参考": ("2026-11-06", "此前做过的「AI 画板十日记」竖版成片，可参考节奏或抽镜头；部分旧口径已被后续实测纠正。"),
}

# 本次合成、录制、整理的文件：文件名关键字 → (类型, 说明, 使用边界)
GEN = [
    ("全流程一条龙-快闪", "合成快闪", "手绘→AI 外观→交互→原理图→失败→DRC 0→外观定稿→CAD→POC→联调板，15 张原件 14 秒，对应 25–50s。", "原件逐张拼接，每帧右下角标类型；非连续录屏。"),
    ("快闪", "合成快闪", "本阶段原件按顺序快闪（MP4 1920×1080 与 GIF 960 宽）。", "原件逐张拼接，每帧右下角标类型；非连续录屏。"),
    ("ESP32-S3硬件选型页", "页面录屏", "ESP32-S3 硬件选型工作台从头到尾慢速滚动：交互链路、选型清单、接口余量、续航假设、待验证项。对应 25–50s「ESP32-S3 元器件选型」。", "设计阶段的选型页面；价格与库存是当时查询的结果，不是现价。"),
    ("选型-", "页面截图", "ESP32-S3 硬件选型工作台的分节截图。", "设计阶段的选型页面；价格与库存是当时查询的结果，不是现价。"),
    ("交互原型-圈选说话确认-自动演示", "原型录屏", "V0.3 鼠标+语音原型「跟着体验一遍」：滚动、两次圈选、关系箭头、按住说话，停在确认发送前。对应 17–25s。", "网页原型自动演示；AI 结果为本地示例，未接实物与真实 AI。"),
    ("3D握持原型-交互演示一遍", "原型录屏", "C 背键版 3D 握持原型「演示一遍」：选择、圈画、语音、居中。", "概念模型与模拟大屏；非人机实测。"),
    ("3D握持原型-产品自动旋转", "原型录屏", "C 背键版 3D 原型自动旋转（默认结构透视视图）。", "概念模型，内部件是占位，非制造 CAD。"),
    ("灵动岛POC-完整演示", "原型录屏", "智慧呆毛住在刘海灵动岛里：创作、AI 协助、办公五个场景完整演示。", "网页 POC；AI 结果为本地示例，未调用模型、未接样机。"),
    ("网页上位机-虚拟手柄模拟数据", "原型录屏", "网页版实机上位机接「虚拟手柄」：状态、四键、陀螺仪曲线。", "数据是模拟的，不代表实物。"),
    ("输入框越写越长-示意录屏", "示意录屏（本次自制）", "通用「AI 改图」示意界面：圈住握把，输入框里的解释越写越长。对应 12–17s。", "为剧情自制的示意界面，不仿任何真实产品；非真实使用记录。"),
    ("3D原型结构透视", "原型截图", "C 背键版 3D 原型的结构透视：主板、电池、按键、绑带占位。", "CONCEPT ONLY，非制造 CAD。"),
    ("3D原型单品", "原型截图", "C 背键版 3D 原型单品高清图（无标注），给开场、数字人手持合成用。", "概念模型渲染；外观已被智慧呆毛拇指弧取代，用前确认版本。"),
    ("原方案-圈出握把", "剧情底图（本次制作）", "在 C 背键版正面图上手绘红圈圈出握把。对应 3–8s。", "概念模型渲染 + 后加红圈。"),
    ("原方案-正面", "剧情底图", "C 背键版正面干净底图，给改图工具做参考图。", "概念模型渲染。"),
    ("真实AI生成图-多出一只手", "真实AI生成图", "2026-09-08 首批外观生成里被退回的一张，右上角小图真的带了一只握着产品的手。对应 8–12s。", "真实被退回的 AI 生成图（握把与按键错位）。"),
    ("候选", "真实失败截图", "65–80s「几个抽风场景」候选，全部来自项目真实失败记录。", "阶段截图，非连续录屏。"),
    ("备选-智慧呆毛", "外观备选", "当前主线外观「智慧呆毛·拇指弧」，与飞书文档里的 C 背键版不同，二选一统一全片。", "认可图是 AI 概念图；CAD 预览来自真实几何，未打印实装。"),
    ("C背键版-六视图", "概念渲染", "飞书文档开场配图的原件（1800×1200）。", "概念模型；已被拇指弧取代。"),
    ("交互海报-一次修改六个动作", "交互示意", "飞书文档 17–25s 后配图的原件（3840×2160）。", "概念演示，未接真实 AI 工具。"),
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def media_info(p: Path) -> str:
    ext = p.suffix.lower()
    try:
        if ext in IMG or ext == ".gif":
            with Image.open(p) as im:
                n = getattr(im, "n_frames", 1)
                return f"{im.width}×{im.height}" + (f" · {n} 帧" if n > 1 else "")
        if ext in VID:
            out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                  "stream=width,height:format=duration", "-of", "json", str(p)],
                                 capture_output=True, text=True, check=True).stdout
            j = json.loads(out)
            s = j["streams"][0]
            return f"{s['width']}×{s['height']} · {float(j['format']['duration']):.1f} 秒"
    except Exception as e:  # noqa: BLE001
        return f"读取失败：{e}"
    return ""


originals = {r["包内文件"]: r for r in csv.DictReader(open(PACK / "素材清单-原件.csv", encoding="utf-8-sig"))}
files = sorted(p for p in PACK.rglob("*") if p.is_file() and not any(x.startswith(".") for x in p.relative_to(PACK).parts)
               and p.name not in {"打开素材总览.html", "素材总清单.csv", "素材清单-原件.csv"} and p.suffix.lower() != ".ds_store")

rows = []
for p in files:
    rel = str(p.relative_to(PACK))
    parts = p.relative_to(PACK).parts
    top = parts[0] if len(parts) > 1 else "（根目录）"
    sub = "/".join(p.relative_to(PACK).parts[1:-1])
    o = originals.get(rel)
    if o:
        kind, cap, bound, src, date, script = o["类型"], o["说明"], o["使用边界"], o["原件路径"], o["日期"], o["对应脚本段"]
        title = o["标题"]
    else:
        kind, cap, bound = "文档", "", ""
        for key, k, c, b in GEN:
            if key in p.stem:
                kind, cap, bound = k, c, b
                break
        if p.suffix.lower() == ".md":
            kind, cap, bound = "文档", "说明文档。", ""
        src, date, script, title = "本次生成/整理（见任务归档脚本）", "2026-11-17", "", p.stem
    rows.append(dict(阶段=top, 子目录=sub, 标题=title, 类型=kind, 规格=media_info(p), 日期=date, 对应脚本段=script,
                     说明=cap, 使用边界=bound, 包内文件=rel, 来源=src, 字节=p.stat().st_size, SHA256=sha256(p)))

with open(PACK / "素材总清单.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

# ---------- HTML ----------
def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def card(r: dict) -> str:
    rel = r["包内文件"]
    url = quote(rel)
    ext = Path(rel).suffix.lower()
    if ext in VID:
        media = f'<video src="{url}" preload="metadata" controls muted playsinline></video>'
    elif ext in IMG or ext == ".gif":
        media = f'<a href="{url}" target="_blank"><img src="{url}" loading="lazy" alt="{esc(r["标题"])}"></a>'
    else:
        media = f'<a class="doc" href="{url}" target="_blank">{esc(Path(rel).suffix[1:].upper())} 文档<br><small>点开查看</small></a>'
    tag_cls = "real" if any(k in r["类型"] for k in ("真实", "实测")) else ("gen" if any(k in r["类型"] for k in ("合成", "录屏", "本次", "示意", "底图", "截图")) else "concept")
    script = f'<span class="script">{esc(r["对应脚本段"])}</span>' if r["对应脚本段"] else ""
    bound = f'<p class="bound">{esc(r["使用边界"])}</p>' if r["使用边界"] else ""
    return (f'<article class="card" data-kind="{tag_cls}"><div class="media">{media}</div><div class="meta">'
            f'<div class="row"><span class="tag {tag_cls}">{esc(r["类型"])}</span><span class="spec">{esc(r["规格"])}</span></div>'
            f'<h4>{esc(r["标题"])}</h4><p>{esc(r["说明"])}</p>{bound}{script}'
            f'<code title="{esc(rel)}">{esc(Path(rel).name)}</code></div></article>')


sections = []
by_stage: dict[str, list[dict]] = {}
for r in rows:
    by_stage.setdefault(r["阶段"], []).append(r)
nav = []
for stage in sorted(k for k in by_stage if k != "（根目录）"):
    when, desc = STAGE_INFO.get(stage, ("", ""))
    groups: dict[str, list[dict]] = {}
    for r in by_stage[stage]:
        groups.setdefault(r["子目录"], []).append(r)
    body = []
    for g in sorted(groups, key=lambda x: (x != "", x)):
        head = f'<h3>{esc(g)}</h3>' if g else ""
        body.append(head + '<div class="grid">' + "".join(card(r) for r in groups[g]) + "</div>")
    n = len(by_stage[stage])
    sid = quote(stage)
    nav.append(f'<a href="#{sid}">{esc(stage)}<b>{n}</b></a>')
    sections.append(f'<section id="{sid}"><header><h2>{esc(stage)}</h2><span class="when">{esc(when)}</span></header>'
                    f'<p class="desc">{esc(desc)}</p>{"".join(body)}</section>')

total_mb = sum(r["字节"] for r in rows) / 1e6
counts = {"图片": 0, "动图": 0, "视频": 0, "文档": 0}
for r in rows:
    e = Path(r["包内文件"]).suffix.lower()
    counts["视频" if e in VID else "动图" if e == ".gif" else "图片" if e in IMG else "文档"] += 1
stats = " · ".join(f"{k} {v}" for k, v in counts.items())

page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI控制器全流程素材包</title>
<style>
:root{{--bg:#F4F3EF;--panel:#FFF;--ink:#1E2320;--muted:#6E736F;--line:#E2E0DA;--real:#1F7A4D;--real-bg:#E6F3EC;--gen:#2F5FA8;--gen-bg:#E8EEF8;--con:#9A5B12;--con-bg:#F7EEDF}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151816;--panel:#1E2220;--ink:#E9ECEA;--muted:#9AA19C;--line:#30352F;--real:#7BD3A5;--real-bg:#1C3328;--gen:#9DB8EA;--gen-bg:#1D2638;--con:#E9B670;--con-bg:#33291A}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "PingFang SC","Hiragino Sans GB","Noto Sans CJK SC",system-ui,sans-serif}}
.top{{padding:40px 24px 8px;max-width:1440px;margin:0 auto}}h1{{font-size:30px;margin:0 0 6px;letter-spacing:.5px}}.sub{{color:var(--muted);margin:0}}
.chain{{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0 6px;padding:0;list-style:none}}.chain li{{background:var(--panel);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:13px}}.chain li+li::before{{content:"→ ";color:var(--muted)}}
.legend{{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;color:var(--muted);margin:10px 0}}
nav{{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}}
nav div{{max-width:1440px;margin:0 auto;padding:10px 24px;display:flex;gap:8px;overflow-x:auto}}nav a{{white-space:nowrap;text-decoration:none;color:var(--ink);font-size:13px;padding:4px 10px;border-radius:8px;border:1px solid var(--line);background:var(--panel)}}nav a b{{font-weight:500;color:var(--muted);margin-left:6px}}
main{{max-width:1440px;margin:0 auto;padding:8px 24px 80px}}section{{margin-top:36px}}section header{{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}}h2{{font-size:22px;margin:0}}.when{{color:var(--muted);font-size:13px}}.desc{{max-width:900px;color:var(--muted);margin:6px 0 10px}}
h3{{font-size:15px;margin:18px 0 8px;color:var(--muted);font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}}
.media{{aspect-ratio:16/10;background:#EDEBE6;display:flex;align-items:center;justify-content:center}}@media (prefers-color-scheme:dark){{.media{{background:#262B28}}}}
.media img,.media video{{width:100%;height:100%;object-fit:contain;display:block}}.media a{{display:block;width:100%;height:100%}}
.doc{{display:flex!important;flex-direction:column;align-items:center;justify-content:center;text-decoration:none;color:var(--ink);font-weight:600}}.doc small{{color:var(--muted);font-weight:400}}
.meta{{padding:10px 12px 12px;display:flex;flex-direction:column;gap:4px}}.row{{display:flex;justify-content:space-between;gap:8px;align-items:center}}
.tag{{font-size:12px;padding:1px 8px;border-radius:6px}}.tag.real{{color:var(--real);background:var(--real-bg)}}.tag.gen{{color:var(--gen);background:var(--gen-bg)}}.tag.concept{{color:var(--con);background:var(--con-bg)}}
.spec{{font-size:12px;color:var(--muted)}}h4{{margin:2px 0 0;font-size:14px;line-height:1.45}}.meta p{{margin:0;font-size:13px;color:var(--muted)}}.meta p.bound{{font-size:12px}}
.script{{font-size:12px;color:var(--gen)}}code{{font-size:11px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
@media (max-width:600px){{.top,main{{padding-left:16px;padding-right:16px}}.grid{{grid-template-columns:1fr}}}}
</style></head><body>
<div class="top"><h1>AI 控制器 · 全流程素材包</h1>
<p class="sub">给《首期修改版》脚本备料 · {stats} · 共 {len(rows)} 个文件 · {total_mb:.0f} MB · 2026-11-17 整理</p>
<ol class="chain"><li>手绘草图</li><li>AI 首次生成外观</li><li>外观迭代与 CMF</li><li>交互原型与硬件选型</li><li>AI 画原理图与 PCB</li><li>外观定稿与 CAD 外壳</li><li>固件与网页上位机</li><li>联调板局部实测</li></ol>
<div class="legend"><span><span class="tag real">真实</span> 项目里真实截图/录屏/生成记录</span><span><span class="tag concept">概念</span> AI 概念图、概念模型、示意图</span><span><span class="tag gen">本次</span> 本次用原件合成、录制或整理</span></div>
<p class="sub"><a href="00-流程说明.md" target="_blank">流程说明与分镜对照（00-流程说明.md）</a> · <a href="素材总清单.csv">素材总清单.csv</a></p>
<p class="sub">点图片看原图，视频可直接播放。每张卡片底部写了使用边界：概念标概念、模拟标模拟、截图标日期。完整字段见「素材总清单.csv」。</p></div>
<nav><div>{"".join(nav)}</div></nav>
<main>{"".join(sections)}</main></body></html>"""
(PACK / "打开素材总览.html").write_text(page, encoding="utf-8")
print(f"总清单 {len(rows)} 项，{total_mb:.1f} MB；{stats}")
