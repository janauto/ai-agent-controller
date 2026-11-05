#!/usr/bin/env python3
"""把调研报告里外链的竞品产品图下载到本地，并把 HTML 改指向本地文件。

用法（在「键盘」文件夹下）：
    python3 scripts/research/fetch-product-shots.py            # 下载 + 改写 HTML
    python3 scripts/research/fetch-product-shots.py --dry-run  # 只列出要下载什么

图片直接从报告 HTML 的 <img src> 里读取，不需要额外清单。
下载后的图片放在 reference/competitors/，HTML 改为相对路径引用，
之后断网也能看，也符合 Obsidian 库「禁止外链图片」的规则。

失败的图多半是对方站点的防盗链策略；脚本会保留它原来的外链，不影响阅读。
"""
import os, re, sys, html, urllib.request, urllib.parse, mimetypes

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
HTML_PATH = os.path.join(ROOT, "output", "AI键盘-市场与产品调研.html")
OUT_DIR = os.path.join(ROOT, "reference", "competitors")
DRY = "--dry-run" in sys.argv
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

def slug(name, i):
    s = re.sub(r"[^\w一-鿿]+", "-", name).strip("-")
    return f"{i:02d}-{s}" if s else f"{i:02d}-shot"

def ext_for(url, ctype):
    for e in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        if e in urllib.parse.urlparse(url).path.lower():
            return ".jpg" if e == ".jpeg" else e
    return {"image/jpeg": ".jpg", "image/png": ".png",
            "image/webp": ".webp", "image/gif": ".gif"}.get((ctype or "").split(";")[0], ".jpg")

def main():
    if not os.path.exists(HTML_PATH):
        sys.exit(f"找不到报告：{HTML_PATH}")
    doc = open(HTML_PATH, encoding="utf-8").read()
    shots = re.findall(r'<img src="(https?://[^"]+)" alt="([^"]*)"', doc)
    if not shots:
        sys.exit("HTML 里没有找到外链图片（可能已经改成本地路径了）。")
    print(f"报告中共 {len(shots)} 张外链图片\n")
    if not DRY:
        os.makedirs(OUT_DIR, exist_ok=True)
    ok = fail = 0
    for i, (url, alt) in enumerate(shots, 1):
        name = html.unescape(alt)
        if DRY:
            print(f"  {i:02d}. {name} <- {url[:90]}")
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*,*/*"})
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
                fn = slug(name, i) + ext_for(url, r.headers.get("Content-Type"))
            if len(data) < 1024:
                raise ValueError(f"响应过小（{len(data)} 字节），多半不是图片")
            open(os.path.join(OUT_DIR, fn), "wb").write(data)
            doc = doc.replace(f'<img src="{url}"', f'<img src="../reference/competitors/{fn}"')
            print(f"  ✅ {i:02d}. {name}  ->  reference/competitors/{fn}  ({len(data)//1024} KB)")
            ok += 1
        except Exception as e:
            print(f"  ❌ {i:02d}. {name}  ({type(e).__name__}: {e}) — 保留原外链")
            fail += 1
    if DRY:
        return
    open(HTML_PATH, "w", encoding="utf-8").write(doc)
    print(f"\n完成：成功 {ok} 张，失败 {fail} 张。HTML 已改指向本地图片。")
    if ok:
        print(f"图片目录：{OUT_DIR}")
        print("如果要把这些图也放进 Obsidian 笔记，告诉我一声，我按库规则复制到")
        print("  30-39 资源/31 调研/Attachments/ 并改成 ![[图名.png]] 引用。")

main()
