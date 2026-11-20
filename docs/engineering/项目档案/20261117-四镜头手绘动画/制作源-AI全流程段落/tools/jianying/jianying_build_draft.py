# -*- coding: utf-8 -*-
"""Build the editable JianYing (剪映专业版, Mac) draft from the exported layers.

    ~/CodexLocal/jianying-venv/bin/python tools/jianying_build_draft.py OUT --name 草稿名 [--px-per-size 11.85] [--smoke]
Reads OUT/manifest.json + OUT/media.json (tools/jianying_export_layers.py, tools/jianying_prepare_media.py) and writes the
draft folder to OUT/draft/<name>/ with every medium copied into <name>/素材/. Paths inside the draft point at the final
location under ~/Movies/JianyingPro/.../com.lveditor.draft/<name>/ (JianYing on Mac is sandboxed to ~/Movies), so the
folder only works once installed there (tools/jianying_install_mac.py).

Tracks, bottom to top: 纸面 (main track) · 插画 lanes · 动效图层 · 实拍与录屏 · 手 · 封面 · 翻页（原片烘焙）;
text tracks (always above video in JianYing): 标题与标签 lanes, 流程与气泡文字, 封面标题, 字幕; audio: 旁白（逐句）, 翻页音效.
Native text replaces every title / label / flow word / bubble word / subtitle; pictures keep their drawing animation as
alpha video (ProRes 4444). --smoke builds a tiny test draft instead (alpha layer + text size ruler + one narration line).
"""
import argparse
import json
import os
import shutil
import time
import uuid
from pathlib import Path

import pyJianYingDraft as jy
from pyJianYingDraft import (AudioMaterial, AudioSegment, ClipSettings, FontType, IntroType, OutroType, TextBorder, TextIntro,
                             TextOutro, TextSegment, TextStyle, Timerange, TrackSpec, TrackType, VideoMaterial, VideoSegment)

DRAFT_ROOT = Path.home() / 'Movies/JianyingPro/User Data/Projects/com.lveditor.draft'
ap = argparse.ArgumentParser()
ap.add_argument('out')
ap.add_argument('--name', default='AI全流程研发-手绘分层')
ap.add_argument('--px-per-size', type=float, default=7.2, help='screen px of one JianYing text size unit (measured in 剪映 11.8 on a 1280x1920 canvas: 7.2)')
ap.add_argument('--font', default='默陌手写')
ap.add_argument('--smoke', action='store_true')
args = ap.parse_args()
OUT = Path(args.out).resolve()
man = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
med = json.loads((OUT / 'media.json').read_text(encoding='utf-8'))
W, H = man['canvas']
FPS = man['fps']
MEDIA = OUT / 'media'
STAGE = OUT / 'draft'
STAGE.mkdir(exist_ok=True)
name = args.name + ('-冒烟测试' if args.smoke else '')
folder = jy.DraftFolder(str(STAGE))
script = folder.create_draft(name, W, H, fps=FPS, allow_replace=True)
DDIR = STAGE / name
(DDIR / '素材').mkdir(exist_ok=True)
FINAL = DRAFT_ROOT / name
FONT = getattr(FontType, args.font, None)

us = lambda seconds: int(round(seconds * 1_000_000))
fk = lambda k: int(round(k * 1_000_000 / FPS))
def tr_k(k0, k1): return Timerange(fk(k0), fk(k1) - fk(k0))
def tr_s(t0, t1): return Timerange(us(t0), us(t1) - us(t0))
def rgb(hexstr): h = hexstr.lstrip('#'); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def media(name_):
    """Copy a medium into the draft and return its staging path (rewritten to the final path after saving)."""
    dst = DDIR / '素材' / name_
    if not dst.exists():
        shutil.copy(MEDIA / name_, dst)
    return str(dst)


def place(box_w, box_h, cx, cy):
    """ClipSettings showing a box_w x box_h medium at native pixel size centred on (cx, cy). JianYing first fits a medium
    inside the canvas (contain), so the native size is scale 1/fit."""
    fit = min(W / box_w, H / box_h)
    return ClipSettings(scale_x=1 / fit, scale_y=1 / fit, transform_x=(cx - W / 2) / (W / 2), transform_y=(H / 2 - cy) / (H / 2))


def text_seg(text, t0_us, dur_us, size_px, color, cx, cy, reveal=None, border=None, outro=None):
    seg = TextSegment(text, Timerange(t0_us, dur_us), font=FONT,
                      style=TextStyle(size=size_px / args.px_per_size, color=rgb(color), align=1, auto_wrapping=False),
                      clip_settings=ClipSettings(transform_x=(cx - W / 2) / (W / 2), transform_y=(H / 2 - cy) / (H / 2)),
                      border=border)
    if reveal:
        seg.add_animation(TextIntro.打字机_I, us(min(reveal, dur_us / 1e6 * 0.6)))
    if outro:
        seg.add_animation(TextOutro.渐隐, us(outro))
    return seg


class Lanes:
    """Greedy lanes: segments on one JianYing track may not overlap, so overlapping items go to the next lane."""
    def __init__(self, kind, prefix):
        self.kind, self.prefix, self.ends = kind, prefix, []

    def put(self, seg):
        start, end = seg.target_timerange.start, seg.target_timerange.end
        for i, e in enumerate(self.ends):
            if e <= start:
                self.ends[i] = end
                script.add_segment(seg, f'{self.prefix}{i + 1}')
                return
        self.ends.append(end)
        script.append_track(TrackSpec(self.kind, name=f'{self.prefix}{len(self.ends)}'))
        script.add_segment(seg, f'{self.prefix}{len(self.ends)}')


# ---------------------------------------------------------------- smoke test: what this JianYing build accepts
if args.smoke:
    script.append_track(TrackSpec(TrackType.video, name='纸面'))
    script.add_segment(VideoSegment(VideoMaterial(media(med['stills']['paper'])), tr_s(0, 6)), '纸面')
    L = next(l for l in man['layers'] if l['id'] == 'p0-v01-func')
    script.append_track(TrackSpec(TrackType.video, name='透明图层'))
    b = L['box']
    mat = VideoMaterial(media(med['layers'][L['id']]))
    script.add_segment(VideoSegment(mat, tr_s(0, 6), clip_settings=place(b[2] - b[0], b[3] - b[1], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2)), '透明图层')
    script.append_track(TrackSpec(TrackType.text, name='字号标尺'))
    for n, px in enumerate((40, 80, 120)):
        script.append_track(TrackSpec(TrackType.text, name=f'字号{px}'))
        script.add_segment(text_seg(f'字号{px}px', 0, us(6), px, '#C4553E', W / 2, 1100 + n * 220), f'字号{px}')
    script.append_track(TrackSpec(TrackType.audio, name='旁白'))
    a = med['audio']['narration'][0]
    script.add_segment(AudioSegment(AudioMaterial(media(a['file'])), Timerange(us(0.5), AudioMaterial(media(a['file'])).duration)), '旁白')
else:
    pages = {p['index']: p for p in man['pages']}
    turns = {t['into_page']: t for t in man['transitions']}
    def clean_span(page, k0, k1):
        """Text must not sit on a baked page turn (text tracks render above every video track)."""
        if page in turns:
            k0 = max(k0, turns[page]['k1'])
        if page + 1 in turns:
            k1 = min(k1, turns[page + 1]['k0'])
        return k0, k1

    # main track: paper
    script.append_track(TrackSpec(TrackType.video, name='纸面'))
    script.add_segment(VideoSegment(VideoMaterial(media(med['stills']['paper'])), tr_k(0, man['frames'])), '纸面')
    # pictures (lanes in z order), motion layers, footage, hand
    pic = Lanes(TrackType.video, '插画')
    for L in sorted((l for l in man['layers'] if l['kind'] == 'picture'), key=lambda l: (l['page'], l['z'], l['k0'])):
        b = L['box']
        pic.put(VideoSegment(VideoMaterial(media(med['layers'][L['id']])), tr_k(L['k0'], L['k1']),
                             clip_settings=place(b[2] - b[0], b[3] - b[1], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2)))
    mot = Lanes(TrackType.video, '动效图层')
    for L in sorted((l for l in man['layers'] if l['kind'] not in ('picture', 'hand') and not l['id'].endswith('-ip')), key=lambda l: (l['page'], l['z'], l['k0'])):
        b = L['box']
        mot.put(VideoSegment(VideoMaterial(media(med['layers'][L['id']])), tr_k(L['k0'], L['k1']),
                             clip_settings=place(b[2] - b[0], b[3] - b[1], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2)))
    ipl = Lanes(TrackType.video, 'IP动画')
    for L in sorted((l for l in man['layers'] if l['id'].endswith('-ip')), key=lambda l: l['k0']):
        b = L['box']
        ipl.put(VideoSegment(VideoMaterial(media(med['layers'][L['id']])), tr_k(L['k0'], L['k1']),
                             clip_settings=place(b[2] - b[0], b[3] - b[1], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2)))
    foot = Lanes(TrackType.video, '实拍与录屏')
    wf = med['web_frame']
    from PIL import Image
    fw, fh = Image.open(MEDIA / wf['file']).size
    seg = VideoSegment(VideoMaterial(media(wf['file'])), tr_s(wf['start'], man['duration']),
                       clip_settings=place(fw, fh, wf['pos'][0] + fw / 2, wf['pos'][1] + fh / 2))
    seg.add_animation(IntroType.渐显, us(wf['fade_in']))
    foot.put(seg)
    for f in med['footage']:
        w_, h_ = f['size']
        cs = place(w_, h_, f['pos'][0] + w_ / 2, f['pos'][1] + h_ / 2)
        end = f['end'] if f['end'] is not None else man['duration']
        mat = VideoMaterial(media(f['file']))
        play = min(mat.duration / f['speed'], us(end - f['start']))
        clip = VideoSegment(mat, Timerange(us(f['start']), int(play)), speed=f['speed'], clip_settings=cs)
        if f['fade_in']:
            clip.add_animation(IntroType.渐显, us(f['fade_in']))
        hold_start = us(f['start']) + int(play)
        if us(end) - hold_start > us(0.05):
            foot.put(clip)
            still = VideoSegment(VideoMaterial(media(f['last_frame'])), Timerange(hold_start, us(end) - hold_start), clip_settings=cs)
            if f['fade_out']:
                still.add_animation(OutroType.渐隐, us(f['fade_out']))
            foot.put(still)
        else:
            if f['fade_out']:
                clip.add_animation(OutroType.渐隐, us(f['fade_out']))
            foot.put(clip)
    for L in (l for l in man['layers'] if l['kind'] == 'hand'):
        script.append_track(TrackSpec(TrackType.video, name='手'))
        script.add_segment(VideoSegment(VideoMaterial(media(med['layers'][L['id']])), tr_k(L['k0'], L['k1'])), '手')
    # cover (0 -> cover_seconds, fades into page 1 like the film)
    cl = json.loads((Path(__file__).resolve().parents[1] / 'design/cover-layers.json').read_text(encoding='utf-8'))
    script.append_track(TrackSpec(TrackType.video, name='封面'))
    cseg = VideoSegment(VideoMaterial(media(med['stills']['cover_base'])), tr_s(0, man['cover_seconds']))
    cseg.add_animation(OutroType.渐隐, us(0.5))
    script.add_segment(cseg, '封面')
    # page turns, baked from the film (no captions)
    script.append_track(TrackSpec(TrackType.video, name='翻页（原片烘焙）'))
    for t in man['transitions']:
        script.add_segment(VideoSegment(VideoMaterial(media(med['transitions'][t['id']])), tr_k(t['k0'], t['k1'])), '翻页（原片烘焙）')

    # native text: titles / labels, flow and bubble words, cover titles
    tit = Lanes(TrackType.text, '标题与标签')
    words = Lanes(TrackType.text, '流程与气泡文字')
    for t in sorted(man['texts'], key=lambda t: t['k0']):
        k0, k1 = clean_span(t['page'], t['k0'], t['k1'])
        if k1 - k0 < 3:
            continue
        seg = text_seg(t['text'], fk(k0), fk(k1) - fk(k0), t['size_px'], t['color'], t['center'][0], t['center'][1], reveal=t.get('reveal'))
        (tit if t['role'] in ('title', 'label') else words).put(seg)
    for key in ('title_1', 'title_2'):
        L = cl['layers'][key]
        x0, y0, x1, y1 = L['bbox']
        script.append_track(TrackSpec(TrackType.text, name=f'封面标题{key[-1]}'))
        script.add_segment(text_seg(L['text'], 0, us(man['cover_seconds']), L['size'], L['color'], (x0 + x1) / 2, (y0 + y1) / 2, outro=0.5),
                           f'封面标题{key[-1]}')
    # subtitles from the film's SRT, white with a dark outline like the burned-in captions
    ref = TextSegment('字幕样式', Timerange(0, us(1)), font=FONT,
                      style=TextStyle(size=46 / args.px_per_size, color=(1, 1, 1), align=1, auto_wrapping=True),
                      border=TextBorder(color=rgb('#22262B'), width=45))   # white with a dark outline, like the burned-in captions
    script.import_srt(media(med['srt']), '字幕', style_reference=ref, clip_settings=ClipSettings(transform_y=(H / 2 - 1720) / (H / 2)))
    # audio: narration sentence by sentence, the turn sounds
    script.append_track(TrackSpec(TrackType.audio, name='旁白（逐句）'))
    for a in med['audio']['narration']:
        mat = AudioMaterial(media(a['file']))
        script.add_segment(AudioSegment(mat, Timerange(us(a['start']), min(mat.duration, us(man['duration'] - a['start'])))), '旁白（逐句）')
    s = med['audio']['sfx']
    smat = AudioMaterial(media(s['file']))
    script.append_track(TrackSpec(TrackType.audio, name='翻页音效'))
    script.add_segment(AudioSegment(smat, Timerange(0, min(smat.duration, us(man['duration']))), volume=s['volume']), '翻页音效')

script.save()
# point every path at the installed location and add the Mac entry file name
content = (DDIR / 'draft_content.json').read_text(encoding='utf-8')
content = content.replace(str(DDIR), str(FINAL))
d = json.loads(content)
d['platform'] = dict(d.get('platform', {}), os='mac')
d['last_modified_platform'] = dict(d.get('last_modified_platform', {}), os='mac')
d['name'] = name
text = json.dumps(d, ensure_ascii=False)
(DDIR / 'draft_content.json').write_text(text, encoding='utf-8')
(DDIR / 'draft_info.json').write_text(text, encoding='utf-8')
summary = {'name': name, 'tracks': [(t.get('type'), t.get('name'), len(t.get('segments', []))) for t in d['tracks']],
           'duration_s': d.get('duration', 0) / 1e6, 'materials': {k: len(v) for k, v in d['materials'].items() if isinstance(v, list) and v}}
(DDIR / '导出说明.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False, indent=1))
