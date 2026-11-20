#!/usr/bin/env python3
"""逐帧渲染 stage.html。

用法：
  python3 render.py stills 5000,12000,20000 out_dir      # 抽几帧看效果
  python3 render.py events events.json                   # 导出音效时间点（给 audio.py）
  python3 render.py video out.mp4 --fps 60 --audio mix.wav
依赖：playwright（python 包 + chromium）、ffmpeg。页面靠 window.__seek(ms) 定格，所以成片与机器快慢无关。
"""
import asyncio
import json
import pathlib
import subprocess
import sys
import time

from playwright.async_api import async_playwright

HERE = pathlib.Path(__file__).resolve().parent
URL = (HERE / 'stage.html').as_uri() + '?render=1'


async def open_page(p):
    browser = await p.chromium.launch(args=['--force-color-profile=srgb', '--font-render-hinting=none'])
    page = await browser.new_page(viewport={'width': 1920, 'height': 1080}, device_scale_factor=1)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    await page.goto(URL)
    await page.wait_for_function('window.__ready === true', timeout=30000)
    return browser, page, errors


async def stills(times, out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser, page, errors = await open_page(p)
        for t in times:
            await page.evaluate(f'window.__seek({t})')
            await page.screenshot(path=str(out / f'f{int(t):05d}.png'))
        await browser.close()
    if errors:
        print('页面报错：', *errors, sep='\n  ')


async def events(path):
    async with async_playwright() as p:
        browser, page, errors = await open_page(p)
        data = await page.evaluate('({duration: window.__DURATION, events: window.__events})')
        await browser.close()
    pathlib.Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"{len(data['events'])} 个音效点，时长 {data['duration']} ms")


async def video(out_path, fps, audio):
    async with async_playwright() as p:
        browser, page, errors = await open_page(p)
        dur = await page.evaluate('window.__DURATION')
        n = int(dur / 1000 * fps)
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(fps), '-c:v', 'png', '-i', '-']
        if audio:
            cmd += ['-i', audio]
        cmd += ['-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-pix_fmt', 'yuv420p', '-r', str(fps), '-movflags', '+faststart']
        if audio:
            cmd += ['-af', 'loudnorm=I=-15:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '256k', '-shortest']
        cmd += [str(out_path)]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        t0 = time.time()
        for i in range(n):
            ms = i * 1000 / fps
            await page.evaluate(f'window.__seek({ms})')
            png = await page.screenshot(type='png')
            ff.stdin.write(png)
            if i % (fps * 2) == 0:
                el = time.time() - t0
                print(f'  {i}/{n} 帧  {ms/1000:.1f}s  已用 {el:.0f}s', flush=True)
        ff.stdin.close()
        ff.wait()
        await browser.close()
    if errors:
        print('页面报错：', *errors, sep='\n  ')
    print('完成', out_path, f'{n} 帧', f'{time.time() - t0:.0f}s')


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'stills':
        asyncio.run(stills([float(x) for x in sys.argv[2].split(',')], sys.argv[3]))
    elif mode == 'events':
        asyncio.run(events(sys.argv[2]))
    elif mode == 'video':
        args = sys.argv[2:]
        fps = int(args[args.index('--fps') + 1]) if '--fps' in args else 60
        audio = args[args.index('--audio') + 1] if '--audio' in args else None
        asyncio.run(video(args[0], fps, audio))
