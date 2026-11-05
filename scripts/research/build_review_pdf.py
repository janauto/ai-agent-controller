#!/usr/bin/env python3
"""Build the five-page ID review. Final source images are mandatory."""
from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "output/pdf/AI键盘-ID01-设计评估.pdf"
W, H = landscape(A3)
M = 44
INK = colors.HexColor("#182F31")
MUTED = colors.HexColor("#637170")
TEAL = colors.HexColor("#226D69")
LINE = colors.HexColor("#D6E0DC")
BG = colors.HexColor("#F4F5F1")
PALE = colors.HexColor("#E4EEEA")
WHITE = colors.white

# Set against the final design brief before export; all values are concept targets.
DIMENSIONS: list[tuple[str, str]] = [
    ("包络尺寸（高 × 宽 × 深，不含外张掌带）", "116 × 52 × 46 mm"),
    ("握柄腰部截面", "约 36 × 34 mm"),
    ("双键中心距 / 斜排角（相对俯视横轴）", "约 23 mm / 35°"),
    ("近端 L / 远端 R 键帽", "24 × 19 / 20 × 17 mm"),
    ("无名指绘图键", "约 26 × 12 mm"),
    ("整机重量目标（含电池，不含掌带）", "100-120 g"),
]

CONTROLLERS = [
    ("01", "Meta Quest Touch Plus / Pro", "拇指台与手指分工",
     "独立拇指承托、表面按钮、食指扳机与侧面握键；Pro 另提供压力感知。",
     "采用拇指岛和扳机分层；留固定休息面。VR 握键位置不能直接当作无名指键。",
     "https://developers.meta.com/horizon/documentation/native/pc/native-touch-plus-controllers/"),
    ("02", "Sony PS VR2 Sense", "掌心包覆与活动空间",
     "握键、扳机分别布置；Sony 说明设计经过不同手尺寸用户测试。",
     "借鉴虎口宽浅过渡和掌心曲面；不复制追踪环，也不增加长按语音的阻力。",
     "https://blog.playstation.com/2021/03/18/next-gen-vr-on-ps5-the-new-controller/"),
    ("03", "HTC VIVE XR Series", "固定承托与功能分区",
     "官方结构图区分 Thumb rest、Trigger、Grip button、USB-C 和挂绳。",
     "按钮用不同曲率形成盲辨；侧键周围保留承力护肩，避免握紧即触发圈画。",
     "https://business.vive.com/us/support/vive-xr/category_howto/about-the-controllers.html"),
    ("04", "Logitech MX Ink", "按住圈画与触觉确认",
     "29 g 的 MR 笔具压力主键和笔尖；中键支持空中绘画，并有触觉反馈。",
     "借鉴按住、移动、松开的语义；笔式握法和依赖头显的追踪精度不可直接迁移。",
     "https://www.logitech.com/en-us/products/vr/mx-ink-mr-stylus.html"),
    ("05", "Nintendo Joy-Con", "紧凑体积与低手部负载",
     "初代机身 102 × 35.9 × 28.4 mm，约 49 / 52.1 g；内置陀螺仪与振动。",
     "控制部件数量，底部预留挂绳；不照搬薄直板和密集键簇，增加掌心贴合。",
     "https://www.nintendo.com/ph/hardware/switch/modal/specs/joy-con.html?width=960"),
    ("06", "Logitech Spotlight", "大屏站立指示",
     "数字指示可用于投影、电视与多屏；支持高亮、放大和自定义按钮/手势。",
     "借鉴少键、办公工具感与屏幕反馈；翻页器的长条轮廓不适配三指分工。",
     "https://www.logitech.com/en-us/shop/p/spotlight-presentation-remote"),
]

ERGONOMICS = [
    ("07", "Logitech Lift", "小手可达性与拇指休息",
     "面向小至中等手型；采用 57° 垂直姿态、软胶握区与拇指托。",
     "上部控制面收窄，掌心圆润承托；57° 为桌面鼠标角度，不是本手柄定值。",
     "https://news.logitech.com/press-releases/news-details/2022/Meet-Lift-Logitechs-New-Vertical-Ergonomic-Mouse/default.aspx"),
    ("08", "Logitech MX Vertical", "掌心体积与自然腕姿",
     "面向中至大手型；握手姿态、拇指托与带纹理橡胶握面。",
     "用大小手对照确定掌心鼓包和周长；厂商对鼠标的减负荷数字不能移植。",
     "https://www.logitech.com/en-us/shop/p/mx-vertical-ergonomic-mouse"),
    ("09", "Kinesis Advantage360", "控制区服从手指轨迹",
     "分体可旋转、三档倾斜，采用掌托、凹面键区与独立拇指键。",
     "把支撑与指尖操作分开；悬空手柄须另解决重量和抓握，不复制键盘体量。",
     "https://kinesis-ergo.com/keyboards/advantage360/"),
    ("10", "ZSA Moonlander", "拇指模块与手型适配",
     "拇指模块可上下转动；官方建议小手收近、大手展开，并提供比例打印稿。",
     "两键沿自然扫动弧线斜排；采用可调键位白模，不能仅凭斜排认定舒适。",
     "https://www.zsa.io/moonlander"),
    ("11", "TapXR", "低视觉负担的穿戴输入",
     "腕戴设备，利用手指触面组合输入；有 AirMouse 模式。",
     "借鉴轻量与可盲操作表达；触面文字输入不能证明完全悬空的打字性能。",
     "https://www.tapwithus.com/how-tapxr-works/"),
    ("12", "Valve Index Controllers", "松手支承与可调掌带",
     "掌带具多处调节，手掌张开仍可保留设备；包括扳机、拇指区和握力输入。",
     "采用可拆手背带，避开按键与关节；绑带不能消除悬空疲劳，仍需配重验证。",
     "https://www.valvesoftware.com/en/index/controllers"),
]


def register_fonts():
    pdfmetrics.registerFont(TTFont("CJK", "/System/Library/Fonts/STHeiti Light.ttc", subfontIndex=1))
    pdfmetrics.registerFont(TTFont("CJK-Bold", "/System/Library/Fonts/STHeiti Medium.ttc", subfontIndex=1))
    pdfmetrics.registerFontFamily("CJK", normal="CJK", bold="CJK-Bold")


def text(c, s, x, y, size=14, color=INK, bold=False):
    c.setFont("CJK-Bold" if bold else "CJK", size)
    c.setFillColor(color)
    c.drawString(x, y, s)


def para(c, s, x, top, width, size=14, leading=None, color=INK, bold=False, max_height=None):
    style = ParagraphStyle("p", fontName="CJK-Bold" if bold else "CJK",
                           fontSize=size, leading=leading or size * 1.45,
                           textColor=color, wordWrap="CJK", splitLongWords=True,
                           spaceBefore=0, spaceAfter=0)
    p = Paragraph(s, style)
    _, h = p.wrap(width, H)
    if max_height is not None and h > max_height:
        raise ValueError(f"Text overflow ({h:.1f} > {max_height:.1f}): {s[:80]}")
    p.drawOn(c, x, top - h)
    return h


def header(c, number, title, subtitle):
    c.setFillColor(BG)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(TEAL)
    c.rect(M, H - 48, 30, 4, stroke=0, fill=1)
    text(c, "AI KEY / ID-01", M + 43, H - 49, 12, TEAL, True)
    text(c, title, M, H - 90, 28, INK, True)
    text(c, subtitle, M, H - 117, 12, MUTED)
    c.setStrokeColor(LINE)
    c.setLineWidth(.7)
    c.line(M, 43, W - M, 43)
    text(c, "外观概念评估  |  右手首版  |  2026.09.08", M, 25, 10, MUTED)
    c.setFont("CJK", 10)
    c.drawRightString(W - M, 25, f"{number:02d} / 05")


def image_fit(c, path, x, y, w, h):
    with Image.open(path) as im:
        iw, ih = im.size
    scale = min(w / iw, h / ih)
    rw, rh = iw * scale, ih * scale
    c.drawImage(str(path), x + (w - rw) / 2, y + (h - rh) / 2,
                width=rw, height=rh, preserveAspectRatio=True, mask="auto")


def image_page(c, n, title, subtitle, path, caption):
    header(c, n, title, subtitle)
    c.setFillColor(WHITE)
    c.roundRect(M, 89, W - 2 * M, H - 227, 10, stroke=0, fill=1)
    image_fit(c, path, M + 4, 93, W - 2 * M - 8, H - 235)
    para(c, escape(caption), M, 75, W - 2 * M, 10.5, 14.5, MUTED, max_height=28)
    c.showPage()


def section(c, title, x, top, w):
    text(c, title, x, top, 18, INK, True)
    c.setStrokeColor(TEAL)
    c.setLineWidth(2)
    c.line(x, top - 13, x + 28, top - 13)
    return top - 35


def numbered_item(c, n, title, body, x, top, w, body_size=13.5):
    c.setFillColor(PALE)
    c.circle(x + 13, top - 10, 13, stroke=0, fill=1)
    text(c, n, x + 5.5, top - 14, 10.5, TEAL, True)
    h = para(c, escape(title), x + 39, top, w - 39, 15.5, 21, INK, True)
    bh = para(c, escape(body), x + 39, top - h - 7, w - 39, body_size, 20, MUTED)
    return top - h - bh - 29


def specification_page(c):
    header(c, 3, "交互、尺寸与评估重点", "用户交互保持原意；尺寸与手感均为待样机确认的概念目标。")
    gap = 28
    col = (W - 2 * M - 2 * gap) / 3
    xs = [M, M + col + gap, M + 2 * (col + gap)]
    y = section(c, "01  手指交互", xs[0], H - 162, col)
    interactions = [
        ("A", "拇指近端：鼠标左键", "略大、浅凹，位于自然落指位置；与远端键斜向错位。"),
        ("B", "拇指远端：鼠标右键", "位于握持者视角的左前方；用轮廓或纹理区别，避免跨按。"),
        ("C", "食指扳机：语音 / 居中", "按住语音输入，松开结束；双击光标居中。复用同一实体键。"),
        ("D", "无名指侧键：按住圈画", "右手款左前侧内缘；长按开启绘图，移动描圈，松开停止。中指留固定承托。"),
    ]
    for args in interactions:
        y = numbered_item(c, *args, xs[0], y, col)
    if y < 97:
        raise ValueError("Interaction column overflow")

    y = section(c, "02  概念设定", xs[1], H - 162, col)
    for label, value in DIMENSIONS:
        text(c, label, xs[1], y, 12.5, MUTED)
        h = para(c, escape(value), xs[1], y - 12, col, 16, 23, INK, True)
        y -= h + 40
    y -= 3
    para(c, "尺寸用于讨论体量与布局；不是加工尺寸。重心、扳机行程和按压力需结合内部堆叠与握持白模校准。", xs[1], y, col, 12.5, 19, MUTED)

    y = section(c, "03  优先验证", xs[2], H - 162, col)
    checks = [
        ("1", "无名指误触与偏移", "优先验证 10 / 30 秒圈画；拿起、紧握、按扳机时不误开绘图。"),
        ("2", "远端键可达与盲辨", "小手够右键时不抬掌、不换握、不折腕；记录错键与跨按。"),
        ("3", "长按与双击的区分", "语音保持轻松，双击可辨；一并评估按钮触发与光标抖动。"),
        ("4", "持续站立与掌带支承", "测试重心、汗手稳定、短暂松手与重新落指；记录疲劳和换握。"),
    ]
    for args in checks:
        y = numbered_item(c, *args, xs[2], y, col, 13)
    if y < 97:
        raise ValueError("Validation column overflow")
    c.setFillColor(PALE)
    c.roundRect(M, 62, W - 2 * M, 33, 7, stroke=0, fill=1)
    text(c, "当前阶段：AI 工业设计外观表达。尚未完成工程 CAD、内部结构、声学、握持疲劳或光标精度验证。", M + 16, 74, 11.5, TEAL)
    c.showPage()


def reference_card(c, item, x, top, w, h):
    n, name, lens, fact, inference, url = item
    c.setFillColor(WHITE)
    c.roundRect(x, top - h, w, h, 9, stroke=0, fill=1)
    text(c, n, x + 18, top - 29, 12, TEAL, True)
    text(c, name, x + 48, top - 30, 17, INK, True)
    text(c, lens, x + 18, top - 55, 12, TEAL)
    fy = top - 70
    fh = para(c, "<b>事实</b>  " + escape(fact), x + 18, fy, w - 36, 13, 18.5, MUTED, max_height=39)
    iy = fy - fh - 8
    ih = para(c, "<b>转化</b>  " + escape(inference), x + 18, iy, w - 36, 13, 18.5, INK, max_height=58)
    if iy - ih < top - h + 29:
        raise ValueError(f"Reference card overflow: {name}")
    label = "官方资料  >"
    text(c, label, x + 18, top - h + 14, 11, TEAL, True)
    c.linkURL(url, (x + 16, top - h + 10, x + 105, top - h + 28), relative=0, thickness=0)


def reference_page(c, n, title, subtitle, items, note):
    header(c, n, title, subtitle)
    gapx, gapy = 23, 17
    cw = (W - 2 * M - gapx) / 2
    ch = 201
    top = H - 143
    for i, item in enumerate(items):
        reference_card(c, item, M + (i % 2) * (cw + gapx), top - (i // 2) * (ch + gapy), cw, ch)
    para(c, escape(note), M, 58, W - 2 * M, 9, 12, MUTED, max_height=12)
    c.showPage()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--six-view", type=Path, required=True)
    ap.add_argument("--grip-view", type=Path, required=True)
    ap.add_argument("--brief", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=OUT)
    args = ap.parse_args()
    for p in (args.six_view, args.grip_view, args.brief, BASE / "archive/20260908-id01-research/research-controllers.md", BASE / "archive/20260908-id01-research/research-ergonomics.md"):
        if not p.is_file():
            raise FileNotFoundError(p)
    if not DIMENSIONS:
        raise ValueError("Final concept dimensions must be set from the reviewed design brief before export.")
    # Require the design source, rather than silently generating from template text.
    brief = args.brief.read_text(encoding="utf-8")
    if len(brief) < 250:
        raise ValueError("Design brief is incomplete")
    register_fonts()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(args.output), pagesize=(W, H), pageCompression=1)
    c.setTitle("AI键盘 ID-01 | 工业设计评估")
    c.setAuthor("Codex | 为用户需求制作的外观概念")
    c.setSubject("右手单手 AI coding 控制器：六视图、握持说明、交互及代表性设计参考")
    image_page(c, 1, "AI 键盘 · ID-01 六视图", "站立面对大屏的单手 AI coding 输入工具。右手握持，拇指斜排双键。", args.six_view,
               "六视图为同一外观方向的 AI 概念表达，供体量、轮廓、按键关系与 CMF 评估；不作为工程正投影或加工依据。")
    image_page(c, 2, "握持与手指分工", "拇指选择、食指语音、无名指圈画；中指与小指维持支承。", args.grip_view,
               "握持局部图省略可拆掌带，以显示手指落点。左侧绘图键、右侧外掌带属于同一右手款；握持舒适性、可达性和误触仍待白模验证。")
    specification_page(c)
    reference_page(c, 4, "代表参考 · 控制器与大屏输入", "六组官方产品资料；借鉴握持、分工与反馈逻辑，不复制整机。点击各卡片“官方资料”查看来源。", CONTROLLERS,
                   "附注：SpaceMouse 仅用于比较应用映射和控制帽输入，其桌面支承方式与空中指向不同。完整事实与边界见研究 Markdown。")
    reference_page(c, 5, "代表参考 · 人体工学与穿戴输入", "覆盖垂直鼠标、分体键盘、腕戴输入与掌带手柄；厂商功效不能移植为本方案结论。", ERGONOMICS,
                   "调研为 12 组代表样本，非市场穷举。厂商设计事实、我们的设计推论与本产品实测结果是三个不同层次。")
    c.save()
    print(args.output)


if __name__ == "__main__":
    main()
