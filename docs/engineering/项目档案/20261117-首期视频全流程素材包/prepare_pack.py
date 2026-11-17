#!/usr/bin/env python3
"""把 AI 控制器全流程的已有原件按研发阶段拷进素材包，并生成素材清单。

只读取原件、复制到素材包；不修改任何原件。
用法：python3 prepare_pack.py [素材包目录]
"""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

HOME = Path.home()
ROOT = HOME / "Library/Mobile Documents/com~apple~CloudDocs/键盘"
CATALOGUE = HOME / "CodexLocal/AI项目管理HTML-20261110/素材目录.csv"
PACK = Path(sys.argv[1]) if len(sys.argv) > 1 else HOME / "CodexLocal/AI控制器-全流程素材包-20261117"

PCB = ROOT / "hardware/validation/ai-engineering/20261029-pcb-layout-v03"
DESK = HOME / "Desktop"

# 阶段目录名
STAGES = {
    "01": "01-起点·手绘草图",
    "02": "02-AI首次生成外观",
    "03": "03-外观迭代与CMF",
    "04": "04-交互原型与硬件选型",
    "05": "05-AI画原理图与PCB",
    "06": "06-外观定稿与CAD外壳",
    "07": "07-固件与网页上位机",
    "08": "08-联调板局部实测",
    "09": "09-附·AI项目管理",
    "10": "10-既有成片参考",
}

catalogue = {r["id"]: r for r in csv.DictReader(open(CATALOGUE, encoding="utf-8-sig"))}

items: list[dict] = []


def add(stage: str, src: Path | str, title: str, kind: str, date: str, caption: str,
        boundary: str, script: str = "", ref: str = "", sub: str = "") -> None:
    items.append(dict(stage=stage, src=str(src), title=title, kind=kind, date=date,
                      caption=caption, boundary=boundary, script=script, ref=ref, sub=sub))


def add_cat(stage: str, aid: str, script: str = "", title: str | None = None, sub: str = "") -> None:
    r = catalogue[aid]
    add(stage, r["original"], title or r["title"], r["kind"], r["date"], r["caption"],
        r["boundary"], script, ref=aid, sub=sub)


# ---------- 01 手绘 ----------
add_cat("01", "A021", "25–50s 全流程起点", title="最初手绘输入（拇指/食指/无名指分工）")

# ---------- 02 AI 首次生成外观 ----------
ID30 = ROOT / "output/id-30-2026-09-08"
for i in range(1, 31):
    add("02", ID30 / f"ID{i:02d}.png", f"AI首批30个外观概念·ID{i:02d}", "概念图", "2026-09-08",
        "AI 第一批生成的 30 个外观概念之一，用于挑方向。",
        "AI 概念图，不代表舒适性、可制造性或已完成 3D/CAD。", "25–50s「AI第一次生成外观」", sub="30个概念")
add("02", ID30 / "rejected/ID01-grip-misaligned.png", "被退回的生成图·握把错位", "概念图", "2026-09-08",
    "首批生成中被退回重做的一张：握把与按键对不上。", "真实被退回的 AI 生成图，可做「AI 抽风」佐证。",
    "3–17s 改一点亿点 / 抽风场景候选")
DC = ROOT / "output/desktop-concepts-2026-09-08"
for n in ["01-低卧斜托", "02-浅盘归位", "03-偏心斜立座", "04-极简桥托", "05-桌沿侧挂", "06-翻盖收纳盒"]:
    add("02", DC / f"{n}.png", f"桌面停放构思·{n}", "概念图", "2026-09-08", "首批外观前的桌面停放方式构思，03 被选中延续。",
        "AI 概念图。", "25–50s 全流程", sub="桌面停放构思")
add_cat("02", "A022", "25–50s「ID-01」", title="ID-01·早期选定六视图")
add("02", ROOT / "archive/20260908-id01-research/AI键盘-ID01-握持交互.png", "ID-01·握持交互示意", "概念图", "2026-09-08",
    "ID-01 研究阶段的握持与按键交互示意。", "概念图，非人机实测。", "25–50s「ID-01」")
add_cat("02", "A023", "25–50s 全流程")
add_cat("02", "A024", "25–50s 全流程")

# ---------- 03 外观迭代与 CMF ----------
for n in range(31, 46):
    add_cat("03", f"A{n:03d}", "25–50s 外观迭代快闪", sub="ID过程15轮")
for n in range(51, 71):
    add_cat("03", f"A{n:03d}", "25–50s 外观迭代快闪", sub="V16系列20款")
ID07 = ROOT / "hardware/validation/ai-engineering/20261103-id07-固定PCB六视图"
add("03", ID07 / "ID07-圆肩侧键版-六视图-v02.png", "ID07·按固定PCB出的六视图v02", "概念图", "2026-11-03",
    "把真实 PCB 板框作为约束后重出的外观六视图。", "AI 概念图，板框约束已核对，非 CAD。", "25–50s 外观迭代")
for n in (71, 72, 73):
    add_cat("03", f"A{n:03d}", "25–50s 外观迭代", sub="CMF")

# ---------- 04 交互原型与硬件选型 ----------
add("04", ROOT / "prototype/AI键盘-背键版C-同模型六视图.png", "背键版C·同模型六视图（飞书文档配图原件）", "概念渲染", "2026-09",
    "Three.js 交互原型同一模型导出的六视图；飞书脚本开场用的就是这张（文档内为 1280 宽压缩版）。",
    "概念模型渲染，非制造 CAD；外观已被后续「智慧呆毛·拇指弧」取代。", "0–3s 开场 / 3–17s 原方案底图")
SW = ROOT / "docs/软硬件交互图-2026-09-16"
add("04", SW / "00-宣传场景海报.png", "交互海报·一次修改六个动作（飞书文档配图原件）", "交互示意", "2026-09-16",
    "拿起是鼠标→按住背键画圈→按住扳机说话→松开核对→看前后对比→再确认才修改。飞书脚本 17–25s 后的配图原件。",
    "概念演示，屏幕流程依据网页原型模拟；未接真实 AI 工具。", "17–25s 引出产品设想")
add("04", SW / "01-宣传场景流程.png", "宣传场景流程长图", "交互示意", "2026-09-16", "大屏前圈选、语音、确认的场景流程。",
    "概念演示。", "17–25s 引出产品设想")
add("04", SW / "02-软硬件交互时序图.png", "软硬件交互时序图", "工程示意", "2026-09-16", "按键、语音、AI 请求与确认的时序。",
    "设计文档，非实测时序。", "25–50s 全流程")
add("04", SW / "03-分层架构图.png", "软硬件分层架构图", "工程示意", "2026-09-16", "硬件、固件、上位机、AI 的分层关系。",
    "设计文档。", "25–50s 全流程")
ISL = ROOT / "docs/engineering/项目档案/20261106-灵动岛POC/截图"
for n in ["01-创作-CAD改模-应用后", "02-创作-网页微调-左侧确认", "03-AI协助-整理桌面-呆毛观摩",
          "04-AI协助-空间诊断-清理方案", "05-办公-语音回复已发送"]:
    add("04", ISL / f"{n}.png", f"灵动岛POC·{n}", "真实截图", "2026-11-06", "智慧呆毛住在刘海灵动岛里的交互 POC 页面截图。",
        "网页 POC 截图；AI 结果为本地示例，未调用模型、未接样机。", "17–25s 产品设想", sub="灵动岛POC")
for p in ["structure/AI键盘-C结构草案-assembled", "structure/AI键盘-C结构草案-exploded", "structure/AI键盘-C结构草案-xray",
          "structure/AI键盘-C结构草案-trigger", "structure02/AI键盘-C结构草案02-assembled"]:
    add("04", ROOT / f"prototype/output/{p}.png", f"C背键版结构堆叠草案·{p.split('-')[-1]}", "概念渲染", "2026-09",
        "网页原型里的内部堆叠占位（主板、电池、按键、麦克风）。", "CONCEPT ONLY，非制造 CAD。", "25–50s 全流程", sub="结构草案")

# ---------- 05 AI 画原理图与 PCB ----------
for n in range(81, 97):
    add_cat("05", f"A{n:03d}", "25–50s「AI画原理图、布PCB」", sub="EDA阶段截图")
for n in range(102, 109):
    add_cat("05", f"A{n:03d}", "25–50s「AI画原理图、布PCB」", sub="既有图文素材")
add("05", PCB / "demonstration/PCB-layout-progress-r20.gif", "PCB布局过程动图（最终版r20）", "真实截图动图", "2026-10-29—11-01",
    "EDA 布局逐步推进的阶段截图动图。", "阶段截图合成，非连续录屏。", "25–50s PCB", sub="动图")
add("05", PCB / "demonstration/PCB-layout-progress-long-strip-r17.png", "PCB布局过程长条拼图", "真实截图", "2026-10-29—11-01",
    "布局过程按时间排成长条，适合横向平移镜头。", "阶段截图拼接。", "25–50s PCB")
for p, t in [
    ("closure/20261102-native-zero/E18-E19-工单与覆铜复验-非连续录屏.gif", "E18-E19工单与覆铜复验"),
    ("closure/20261102-native-zero/库匹配与USB复验-非连续录屏.gif", "库匹配与USB复验"),
    ("closure/20261102-independent-fixes/E20C-真实阶段截图-非连续录屏.gif", "E20C独立修复阶段"),
    ("closure/20261103-audio-crosstalk/E23-layout/evidence/E21-E24真实阶段回放-非连续录屏.gif", "E21-E24音频串扰修线"),
]:
    add("05", PCB / p, f"复核修复动图·{t}", "真实截图动图", "2026-11-02—03", "AI 复核发现问题→修复→复验的阶段回放。",
        "非连续录屏，按阶段截图合成。", "25–50s「失败—复核—修复」", sub="动图")
E24 = ROOT / "hardware/validation/ai-engineering/20261104-E24现货兼容替代料"
add("05", E24 / "R4-麦克风现货改版/阶段回放/麦克风声孔与局部修线回放-非连续录屏.gif", "复核修复动图·麦克风声孔与局部修线",
    "真实截图动图", "2026-11-04", "换现货麦克风后的声孔与局部修线回放。", "非连续录屏。", "25–50s「失败—复核—修复」", sub="动图")
add("05", E24 / "R7-J2留空直焊/J2-回退与直焊-原生走线重绘.gif", "复核修复动图·J2回退与直焊走线重绘", "真实截图动图", "2026-11-04",
    "J2 方案回退、改直焊后原生走线重绘。", "非连续录屏。", "25–50s「失败—复核—修复」", sub="动图")
add("05", DESK / "AI画PCB-20秒快放.mp4", "AI画PCB·20秒快放（竖版）", "真实录屏剪辑", "2026-11-13",
    "连续录屏裁出的 PCB 自动布线两轮，720×1280，30fps，无音轨。", "来自真实连续录屏，加速 4–15 倍；原录像已删除，此为唯一成片。",
    "25–50s PCB", sub="视频")
add("05", ROOT / "hardware/validation/ai-engineering/20261029-controller-closeout/操作快放-18秒.mp4", "原理图转PCB·操作快放18秒",
    "真实截图快放", "2026-10-29", "嘉立创EDA 中修改原理图、转 PCB、核对模块的 6 步快放。", "阶段截图快放，非连续录屏。",
    "25–50s 原理图", sub="视频")
add("05", ROOT / "hardware/validation/ai-engineering/20261028-easyeda-poc/过程回放/AI控制器_阶段截图回放_更新.mp4",
    "嘉立创EDA首次POC·阶段截图回放", "真实截图快放", "2026-10-28", "AI 第一次在嘉立创EDA 里画原理图的阶段回放。",
    "截图回放，非连续录屏。", "25–50s 原理图", sub="视频")

# ---------- 06 外观定稿与 CAD 外壳 ----------
for n in range(74, 80):
    add_cat("06", f"A{n:03d}", "25–50s「CAD外壳和试制文件」/ 0–3s 产品图备选")
MD = ROOT / "hardware/validation/ai-engineering/20261105-thumb-arc-md/out_r2"
for n in ["智慧呆毛M1_正视", "智慧呆毛M1_右前视", "智慧呆毛M1_右后视", "MD-R2b_光顺版_右前视", "MD-R2b_光顺版_右后视", "MD-R2b_光顺版_斑马纹"]:
    add("06", MD / f"{n}.jpg", f"MD-R2·{n}", "CAD渲染", "2026-11-05", "拇指弧外观按真实 PCB 做结构后的渲染。",
        "CAD 渲染；未打印、未实装。", "25–50s CAD外壳 / 0–3s 产品图备选", sub="MD-R2渲染")
add("06", ROOT / "hardware/validation/ai-engineering/20261029-pack-v03-printable/PACK_V03_装配爆炸动画.mp4",
    "早期结构包V03·装配爆炸动画", "CAD动画", "2026-10-29", "早期外形的内部装配爆炸动画（主板、按键、电池入壳）。",
    "早期外形，不是当前智慧呆毛外观；FDM 试装用。", "25–50s CAD外壳", sub="视频")

# ---------- 07 固件与网页上位机 ----------
add("07", ROOT / "上位机恢复_GRIP_Capture/主界面截图.png", "GRIP Capture上位机·主界面", "真实截图", "2026-10",
    "早期 Mac 上位机（GRIP Capture）恢复版主界面。", "历史上位机界面截图。", "25–50s「固件与网页上位机」")

# ---------- 08 联调板局部实测 ----------
WELD = ROOT / "hardware/validation/ai-engineering/20261106-E24手工焊接方案"
add("08", WELD / "焊接分区图.png", "E24联调板·手工焊接分区图", "工程示意", "2026-11-06", "联调板按功能分区手工焊接的规划图。",
    "规划图，不是实物照片。", "25–50s「联调板局部上板实测」")
add("08", WELD / "麦克风焊盘-R7-Gerber渲染.png", "E24联调板·麦克风焊盘Gerber渲染", "工程示意", "2026-11-06",
    "麦克风焊盘的 Gerber 渲染。", "Gerber 渲染，不是实物照片。", "25–50s「联调板局部上板实测」")

# ---------- 09 附·AI 项目管理 ----------
for aid in ["A001", "A002", "A003", "A004", "A005", "A006", "A007", "A008",
            "A011", "A012", "A013", "A014", "A015", "A016", "A017", "A018", "A019"]:
    add_cat("09", aid, "可选：账号后续期数", sub="群聊自动化" if aid < "A011" else "项目看板")

# ---------- 10 既有成片参考 ----------
STORY = ROOT / "docs/engineering/项目档案/20261106-AI画板全流程故事"
add("10", STORY / "AI画板十日记-竖版.mp4", "AI画板十日记·竖版成片（112秒，含配音字幕）", "既有成片", "2026-11-06",
    "此前做过的 AI 画 PCB 故事短片，可参考节奏或抽镜头。", "部分旧口径（如「未上电」）已被后续实测记录纠正，引用前核对。", "参考")
add("10", STORY / "封面.jpg", "AI画板十日记·封面", "既有成片", "2026-11-06", "上述短片封面。", "同上。", "参考")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def safe(s: str) -> str:
    for ch in '/\\:*?"<>|':
        s = s.replace(ch, "-")
    return s.replace(" ", "")


def main() -> None:
    PACK.mkdir(parents=True, exist_ok=True)
    counters: dict[str, int] = {}
    rows, missing, mismatch = [], [], []
    for it in items:
        src = Path(it["src"])
        if not src.exists():
            missing.append(it["src"])
            continue
        st = it["stage"]
        counters[st] = counters.get(st, 0) + 1
        num = f"{st}-{counters[st]:02d}"
        dest_dir = PACK / STAGES[st]
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{num}_{safe(it['title'])}{src.suffix.lower()}"
        if not dest.exists() or dest.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dest)
        digest = sha256(dest)
        if it["ref"] and catalogue[it["ref"]]["sha256"] and digest != catalogue[it["ref"]]["sha256"]:
            mismatch.append((it["ref"], it["src"]))
        rows.append(dict(编号=num, 阶段=STAGES[st], 分组=it["sub"], 标题=it["title"], 类型=it["kind"], 日期=it["date"],
                         对应脚本段=it["script"], 说明=it["caption"], 使用边界=it["boundary"],
                         包内文件=str(dest.relative_to(PACK)), 原件路径=it["src"], 素材库编号=it["ref"],
                         字节=dest.stat().st_size, SHA256=digest))
    with open(PACK / "素材清单-原件.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (PACK / ".build").mkdir(exist_ok=True)
    json.dump(dict(rows=rows, missing=missing, mismatch=mismatch), open(PACK / ".build/prepare_result.json", "w"),
              ensure_ascii=False, indent=1)
    total = sum(r["字节"] for r in rows)
    print(f"已拷贝 {len(rows)} 项，共 {total/1e6:.1f} MB；缺失 {len(missing)}；与素材库校验值不符 {len(mismatch)}")
    for st, n in sorted(counters.items()):
        print(f"  {STAGES[st]}: {n}")
    for m in missing:
        print("  缺失:", m)
    for m in mismatch:
        print("  不符:", m)


if __name__ == "__main__":
    main()
