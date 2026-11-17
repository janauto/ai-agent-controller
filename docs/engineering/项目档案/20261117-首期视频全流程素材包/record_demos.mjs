// 用无头 Chromium 录制本地原型页面的自动演示，输出 1920×1080 H.264。
// 只打开本机离线 HTML，不联网、不接设备；页面里的 AI 结果都是本地示例。
// 用法：PW_MODULES=<含 playwright-core 的 node_modules> node record_demos.mjs <素材包目录> [只录的名字...]
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const PW = process.env.PW_MODULES;
const { chromium } = await import(PW ? pathToFileURL(path.join(PW, 'playwright-core/index.mjs')).href : 'playwright-core');

const HOME = os.homedir();
const ROOT = path.join(HOME, 'Library/Mobile Documents/com~apple~CloudDocs/键盘');
const PROTO = path.join(ROOT, 'prototype');
const PACK = process.argv[2] || path.join(HOME, 'CodexLocal/AI控制器-全流程素材包-20261117');
const ONLY = process.argv.slice(3);
const HERE = path.dirname(fileURLToPath(import.meta.url));
const CHROME = path.join(HOME, 'Library/Caches/ms-playwright/chromium-1223/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing');

// 实机上位机页面会让完整版 Chrome for Testing 无头进程整个退出，改用 headless-shell 内核录它
const SHELL = path.join(HOME, 'Library/Caches/ms-playwright/chromium_headless_shell-1223/chrome-headless-shell-mac-arm64/chrome-headless-shell');

const sleep = ms => new Promise(r => setTimeout(r, ms));
const fileUrl = p => pathToFileURL(p).href;

async function record(browser, { name, dir, url, act }) {
  if (ONLY.length && !ONLY.includes(name)) return;
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 120000 });
  await sleep(4000);
  const cdp = await ctx.newCDPSession(page);
  const frames = [];
  cdp.on('Page.screencastFrame', async f => {
    frames.push({ data: f.data, t: f.metadata.timestamp });
    try { await cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }); } catch {}
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 95, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
  const t0 = Date.now();
  await act(page);
  const tEnd = Date.now() / 1000;
  await cdp.send('Page.stopScreencast');
  await ctx.close();

  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'rec-'));
  const lines = [];
  frames.forEach((f, i) => {
    const p = path.join(tmp, `${String(i).padStart(5, '0')}.jpg`);
    fs.writeFileSync(p, Buffer.from(f.data, 'base64'));
    const next = i + 1 < frames.length ? frames[i + 1].t : tEnd;
    lines.push(`file '${p}'`, `duration ${Math.max(0.001, next - f.t).toFixed(4)}`);
  });
  lines.push(`file '${path.join(tmp, `${String(frames.length - 1).padStart(5, '0')}.jpg`)}'`);
  fs.writeFileSync(path.join(tmp, 'list.txt'), lines.join('\n'));
  const outDir = path.join(PACK, dir);
  fs.mkdirSync(outDir, { recursive: true });
  const out = path.join(outDir, `${name}.mp4`);
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', path.join(tmp, 'list.txt'),
    '-vf', 'fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,format=yuv420p',
    '-c:v', 'libx264', '-crf', '16', '-preset', 'slow', '-movflags', '+faststart', out]);
  // 留一张最后画面做核对
  fs.copyFileSync(path.join(tmp, `${String(frames.length - 1).padStart(5, '0')}.jpg`), path.join(HERE, '.check', `${name}-末帧.jpg`));
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`${dir}/${name}.mp4  ${frames.length} 帧  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
}

fs.mkdirSync(path.join(HERE, '.check'), { recursive: true });
const browser = await chromium.launch({
  executablePath: CHROME,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--hide-scrollbars'],
});

// 0) 从 3D 握持原型截 C 背键版高清单品图（无标注），给开场与 3–17s 底图用
if (!ONLY.length || ONLY.includes('stills')) {
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 1100 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  await page.goto(fileUrl(path.join(PROTO, 'AI键盘-握持交互原型.html')), { waitUntil: 'load' });
  await sleep(3000);
  await page.click('#labels-toggle');
  await page.addStyleTag({ content: '.stage-note,.stage-hint,.label-lines,.model-label,.viewer-bottom{display:none!important}' });
  const canvas = page.locator('canvas:not(#draw-canvas):not(#six-view-canvas)').first();
  const shoot = async (file) => {
    const b = await canvas.boundingBox();
    // 去掉画布顶部的模式按钮条与右上角「标注」按钮
    await page.screenshot({ path: file, clip: { x: b.x + b.width * 0.18, y: b.y + 80, width: b.width * 0.64, height: b.height - 100 } });
    console.log('stills:', path.basename(file));
  };
  const views = [['finger', '正面'], ['hero', '斜侧']];
  // 默认是「结构堆叠」透视：内部主板、电池、按键占位
  const xrayDir = path.join(PACK, '04-交互原型与硬件选型/结构草案截图');
  fs.mkdirSync(xrayDir, { recursive: true });
  for (const [view, label] of views) {
    await page.$eval(`[data-view="${view}"]`, b => b.click());
    await sleep(2500);
    await shoot(path.join(xrayDir, `C背键版-3D原型结构透视-${label}.png`));
  }
  // 切到「握持检查·单独产品」：实体外观
  await page.$eval('#grip-tab', b => b.click());
  await sleep(1500);
  await page.$eval('[data-mode="product"]', b => b.click());
  const outDir = path.join(PACK, '00-首期脚本镜头/01-开场0-3s');
  fs.mkdirSync(outDir, { recursive: true });
  for (const [view, label] of views) {
    await page.$eval(`[data-view="${view}"]`, b => b.click());
    await sleep(2500);
    await shoot(path.join(outDir, `C背键版-3D原型单品-${label}.png`));
  }
  await ctx.close();
}

// 1) V0.3 鼠标+语音交互原型：「跟着体验一遍」——滚动、两次圈选、关系箭头、按住说话，停在确认发送前
await record(browser, {
  name: '交互原型-圈选说话确认-自动演示', dir: '04-交互原型与硬件选型/录屏',
  url: fileUrl(path.join(PROTO, 'AI键盘-鼠标语音交互原型.html')),
  act: async page => {
    await sleep(1200);
    await page.click('#demo');
    await sleep(1500);
    for (let i = 0; i < 40; i++) {
      const txt = await page.textContent('#demo');
      if (txt.includes('跟着体验一遍')) break;
      await sleep(500);
    }
    await sleep(3000);
  },
});

// 2) 握持交互原型（C 背键版 3D）：交互演示页「演示一遍」——选择、圈画、语音、居中
await record(browser, {
  name: '3D握持原型-交互演示一遍', dir: '04-交互原型与硬件选型/录屏',
  url: fileUrl(path.join(PROTO, 'AI键盘-握持交互原型.html')),
  act: async page => {
    await sleep(2500);
    await page.click('#interaction-tab');
    await sleep(1200);
    await page.click('#play-demo');
    await sleep(16000);
  },
});

// 3) 握持交互原型：产品自动旋转（可做开场产品转台 / 3–17s「方案缓缓旋转」的原方案）
await record(browser, {
  name: '3D握持原型-产品自动旋转', dir: '04-交互原型与硬件选型/录屏',
  url: fileUrl(path.join(PROTO, 'AI键盘-握持交互原型.html')),
  act: async page => {
    await sleep(2500);
    await page.click('#auto-rotate');
    await sleep(14000);
  },
});

// 4) 灵动岛 POC：「完整演示」五个场景
await record(browser, {
  name: '灵动岛POC-完整演示', dir: '04-交互原型与硬件选型/录屏',
  url: fileUrl(path.join(PROTO, 'AI键盘-灵动岛POC演示.html')),
  act: async page => {
    await sleep(1000);
    await page.click('#playAll');
    await sleep(2000);
    for (let i = 0; i < 180; i++) {
      if (await page.isHidden('#stopDemo')) break;
      await sleep(500);
    }
    await sleep(2000);
  },
});

// 5) 实机上位机：虚拟手柄（模拟数据）——状态、四键、陀螺仪曲线
const shellBrowser = await chromium.launch({ executablePath: SHELL, args: ['--hide-scrollbars'] });
await record(shellBrowser, {
  name: '网页上位机-虚拟手柄模拟数据', dir: '07-固件与网页上位机/录屏',
  url: fileUrl(path.join(PROTO, 'AI键盘-实机上位机.html')),
  act: async page => {
    await sleep(1000);
    await page.click('#useSim');
    await sleep(12000);
  },
});
await shellBrowser.close();

// 6) 3–17s 用的「输入框越写越长」示意录屏（本任务自制的模拟界面，不是任何真实 AI 产品）
await record(browser, {
  name: '输入框越写越长-示意录屏', dir: '00-首期脚本镜头/02-改一点亿点3-17s',
  url: fileUrl(path.join(HERE, 'mock-prompt.html')) + '?img=' +
    encodeURIComponent(fileUrl(path.join(PACK, '00-首期脚本镜头/01-开场0-3s/C背键版-3D原型单品-正面.png'))),
  act: async page => {
    await page.evaluate(() => window.play && window.play());
    await page.waitForFunction(() => window.__done === true, null, { timeout: 60000 });
    await sleep(1500);
  },
});

// 7) ESP32-S3 硬件选型工作台：逐节截图 + 慢速滚动录屏（25–50s「ESP32-S3 元器件选型」）
const SELECT = path.join(ROOT, 'AI键盘-ESP32S3-硬件选型方案.html');
if (!ONLY.length || ONLY.includes('选型截图')) {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  await page.goto(fileUrl(SELECT), { waitUntil: 'domcontentloaded', timeout: 120000 });
  await sleep(3000);
  const outDir = path.join(PACK, '04-交互原型与硬件选型/选型页截图');
  fs.mkdirSync(outDir, { recursive: true });
  await page.screenshot({ path: path.join(outDir, '选型-00-首屏.png') });
  const heads = await page.$$eval('h2', hs => hs.map(h => h.textContent.trim().replace(/[，。\s]+/g, '').slice(0, 14)));
  for (let i = 0; i < heads.length; i++) {
    await page.$$eval('h2', (hs, k) => hs[k].scrollIntoView({ block: 'start' }), i);
    await page.evaluate(() => window.scrollBy(0, -40));
    await sleep(900);
    await page.screenshot({ path: path.join(outDir, `选型-${String(i + 1).padStart(2, '0')}-${heads[i]}.png`) });
  }
  console.log(`选型页截图 ${heads.length + 1} 张`);
  await ctx.close();
}
await record(browser, {
  name: 'ESP32-S3硬件选型页-滚动浏览', dir: '04-交互原型与硬件选型/录屏', url: fileUrl(SELECT),
  act: async page => {
    await sleep(1500);
    const H = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    const steps = 600;
    for (let i = 0; i <= steps; i++) {
      await page.evaluate(y => window.scrollTo(0, y), Math.round(H * i / steps));
      await sleep(30);
    }
    await sleep(1500);
  },
});

await browser.close();
