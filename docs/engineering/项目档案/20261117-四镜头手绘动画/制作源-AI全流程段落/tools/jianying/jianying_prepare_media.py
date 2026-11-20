# -*- coding: utf-8 -*-
"""Encode the exported layers and gather every other piece the JianYing draft needs into OUT/media.

    /usr/bin/python3 tools/jianying_prepare_media.py JOB OUT
- layers/<id>/*.png  -> media/图层-<id>.mov (ProRes 4444, alpha kept)
- transitions/<id>   -> media/翻页-<id>.mp4 (H.264, opaque)
- paper and cover base (cover without its title words) as PNG; the web-window frame as an alpha PNG
- the five footage clips pre-cropped exactly as in tools/composite_footage_v4.sh (H.264, crf 14), plus their last frames
  for the freeze-holds; narration chunks (one WAV per sentence) and the SFX bed copied; the subtitle SRT copied.
Writes OUT/media.json describing everything (paths are relative to OUT/media).
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageColor
import numpy as np

JOB, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
M = OUT / 'media'
M.mkdir(parents=True, exist_ok=True)
man = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
FPS = man['fps']
W, H = man['canvas']
FT = JOB / 'inputs/source/footage'
info = {'layers': {}, 'transitions': {}, 'footage': [], 'stills': {}, 'audio': {}, 'srt': None}


def ff(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, args)], check=True)


for L in man['layers']:
    dst = M / f"图层-{L['id']}.mov"
    if not dst.exists():
        ff('-framerate', FPS, '-i', OUT / 'layers' / L['id'] / '%05d.png', '-c:v', 'prores_ks', '-profile:v', '4444',
           '-pix_fmt', 'yuva444p10le', '-vendor', 'apl0', '-qscale:v', 11, dst)
    info['layers'][L['id']] = dst.name
for T in man['transitions']:
    dst = M / f"翻页-{T['id']}.mp4"
    if not dst.exists():
        ff('-framerate', FPS, '-i', OUT / 'transitions' / T['id'] / '%05d.png', '-c:v', 'libx264', '-crf', 14, '-pix_fmt', 'yuv420p', dst)
    info['transitions'][T['id']] = dst.name

# paper, cover base (no words), web window frame
Image.new('RGB', (W, H), ImageColor.getrgb(man['paper'])).save(M / '纸面.png')
cl = json.loads((JOB / 'design/cover-layers.json').read_text(encoding='utf-8'))
cover = Image.new('RGB', tuple(cl['canvas']), ImageColor.getrgb(cl['paper']))
base = Image.open(JOB / cl['base']).convert('RGB').resize(tuple(cl['base_scaled_to']), Image.LANCZOS)
from PIL import ImageChops   # the picture is ink on white: multiply it onto the paper so no white box shows
ox_, oy_ = cl['base_offset']
region = cover.crop((ox_, oy_, ox_ + base.width, oy_ + base.height))
cover.paste(ImageChops.multiply(region, base), (ox_, oy_))
cover.save(M / '封面底图.png')
info['stills'].update({'paper': '纸面.png', 'cover_base': '封面底图.png'})
line = np.asarray(Image.open(JOB / 'inputs/art/w04-web-line.png').convert('L')).astype(np.float32)
alpha = np.clip((255 - line) * 1.0, 0, 255).astype(np.uint8)
ink = np.zeros((*line.shape, 4), np.uint8)
ink[..., :3] = ImageColor.getrgb('#22262B')
ink[..., 3] = alpha
Image.fromarray(ink, 'RGBA').save(M / '上位机窗框.png')
info['stills']['web_frame'] = '上位机窗框.png'

# footage exactly as composited in the film (crop / scale baked in, timing and fades rebuilt natively in the draft)
CLIPS = [
 ('放元件实拍', '实拍-放元件.mp4', 'trim=start=0.2:end=5.4,setpts=PTS-STARTPTS,crop=720:986:0:147,scale=298:408', 1.0, (733, 366), 20.66, 28.47, 0.0, 0.3),
 ('FreeCAD建模录屏', '录屏-FreeCAD建模-20261119.mp4', 'scale=740:480:flags=lanczos', 1.0, (107, 413), 30.45, 37.32, 0.25, 0.3),
 ('3D打印实拍', '实拍-3D打印.mp4', 'crop=720:960:0:150,scale=430:574:flags=lanczos', 1.0, (107, 1058), 32.61, 37.32, 0.2, 0.3),
 ('装配动画', '动画-PACK_V03装配.mp4', 'trim=start=6.0:end=12.0,setpts=PTS-STARTPTS,crop=540:720:370:0,scale=430:574:flags=lanczos', 1.65, (743, 1058), 33.71, 37.32, 0.2, 0.3),
 ('上位机录屏', '录屏-网页上位机-模拟数据.mp4', 'trim=start=4.0:end=9.0,setpts=PTS-STARTPTS,crop=990:570:0:0,scale=488:282:flags=lanczos', 1.0, (616, 1366), 43.15, None, 0.3, 0.0),
]
for name, src, vf, speed, pos, start, end, fade_in, fade_out in CLIPS:
    dst = M / f'{name}.mp4'
    ff('-i', FT / src, '-vf', vf + ',fps=30,setsar=1,format=yuv420p', '-an', '-c:v', 'libx264', '-crf', 14, '-preset', 'slow', dst)
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(dst)],
                               capture_output=True, text=True).stdout)
    still = M / f'{name}-末帧.png'
    ff('-sseof', '-0.05', '-i', dst, '-frames:v', 1, '-update', 1, still)
    w, h = Image.open(still).size
    info['footage'].append({'name': name, 'file': dst.name, 'last_frame': still.name, 'seconds': dur, 'speed': speed, 'pos': pos, 'size': [w, h],
                            'start': start, 'end': end, 'fade_in': fade_in, 'fade_out': fade_out, 'source': src})
info['web_frame'] = {'file': '上位机窗框.png', 'pos': (600, 1306), 'start': 43.0, 'fade_in': 0.3}

# audio and subtitles
chunks = JOB / 'inputs/narration/master-chunks'
beats = json.loads((JOB / 'inputs/narration/alignment.json').read_text(encoding='utf-8'))['beats']
info['audio']['narration'] = []
for n, b in enumerate(beats):
    dst = M / f'旁白-{n + 1:02d}-{b["id"]}.wav'
    shutil.copy(chunks / f'{n:03d}.wav', dst)
    text = json.loads((chunks / f'{n:03d}.json').read_text(encoding='utf-8'))['text']
    info['audio']['narration'].append({'file': dst.name, 'beat': b['id'], 'start': b['start'] + man['voice_start'], 'text': text})
shutil.copy(JOB / 'work/audio/sfx.wav', M / '翻页音效.wav')
info['audio']['sfx'] = {'file': '翻页音效.wav', 'start': 0.0, 'volume': 0.5}
shutil.copy(JOB / 'outputs/editing/transcript.srt', M / '字幕.srt')
info['srt'] = '字幕.srt'
(OUT / 'media.json').write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
print('media', sum(1 for _ in M.iterdir()), 'files')
