#!/usr/bin/env python3
"""登记一帧过程截图：复制到 frames/ 并在 frames.json 追加说明。阶段截图，非连续录屏。"""
import json, shutil, sys, time
from pathlib import Path
HERE = Path(__file__).parent
src, slug, stage, caption = sys.argv[1:5]
idx = HERE / "frames.json"
frames = json.load(open(idx)) if idx.exists() else []
n = len(frames) + 1
dst = HERE / "frames" / f"{n:03d}-{slug}{Path(src).suffix}"
shutil.copy(src, dst)
frames.append({"n": n, "file": dst.name, "stage": stage, "caption": caption, "captured": time.strftime("%F %T", time.localtime(Path(src).stat().st_mtime))})
json.dump(frames, open(idx, "w"), ensure_ascii=False, indent=1)
print(dst.name)
