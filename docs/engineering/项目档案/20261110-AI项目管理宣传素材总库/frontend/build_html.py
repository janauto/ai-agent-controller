#!/usr/bin/env python3
"""生成《AI项目管理与控制器-全景素材文档.html》单文件成品。

零依赖（仅 Python 标准库）。流程：
1. 读取 素材目录.json 与 里程碑数据-20261027历史快照.json（不改动任何事实字段）；
2. 生成 data.js（供 index.template.html 离线预览，图片引用 assets/）；
3. 把模板中 <!--BUILD:DATA--> 区段替换为内联数据，89 张预览图以 data URI 只嵌入一次
   （window.ASSET_SRC 映射，正文 / 图库 / 灯箱 / 选片均按 ID 复用）；
4. 运行一组自检并打印结果；任一检查失败则以非零状态退出。

用法：python3 build_html.py
"""
import base64
import datetime
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT / "index.template.html"
CATALOG = ROOT / "素材目录.json"
MILESTONES = ROOT / "里程碑数据-20261027历史快照.json"
DATA_JS = ROOT / "data.js"
OUT = ROOT / "AI项目管理与控制器-全景素材文档.html"

DATA_RE = re.compile(r"<!--BUILD:DATA-->.*?<!--/BUILD:DATA-->", re.S)
MIME = {b"RIFF": "image/webp", b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg"}


def js_literal(obj):
    """JSON -> 可安全放入 <script> 的 JS 字面量。"""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return (s.replace("</", "<\\/")
             .replace("<!--", "<\\u0021--")
             .replace(" ", "\\u2028")
             .replace(" ", "\\u2029"))


def sniff_mime(data):
    for magic, mime in MIME.items():
        if data.startswith(magic):
            if mime == "image/webp" and data[8:12] != b"WEBP":
                continue
            return mime
    return None


def main():
    problems = []
    report = []

    def check(ok, msg):
        report.append(("通过" if ok else "失败") + " · " + msg)
        if not ok:
            problems.append(msg)

    catalog = json.loads(CATALOG.read_text("utf-8"))
    ms = json.loads(MILESTONES.read_text("utf-8"))
    template = TEMPLATE.read_text("utf-8")

    assets, sources, counts = catalog["assets"], catalog["sources"], catalog["counts"]
    ids = [a["id"] for a in assets]
    src_ids = {s["id"] for s in sources}

    # ---- 数据自检 ----
    check(len(assets) == counts["assets"] == 89, f"素材条目 {len(assets)}（counts.assets={counts['assets']}）")
    check(len(set(ids)) == len(ids), "素材 ID 无重复")
    uniq = len({a["sha256"] for a in assets})
    check(uniq == counts["unique_originals"], f"不同原件 SHA {uniq}（counts.unique_originals={counts['unique_originals']}）")
    check(len(sources) == counts["sources"] == 27, f"来源 {len(sources)} 份（counts.sources={counts['sources']}）")
    bad_src = [a["id"] for a in assets if a["source"] not in src_ids]
    check(not bad_src, "所有素材的来源编号存在于来源表" + (f"：缺 {bad_src}" if bad_src else ""))
    check(len(ms["milestones"]) == 8, f"里程碑 {len(ms['milestones'])} 个")
    check(len(ms["tasks"]) == 52, f"任务 {len(ms['tasks'])} 项")
    empty_fields = ["实际负责人", "计划开始", "计划完成", "预计工时", "证据链接"]
    filled = [t["任务ID"] for t in ms["tasks"] if any((t.get(k) or "").strip() for k in empty_fields)]
    filled += [m["里程碑ID"] for m in ms["milestones"]
               if any((m.get(k) or "").strip() for k in ["实际负责人", "计划开始", "计划完成", "实际完成", "证据链接"])]
    check(not filled, "快照中负责人 / 日期 / 工时 / 证据字段均为空（页面据此声明不补填）" + (f"：非空 {filled}" if filled else ""))

    # ---- 模板引用自检 ----
    check(len(DATA_RE.findall(template)) == 1, "模板含唯一的 BUILD:DATA 区段")
    fig_ids = set(re.findall(r'data-(?:asset|open|hero)="(A\d{3})"', template))
    missing = sorted(fig_ids - set(ids))
    check(not missing, f"模板配图引用 {len(fig_ids)} 个素材 ID 均存在" + (f"：缺 {missing}" if missing else ""))
    body_text = re.sub(r"<script.*?</script>|<style.*?</style>", "", template, flags=re.S)
    s_refs = set(re.findall(r"\bS(?:0[1-9]|1\d|2[0-7])\b", body_text))
    check(s_refs <= src_ids, f"正文提到的 {len(s_refs)} 个来源编号均存在")
    a_refs = set(re.findall(r"(?<![A-Za-z0-9])A\d{3}(?![0-9])", body_text))
    bad_a = sorted(a_refs - set(ids))
    check(not bad_a, f"正文提到的 {len(a_refs)} 个素材编号均存在" + (f"：缺 {bad_a}" if bad_a else ""))
    check("fetch(" not in template and "XMLHttpRequest" not in template, "模板无运行时 fetch / XHR")
    ext = re.findall(r'(?:src|href)\s*=\s*"(?:https?:)?//[^"]*"|@import|url\(\s*["\']?https?:', template)
    check(not ext, "模板无外链脚本 / 样式 / 字体 / 图片" + (f"：{ext[:3]}" if ext else ""))

    # ---- 预览图 ----
    src_paths, src_data, total_bytes = {}, {}, 0
    for a in assets:
        p = ROOT / a["preview"]
        if not p.is_file():
            problems.append(f"缺少预览图 {a['preview']}")
            continue
        raw = p.read_bytes()
        mime = sniff_mime(raw)
        if not mime:
            problems.append(f"无法识别图片格式 {a['preview']}")
            continue
        total_bytes += len(raw)
        src_paths[a["id"]] = a["preview"]
        src_data[a["id"]] = f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")
    check(len(src_data) == 89, f"89 张预览图可读且格式有效（实际 {len(src_data)}，合计 {total_bytes/1048576:.1f} MB）")

    project = {"catalog": catalog, "milestones": ms}

    # ---- data.js（模板预览用）----
    DATA_JS.write_text(
        "/* 由 build_html.py 生成：供 index.template.html 离线预览。请勿手改。 */\n"
        "window.PROJECT_DATA=" + js_literal(project) + ";\n"
        "window.ASSET_SRC=" + js_literal(src_paths) + ";\n", "utf-8")

    # ---- 单文件成品 ----
    built_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    inline = ("<script>\n/* 内联数据：素材目录、里程碑快照与 89 张预览图（每张只嵌入一次） */\n"
              "window.PROJECT_DATA=" + js_literal(project) + ";\n"
              "window.ASSET_SRC=" + js_literal(src_data) + ";\n</script>")
    html = DATA_RE.sub(lambda m: inline, template)
    html = html.replace(
        '<p id="buildInfo">模板预览版：图片引用本目录 assets/，数据来自 data.js。</p>',
        f'<p id="buildInfo">单文件成品：由 build_html.py 于 {built_at} 生成；{len(src_data)} 张预览图以 data URI 内嵌，可离线单独打开。</p>')
    OUT.write_text(html, "utf-8")

    # ---- 成品自检 ----
    n_uri = len(re.findall(r'"data:image/[a-z]+;base64,', html))
    check(n_uri == 89, f"成品内 data URI 恰好 89 个（实际 {n_uri}），无重复嵌入")
    for a in assets:
        b64 = src_data.get(a["id"], "")[-60:]
        if b64 and html.count(b64) != 1:
            problems.append(f"{a['id']} 图片数据出现 {html.count(b64)} 次")
    check("assets/A0" not in html.split("window.ASSET_SRC=")[1].split(";\n")[0], "成品图片映射不再依赖 assets/ 目录")
    check('src="data.js"' not in html, "成品不再引用 data.js")
    check("fetch(" not in html, "成品无 fetch(")
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    check(all("</script" not in s.lower() for s in scripts), "内联脚本中无未转义的 </script>")

    node = shutil.which("node")
    if node:
        ok_all = True
        for i, s in enumerate(scripts):
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
                f.write(s)
                tmp = f.name
            r = subprocess.run([node, "--check", tmp], capture_output=True, text=True)
            Path(tmp).unlink(missing_ok=True)
            if r.returncode != 0:
                ok_all = False
                problems.append(f"脚本 {i} 语法错误：{r.stderr.strip()[:300]}")
        check(ok_all, f"node --check 内联脚本 {len(scripts)} 段语法")
    else:
        report.append("跳过 · 本机未找到 node，未做 JS 语法检查")

    size = OUT.stat().st_size
    print("\n".join(report))
    print(f"\n输出：{OUT}\n大小：{size/1048576:.1f} MB；模板预览数据：{DATA_JS.name}")
    if problems:
        print("\n存在问题：\n- " + "\n- ".join(problems))
        sys.exit(1)
    print("全部检查通过。")


if __name__ == "__main__":
    main()
