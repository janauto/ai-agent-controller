# -*- coding: utf-8 -*-
"""Split the finished film into editable layers for a JianYing (剪映) draft.

Run with the Skill's venv (it imports the Skill renderer):
    python tools/jianying_export_layers.py JOB OUT
Writes OUT/layers/<id>/%05d.png (RGBA, cropped) for every picture (its drawing animation and IP gestures), the hand,
the progress strip, flow boxes and callout bubbles re-rendered WITHOUT their words, and the software demo; OUT/transitions/
<id>/%05d.png for the page turns (baked, captions left out); and OUT/manifest.json with timing, position and every
text item (titles, labels, flow words, bubble words) so the draft can rebuild them as native JianYing text.
Times are frame-exact at the film's 30 fps: a layer covers frames [k0, k1).
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

PS = Path('/Users/linxiansheng/CodexLocal/四镜头手绘动画-20261117/sweety-handdraw-video-patched/scripts')
sys.path.insert(0, str(PS))
import video_renderer as vr  # noqa: E402
import web_motion  # noqa: E402

JOB, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
R = vr.Renderer(JOB)
T = R.timeline
FPS, W, H = R.fps, R.width, R.height
FRAMES = int(round(T['duration'] * FPS))
pages = T['pages']
windows = {i: R.transition(i) for i in range(1, len(pages))}
K = lambda t: int(math.ceil(t * FPS - 1e-6))


def params_of(overlay):
    html = (Path(overlay['frames']) / 'page.html').read_text(encoding='utf-8')
    params = json.loads(re.search(r'getElementById\("root"\),(\{.*?\}),\{"width"', html, re.S).group(1))
    seed = int(re.search(r'__seedRandom\((\d+)\)', html).group(1))
    return params, seed


def ink_bbox(image, threshold=24):
    a = np.asarray(image)[:, :, 3]
    ys, xs = np.nonzero(a > threshold)
    return None if not len(xs) else [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def page_end(i):
    """Last time page i's own layers are needed: the end of the turn into the next page (the baked turn covers it)."""
    nxt = windows.get(i + 1)
    return nxt['end'] if nxt else T['duration']


def save_seq(layer_id, frames_iter, box):
    d = OUT / 'layers' / layer_id
    d.mkdir(parents=True, exist_ok=True)
    n = 0
    for n, image in enumerate(frames_iter):
        image.crop(box).save(d / f'{n:05d}.png', compress_level=1)
    return n + 1


manifest = {'canvas': [W, H], 'fps': FPS, 'frames': FRAMES, 'duration': T['duration'], 'paper': T['paper'],
            'voice_start': R.voice_start(), 'cover_seconds': T['cover_seconds'], 'layers': [], 'texts': [], 'transitions': [],
            'pages': [{'index': i, 'start': p['start'], 'end': p['end'], 'layers_end': page_end(i)} for i, p in enumerate(pages)]}
only = set(sys.argv[3:])   # optional: layer ids to (re)render

# 1) pictures: drawing animation + gestures, each its own layer
for i, page in enumerate(pages):
    events = sorted((e for e in page['events'] if not e['caption'] and e.get('image')), key=lambda e: (e['z'], e['start']))
    for e in events:
        meta = T['assets'][e['asset']]
        aw, ah = R.artwork[e['asset']].size
        pad = 40
        box = [max(0, e['x'] - pad), max(0, e['y'] - pad), min(W, e['x'] + aw + pad), min(H, e['y'] + ah + pad)]
        k0, k1 = K(max(e['start'], page['start'] if i else R.voice_start())), K(min(e['hide'], page_end(i)))
        lid = f"p{i}-{e.get('visual') or e['asset']}"
        if not only or lid in only:
            def gen(e=e, k0=k0, k1=k1):
                for k in range(k0, k1):
                    frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                    R.place(frame, e, k / FPS, 1.)
                    yield frame
            n = save_seq(lid, gen(), box)
        manifest['layers'].append({'id': lid, 'kind': 'picture', 'page': i, 'k0': k0, 'k1': k1, 'box': box, 'z': e['z'],
                                   'source': Path(meta.get('source', '')).name, 'pen': e.get('pen', True)})
        print(lid, k0, k1, box, flush=True)

# 2) the hand (only pages where the pen draws)
for i, page in enumerate(pages):
    if not any((not e['caption']) and e.get('pen', True) and e.get('image') for e in page['events']):
        continue
    k0, k1 = K(page['start'] if i else R.voice_start()), K(page_end(i))
    lid = f'p{i}-hand'
    if not only or lid in only:
        def gen_hand(i=i, k0=k0, k1=k1):
            for k in range(k0, k1):
                frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                R.draw_hand(frame, k / FPS, i, 1.)
                yield frame
        save_seq(lid, gen_hand(), [0, 0, W, H])
    manifest['layers'].append({'id': lid, 'kind': 'hand', 'page': i, 'k0': k0, 'k1': k1, 'box': [0, 0, W, H], 'z': 90})
    print(lid, k0, k1, flush=True)

# 3) motion layers: words become native text; boxes / bubbles / strip / demo stay as video
TEXT_RECIPES = {'kinetic_title'}
for i, page in enumerate(pages):
    for o in sorted(page.get('overlays', []), key=lambda o: o['z']):
        params, seed = params_of(o)
        recipe, vis = o['recipe'], o['visual']
        x, y, w, h = int(o['x']), int(o['y']), int(o['width']), int(o['height'])
        last = Image.open(Path(o['frames']) / f"{o['count'] - 1:05d}.png").convert('RGBA')
        kend = K(min(page_end(i), o['exit']['end'] if o.get('exit') else 1e9))
        if recipe in TEXT_RECIPES:
            bb = ink_bbox(last) or [0, 0, w, h]
            manifest['texts'].append({'id': f'p{i}-{vis}-{len(manifest["texts"])}', 'page': i, 'text': params['text'], 'size_px': params['size'],
                                      'color': params.get('color', '#22262B'), 'accent': params.get('accent'),
                                      'center': [x + (bb[0] + bb[2]) / 2, y + (bb[1] + bb[3]) / 2], 'ink_box': [x + bb[0], y + bb[1], x + bb[2], y + bb[3]],
                                      'k0': K(o['start']), 'k1': kend, 'reveal': (o['count'] - 1) / FPS, 'role': 'title' if params['size'] >= 80 else 'label'})
            continue
        frames_dir, words = Path(o['frames']), []
        if recipe in ('flow', 'callout'):
            blank = json.loads(json.dumps(params))
            if recipe == 'flow':
                for node in blank['nodes']:
                    if node.get('text'):
                        words.append({'text': node['text'], 'cx': x + node['at'][0] * w, 'cy': y + node['at'][1] * h, 'ms': node.get('ms', 0)})
                    node['text'] = ''
                drawable = any(n.get('shape', 'round') != 'none' for n in blank['nodes']) or blank.get('edges')
            else:
                words.append({'text': blank['text'], 'ms': 0})
                blank['text'] = ''
                drawable = True
            if drawable:
                res = web_motion.render(recipe, blank, w, h, (o['count'] - 1) / FPS, JOB / 'work' / 'web-motion-blank', fps=FPS,
                                        scale=float(o.get('scale', 1.)), seed=seed)
                frames_dir = Path(res['directory'])
            else:
                frames_dir = None
            if recipe == 'callout':   # where the words sat: the ink the blank bubble does not have
                b_last = Image.open(frames_dir / f"{o['count'] - 1:05d}.png").convert('RGBA')
                la, lb = np.asarray(last).astype(int), np.asarray(b_last).astype(int)   # words sit on the opaque white fill: compare colour
                diff = (np.abs(la[:, :, :3] - lb[:, :, :3]).sum(-1) > 90) & (la[:, :, 3] > 200)
                ys, xs = np.nonzero(diff)
                words[0].update(cx=x + (xs.min() + xs.max()) / 2, cy=y + (ys.min() + ys.max()) / 2)
            for wd in words:
                manifest['texts'].append({'id': f'p{i}-{vis}-{len(manifest["texts"])}', 'page': i, 'text': wd['text'], 'size_px': params['size'],
                                          'color': params.get('ink', '#22262B'), 'center': [wd['cx'], wd['cy']],
                                          'k0': K(o['start'] + wd['ms'] / 1000.), 'k1': kend, 'reveal': 0.4, 'role': recipe})
        if frames_dir is None:
            continue
        lid = f'p{i}-{vis}'
        k0 = K(o['start'])
        if not only or lid in only:
            o2 = dict(o, frames=str(frames_dir))
            def gen_ov(o2=o2, k0=k0, k1=kend):
                for k in range(k0, k1):
                    frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                    shown = R.overlay_frame(o2, k / FPS)
                    if shown is not None:
                        frame.alpha_composite(shown[0], (int(o2['x']), int(o2['y'])))
                    yield frame
            save_seq(lid, gen_ov(), [x, y, min(W, x + w), min(H, y + h)])
        manifest['layers'].append({'id': lid, 'kind': recipe, 'page': i, 'k0': k0, 'k1': kend, 'box': [x, y, min(W, x + w), min(H, y + h)],
                                   'z': 60 + o['z'] / 1000., 'words_removed': [wd['text'] for wd in words]})
        print(lid, k0, kend, recipe, flush=True)

# 4) page turns, baked (the burned-in captions left out: subtitles are their own editable track)
R.draw_captions = lambda frame, index, time: None
for i, win in windows.items():
    if not win:
        continue
    k0, k1 = K(win['start']), K(win['end'])
    tid = f'turn-{i}'
    if not only or tid in only:
        d = OUT / 'transitions' / tid
        d.mkdir(parents=True, exist_ok=True)
        for n, k in enumerate(range(k0, k1)):
            R.frame(k / FPS).save(d / f'{n:05d}.png', compress_level=1)
    manifest['transitions'].append({'id': tid, 'into_page': i, 'type': win['type'], 'k0': k0, 'k1': k1})
    print(tid, k0, k1, win['type'], flush=True)

(OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
print('layers', len(manifest['layers']), 'texts', len(manifest['texts']), 'transitions', len(manifest['transitions']))
