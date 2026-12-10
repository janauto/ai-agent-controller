// 启动与装配：建 api / 状态机 / 视图 / HUD / 设置，接上设备侧模块（录音、圈选、输入）。
// 设备模块用动态 import：哪个坏了只影响它那块功能，界面照常起来，并在 HUD 上说清楚。

import { createApi, isAbort } from './api.js';
import { Flow, displayedVersionId, versionOf, versionLabel } from './flow.js';
import { View } from './view.js';
import { Hud } from './hud.js';
import { Settings } from './settings.js';

const $ = (s) => document.querySelector(s);

async function loadDevices() {
  const names = ['recorder', 'mic', 'lasso', 'input'];
  const res = await Promise.allSettled(names.map((n) => import(`./${n}.js`)));
  const mods = {};
  const broken = [];
  res.forEach((r, i) => {
    if (r.status === 'fulfilled') mods[names[i]] = r.value;
    else { broken.push(names[i]); console.error(`[工作台] ${names[i]}.js 加载失败`, r.reason); }
  });
  return { mods, broken };
}

// ---------- 浏览器小工具 ----------
function loadImage(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.decoding = 'async';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('图片读不出来'));
    img.src = url;
  });
}
function makeCanvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}

const clipboard = {
  async writeText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return; }
    } catch { /* 退回老办法 */ }
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    if (!ok) throw new Error('浏览器不让写剪贴板');
  },
};

function readFileAsDataURL(file) {
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve(String(fr.result));
    fr.onerror = () => reject(new Error('文件读不出来'));
    fr.readAsDataURL(file);
  });
}

// 太大的图先缩到长边 2048、转 JPEG，免得上传慢、改图贵
async function prepareImport(file) {
  const raw = await readFileAsDataURL(file);
  const img = await loadImage(raw);
  const maxSide = 2048;
  const big = Math.max(img.naturalWidth, img.naturalHeight);
  if (big <= maxSide && file.size <= 6 * 1024 * 1024 && /^image\/(png|jpeg)$/.test(file.type)) return raw;
  const k = Math.min(1, maxSide / big);
  const c = makeCanvas(Math.round(img.naturalWidth * k), Math.round(img.naturalHeight * k));
  const g = c.getContext('2d');
  g.fillStyle = '#ffffff';
  g.fillRect(0, 0, c.width, c.height);
  g.drawImage(img, 0, 0, c.width, c.height);
  return c.toDataURL('image/jpeg', 0.92);
}

async function boot() {
  const api = createApi();
  const hud = new Hud($('#hud'));
  const { mods, broken } = await loadDevices();

  let flow = null;
  // ---- 圈选层 ----
  let lasso = null;
  if (mods.lasso && mods.lasso.Lasso) {
    try {
      lasso = new mods.lasso.Lasso($('#lasso-layer'), {
        onChange: () => flow && flow.onLassoChange(),
        onBegin: () => flow && flow.onLassoBegin(),
        onEnd: (valid) => flow && flow.onLassoEnd(valid),
      });
    } catch (e) { console.error(e); broken.push('lasso'); }
  }
  // ---- 录音 ----
  let recorder = null;
  if (mods.recorder && mods.recorder.Recorder) {
    try { recorder = new mods.recorder.Recorder({ onLevel: (v) => hud.level(v) }); } catch (e) { console.error(e); broken.push('recorder'); }
  }
  const listMics = mods.recorder && mods.recorder.listMics;
  const pickMic = mods.mic && mods.mic.pickMic;
  const describeMics = mods.mic && mods.mic.describeMics;

  // 严格圈选：新图按蒙版贴回旧图（只换圈内）
  async function composite(baseImg, newUrl, mask) {
    const top = await loadImage(newUrl);
    let canvas;
    if (mods.lasso && mods.lasso.compositeWithMask) {
      canvas = mods.lasso.compositeWithMask(baseImg, top, mask, makeCanvas);
    } else {
      const w = baseImg.naturalWidth; const h = baseImg.naturalHeight;
      canvas = makeCanvas(w, h);
      const tmp = makeCanvas(w, h);
      const t = tmp.getContext('2d');
      t.drawImage(top, 0, 0, w, h);
      t.globalCompositeOperation = 'destination-in';
      t.drawImage(mask, 0, 0, w, h);
      const g = canvas.getContext('2d');
      g.drawImage(baseImg, 0, 0, w, h);
      g.drawImage(tmp, 0, 0);
    }
    return canvas.toDataURL('image/jpeg', 0.92);
  }

  flow = new Flow({
    api, recorder, lasso, clipboard, loadImage, composite,
    listMics: listMics ? () => listMics() : null,
    pickMic,
    storage: (() => { try { return window.localStorage; } catch { return null; } })(),
  });

  // ---- 设置抽屉 ----
  let settings = null;
  let router = null;

  // ---- 动作（键盘 / 手柄 / 屏幕按钮最终都调这些） ----
  const blocked = () => (settings && settings.isOpen) || flow.state.welcome || flow.state.boot !== 'ready';
  const guard = (fn) => (...a) => (blocked() ? undefined : fn(...a));
  function toggleFullscreen() {
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    else document.documentElement.requestFullscreen({ navigationUI: 'hide' }).catch((e) => flow.notice('浏览器不让全屏：' + e.message, 'warn'));
  }
  const actions = {
    talkDown: guard(() => flow.talkDown()),
    talkUp: () => flow.talkUp(),
    execute: guard(() => flow.execute()),
    cancel: () => {
      if (settings && settings.isOpen) { settings.close(); return undefined; }
      if (flow.state.welcome) return undefined;
      return flow.cancel();
    },
    lassoDown: guard(() => flow.lassoDown()),
    lassoUp: () => flow.lassoUp(),
    cycle: guard(() => flow.cycleTarget()),
    compareDown: guard(() => flow.compareDown()),
    compareUp: () => flow.compareUp(),
    setStage: guard((n) => flow.setStage(n)),
    toggleFullscreen,
    toggleCues: guard(() => flow.toggleCues()),
    openSettings: () => { if (!flow.state.welcome && flow.state.boot === 'ready') settings.toggle(); },
  };

  if (mods.input && mods.input.InputRouter) {
    try {
      router = new mods.input.InputRouter({
        getConfig: () => flow.state.config || {},
        actions,
        onKey: ({ label, down }) => { if (down && label) hud.key(label); },
      });
      flow.d.router = router;
      // 接管手柄麦克风统一由 InputRouter 的 autoClaim 负责（连上 / 重连时），这里只同步状态
      router.onHandleState((h) => { flow.setHandle(h); });
      router.attach(window);
      flow.setHandle(router.handle);
    } catch (e) { console.error(e); broken.push('input'); router = null; }
  }

  settings = new Settings({ flow, api, router, listMics, describeMics });

  // ---- 菜单栏助手（AI品胜手柄助手）：报告页面在不在前台 / 是否接管手柄 ----
  // 助手在线时：页面在前台或接管着 → 助手让路；页面在后台且没接管 → 手柄键归助手，页面不接（见 input.js onHandleKey）
  let presenceBusy = false;
  async function reportPresence() {
    if (presenceBusy) return;
    presenceBusy = true;
    try {
      const h = router ? router.handle : {};
      const focused = !document.hidden && document.hasFocus();
      const r = await api.presence({ focused, claimed: !!h.claimed, connected: !!h.connected });
      if (router) router.helperOnline = !!(r && r.helper && r.helper.online);
    } catch {
      if (router) router.helperOnline = false; // 服务连不上：助手那边也会以为页面不在，各管各的
    } finally { presenceBusy = false; }
  }
  setInterval(reportPresence, 1000);
  for (const ev of ['focus', 'blur']) window.addEventListener(ev, reportPresence);
  document.addEventListener('visibilitychange', reportPresence);
  reportPresence();

  // ---- 导入 / 导出图片 ----
  const fileImage = $('#file-image');
  async function importFile(file) {
    if (!file) return;
    if (!/^image\//.test(file.type)) { flow.notice('只能导入图片', 'warn'); return; }
    if (blocked()) return;
    try {
      flow.notice('正在导入…', 'info', 1500);
      const dataUrl = await prepareImport(file);
      await flow.importImage(dataUrl, file.name);
    } catch (e) {
      if (!isAbort(e)) flow.notice('导入失败：' + (e.message || e), 'error', 3200);
    }
  }
  fileImage.addEventListener('change', () => { const f = fileImage.files && fileImage.files[0]; fileImage.value = ''; importFile(f); });

  function exportImage() {
    const s = flow.state;
    const id = displayedVersionId(s);
    const v = versionOf(s.session, id);
    if (!v) { flow.notice('还没有图可以导出', 'info'); return; }
    const comp = s.composites[id];
    const url = comp || v.url;
    const ext = comp ? 'jpg' : (/\.(png|jpe?g|webp)$/i.exec(v.url || '') || [, 'png'])[1];
    const a = document.createElement('a');
    a.href = url;
    a.download = `AI品胜手柄-${versionLabel(s.session, id) || 'v'}${comp ? '-严格圈选' : ''}.${ext}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    flow.notice(`已导出 ${versionLabel(s.session, id)}`, 'ok');
  }

  // ---- 屏幕上的按钮 ----
  const view = new View({
    lasso,
    handlers: {
      setStage: (n) => actions.setStage(n),
      talkDown: () => actions.talkDown(),
      talkUp: () => actions.talkUp(),
      execute: () => actions.execute(),
      cancel: () => actions.cancel(),
      copy: guard(() => flow.copyPrompt()),
      dispatch: guard(() => flow.dispatch()),
      selectTarget: (id) => flow.selectTarget(id),
      cue: guard((cue) => {
        const l = lasso;
        if (cue.needsLasso && !(l && l.hasShape)) {
          flow.notice(flow.state.session.currentId ? '先在图上圈出要改的地方，再点这张卡' : '先有一张图，圈出来再点这张卡', 'warn', 3000);
          return;
        }
        flow.runUtterance(cue.text, { source: 'cue' });
      }),
      type: guard((text) => flow.runUtterance(text, { source: 'typed' })),
      browse: guard((id) => flow.browse(id)),
      adopt: guard(() => flow.adopt(flow.state.browseId || flow.state.candidateId)),
      reject: guard(() => flow.reject()),
      exitBrowse: () => flow.exitBrowse(),
      compareDown: () => actions.compareDown(),
      compareUp: () => actions.compareUp(),
      pickImage: guard(() => fileImage.click()),
      dropFile: (f) => importFile(f),
      export: () => exportImage(),
      settings: () => actions.openSettings(),
      fullscreen: () => toggleFullscreen(),
      retry: () => flow.boot(),
      toast: (text, tone) => flow.notice(text, tone),
    },
  });

  // ---- 渲染：一帧最多一次 ----
  let queued = false;
  const paint = () => {
    queued = false;
    const s = flow.state;
    try { view.render(s); } catch (e) { console.error('[view]', e); }
    try { hud.render(s); } catch (e) { console.error('[hud]', e); }
    try { settings.render(s); } catch (e) { console.error('[settings]', e); }
  };
  flow.subscribe(() => {
    if (queued) return;
    queued = true;
    if (document.hidden) setTimeout(paint, 0); else requestAnimationFrame(paint);
  });

  // 意外错误别静默：HUD 上说一声
  window.addEventListener('unhandledrejection', (e) => {
    const err = e.reason;
    if (isAbort(err)) { e.preventDefault(); return; }
    console.error(err);
    flow.notice('出了点意外：' + ((err && err.message) || err), 'error', 3200);
  });
  document.addEventListener('fullscreenchange', () => document.body.classList.toggle('fullscreen', !!document.fullscreenElement));

  // 调试入口（控制台里 daimao.flow.state 看状态）
  window.daimao = { flow, router, lasso, recorder, api, settings };

  await flow.boot();
  paint();
  if (broken.length) {
    const what = { recorder: '录音', mic: '麦克风选择', lasso: '圈选', input: '键盘 / 手柄' };
    flow.notice(`有模块没加载上：${[...new Set(broken)].map((x) => what[x] || x).join('、')}（其它功能照常）`, 'error', 5000);
  }
}

boot().catch((e) => {
  console.error(e);
  const el = document.getElementById('boot');
  if (el) el.innerHTML = `<div class="boot-card"><div class="boot-mark warn"></div><h2>启动出错</h2><p>${String(e && e.message || e).replace(/[<>&]/g, '')}</p></div>`;
});
