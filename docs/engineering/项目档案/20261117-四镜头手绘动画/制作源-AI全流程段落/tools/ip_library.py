# -*- coding: utf-8 -*-
"""Render the user's IP as a library of stand-alone animations (design/anim/ip.js, the same recipe the film uses).

    ~/.local/share/sweety-handdraw-video/venv/bin/python tools/ip_library.py JOB OUT
OUT/<nn>-<动作>.mov  ProRes 4444 with alpha (drop straight onto any timeline, incl. 剪映 画中画)
OUT/<nn>-<动作>.png  the clip's first frame (thumbnail)
OUT/IP动画库预览.mp4  all clips one after another on paper, each with its name
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, '/Users/linxiansheng/CodexLocal/四镜头手绘动画-20261117/sweety-handdraw-video-patched/scripts')
import web_motion  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

JOB, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
JS = (JOB / 'design/anim/ip.js').read_text(encoding='utf-8')
W, H, R = 480, 540, 130
C = [W / 2, 300]
FONT = '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/00bfc46ccb002b730e29def5116e0a571fb617d8.asset/AssetData/Hannotate.ttc'
CLIPS = [
    ('出场', 2.0, [-1, 0], [{'type': 'appear', 't': 150}]),
    ('待机眨眼', 4.0, [-1, 0], [{'type': 'blink', 't': 1100}, {'type': 'blink', 't': 2900}]),
    ('看左', 1.6, [0, 0], [{'type': 'look', 't': 300, 'dir': [-1, 0]}]),
    ('看右', 1.6, [0, 0], [{'type': 'look', 't': 300, 'dir': [1, 0]}]),
    ('看上', 1.6, [0, 0], [{'type': 'look', 't': 300, 'dir': [0, -1]}]),
    ('看下', 1.6, [0, 0], [{'type': 'look', 't': 300, 'dir': [0, 1]}]),
    ('歪头', 1.6, [-1, 0], [{'type': 'tilt', 't': 200, 'ang': -9}]),
    ('点头', 1.3, [-1, 0], [{'type': 'nod', 't': 200}]),
    ('开心蹦跳', 2.0, [-1, 0], [{'type': 'happy', 't': 200}]),
    ('扭一扭', 1.4, [-1, 0], [{'type': 'wiggle', 't': 200}]),
]
index, parts = [], []
for n, (name, seconds, d0, actions) in enumerate(CLIPS, 1):
    params = {'script': JS, 'c': C, 'r': R, 'flat': -1, 'dir0': d0, 'actions': actions}
    res = web_motion.render('custom', params, W, H, seconds, JOB / 'work' / 'ip-library', fps=30, scale=1.0, seed=7)
    d = Path(res['directory'])
    stem = f'{n:02d}-{name}'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '30', '-i', str(d / '%05d.png'), '-c:v', 'prores_ks', '-profile:v', '4444',
                    '-pix_fmt', 'yuva444p10le', '-vendor', 'apl0', '-qscale:v', '9', str(OUT / f'{stem}.mov')], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(d / f'{res["frames"] - 1:05d}.png' if name == '出场' else d / '00000.png'),
                    str(OUT / f'{stem}.png')], check=True)
    seg = OUT / f'.preview-{stem}.mp4'
    label = f"{n:02d} {name}"
    bg = Image.new('RGB', (W, H), (0xFB, 0xFA, 0xF6))
    dr = ImageDraw.Draw(bg)
    font = ImageFont.truetype(FONT, 40, index=2)
    tw = dr.textlength(label, font=font)
    dr.text(((W - tw) / 2, 30), label, font=font, fill=(0x22, 0x26, 0x2B))
    bgp = OUT / f'.bg-{stem}.png'
    bg.save(bgp)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', '30', '-t', f'{seconds + 0.4}', '-i', str(bgp),
                    '-framerate', '30', '-i', str(d / '%05d.png'), '-filter_complex',
                    "[1]tpad=stop_mode=clone:stop_duration=0.4[f];[0][f]overlay=0:0:eof_action=repeat",
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-r', '30', str(seg)], check=True)
    bgp.unlink()
    parts.append(seg)
    index.append({'file': f'{stem}.mov', 'name': name, 'seconds': seconds, 'actions': actions, 'canvas': [W, H], 'center': C, 'radius': R})
    print(stem, res['frames'], flush=True)
lst = OUT / '.preview-list.txt'
lst.write_text(''.join(f"file '{p}'\n" for p in parts), encoding='utf-8')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', str(OUT / 'IP动画库预览.mp4')], check=True)
for p in parts + [lst]:
    p.unlink()
(OUT / '动作清单.json').write_text(json.dumps({'recipe': 'design/anim/ip.js', 'clips': index}, ensure_ascii=False, indent=1), encoding='utf-8')
print('library', len(index))
