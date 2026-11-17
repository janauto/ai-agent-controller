#!/usr/bin/env python3
"""把素材包打成一个 ZIP，并逐项校验。

- 文件名按 UTF-8 写入（Python zipfile 会为中文名设置 UTF-8 标志），Windows 资源管理器与 macOS 均可正常显示中文；
- 图片、视频本身已压缩，直接存储；文本类用 deflate；
- 跳过隐藏文件与 .build 中间记录。
用法：python3 make_zip.py [素材包目录] [输出 zip 路径]
"""
from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

HOME = Path.home()
PACK = Path(sys.argv[1]) if len(sys.argv) > 1 else HOME / "CodexLocal/AI控制器-全流程素材包-20261117"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HOME / "Desktop" / f"{PACK.name}.zip"
STORE = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mov"}

files = sorted(p for p in PACK.rglob("*") if p.is_file()
               and not any(part.startswith(".") for part in p.relative_to(PACK).parts))

tmp = OUT.with_suffix(".zip.part")
with zipfile.ZipFile(tmp, "w", allowZip64=True) as z:
    for p in files:
        arc = f"{PACK.name}/{p.relative_to(PACK).as_posix()}"
        method = zipfile.ZIP_STORED if p.suffix.lower() in STORE else zipfile.ZIP_DEFLATED
        z.write(p, arc, compress_type=method)
tmp.replace(OUT)

# 校验：CRC、条目数、每个文件与原件逐字节一致
with zipfile.ZipFile(OUT) as z:
    bad = z.testzip()
    names = z.namelist()
    mismatch = []
    for p in files:
        arc = f"{PACK.name}/{p.relative_to(PACK).as_posix()}"
        with z.open(arc) as f:
            if hashlib.sha256(f.read()).digest() != hashlib.sha256(p.read_bytes()).digest():
                mismatch.append(arc)
    utf8 = all(i.flag_bits & 0x800 or i.filename.isascii() for i in z.infolist())

h = hashlib.sha256()
with open(OUT, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
print(f"输出：{OUT}")
print(f"条目 {len(names)} / 源文件 {len(files)}；CRC 错误：{bad or '无'}；内容不一致：{len(mismatch)}；中文名 UTF-8 标志：{'全部' if utf8 else '缺失'}")
print(f"大小 {OUT.stat().st_size / 1e6:.1f} MB；SHA-256 {h.hexdigest()}")
