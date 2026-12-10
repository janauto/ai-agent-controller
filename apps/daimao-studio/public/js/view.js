// 渲染层：只读 flow.state，把它画到 index.html 的骨架上。所有点击都转给 handlers（main.js 再交给 flow）。
// 不写任何业务状态；纯视觉的东西（打字机、计时刷新、拖拽高亮）留在这里。

import { STAGES, stageInfo, flowSteps, STEP_LABELS, TAGS, keyHints, firstKeyName } from './cues.js';
import {
  availableTargets, resolveTool, baseVersionId, displayedVersionId, compareTargetId, versionOf, versionLabel, fmtSec,
  executeStep, cancelStep, BUSY_PHASES,
} from './flow.js';

const $ = (sel, root = document) => root.querySelector(sel);
function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// 画布上的候选 / 回看横幅（纯函数，Node 下可测）。
// 键帽只在「按这个键真的会做这件事」时才画（F9：按 executeStep / cancelStep 的结果来）；按钮本身一直可点。
// 忙碌相位（在听 / 翻译 / 派活中）按钮一律 disabled（F1：和 flow 的忙碌守卫一致）。
export function bannerHtml(s) {
  if (!s || (!s.browseId && !s.candidateId)) return '';
  const sess = s.session;
  const keys = (s.config && s.config.keys) || {};
  const ex = esc(firstKeyName(keys, 'execute') || '回车');
  const ca = esc(firstKeyName(keys, 'cancel') || 'Esc');
  const cp = esc(firstKeyName(keys, 'compare') || 'C');
  const act = executeStep(s);
  const cs = cancelStep(s, { lassoHas: !!(s.lasso && s.lasso.has), lassoDrawing: !!(s.lasso && s.lasso.drawing) });
  const dis = BUSY_PHASES.includes(s.phase) ? ' disabled' : '';
  const kbd = (on, k) => (on ? `<kbd>${k}</kbd>` : '');
  if (s.browseId) {
    return `<span class="bn-t">正在回看 <em>${esc(versionLabel(sess, s.browseId))}</em></span>
        <button class="bn-b gold" data-act="adopt"${dis}>${kbd(act === 'adopt-browse', ex)}切回这一版</button>
        <button class="bn-b" data-act="back"${dis}>${kbd(cs === 'exit-browse', ca)}回到当前</button>`;
  }
  return `<span class="bn-t">新版本 <em>${esc(versionLabel(sess, s.candidateId))}</em></span>
        <button class="bn-b gold" data-act="adopt"${dis}>${kbd(act === 'adopt', ex)}采用</button>
        <button class="bn-b" data-act="reject"${dis}>${kbd(cs === 'reject', ca)}退回</button>
        <span class="bn-s">按住 <kbd>${cp}</kbd> 看原图</span>`;
}

// 「派活 / 再派一次」和「复制」两个按钮里的内容（纯函数，Node 下可测）。
// 键帽和横幅同一条规矩（F9）：按执行键真的会做这件事才画——第 2–5 档 executeStep 是 'dispatch' 才给派活按钮画，
// 第 1 档是 'copy' 才给复制按钮画。候选（执行键＝采用）、回看（执行键＝切回）、已派过、忙碌时都不画，
// 按钮照样能点（能不能点由 renderDispatchRow 的 disabled 管）。act 一起返回，给重绘签名用。
export function actionButtonsHtml(s) {
  const st = stageInfo(s && s.stage);
  const keys = (s && s.config && s.config.keys) || {};
  const ex = esc(firstKeyName(keys, 'execute') || '回车');
  const act = executeStep(s);
  const kbd = (on) => (on ? `<kbd>${ex}</kbd>` : '');
  const label = s.phase === 'dispatching' ? '派活中…' : s.dispatched ? '再派一次' : '派活';
  return {
    act,
    dispatch: `<span>${label}</span>${kbd(st.dispatch && act === 'dispatch')}`,
    copy: `<span>复制</span>${kbd(!st.dispatch && act === 'copy')}`,
  };
}

// 原话卡右上角的来源。录屏模式下不露「提词卡」（script F3）
export function utterSourceLabel(source, { recordingMode = false } = {}) {
  if (source === 'cue') return recordingMode ? '' : '提词卡';
  return { voice: '语音', typed: '打字', sample: '示例语音' }[source] || '';
}

// 原话卡还没有话时的提示（纯函数，Node 下可测）。
// 「或者点下面的提词卡」只在提词卡真的露着、又不在录屏时说：录屏画面里不能露出「提词卡」（script F3），
// 提词卡藏起来了也别让人去点看不见的东西。
export function saidEmptyHtml(s) {
  const ph = s && s.phase;
  if (ph === 'listening') return '<span class="listening-dots"><i></i><i></i><i></i></span> 说吧，我在听';
  if (ph === 'transcribing') return '听懂中…';
  const ui = (s && s.config && s.config.ui) || {};
  const keys = (s && s.config && s.config.keys) || {};
  const talk = `按住 <kbd>${esc(firstKeyName(keys, 'talk') || '空格')}</kbd> 说一句话`;
  return s && s.cuesVisible && !ui.recordingMode ? `${talk}，或者点下面的提词卡` : talk;
}

// 逐字出现：文字一到就排队，按「积压越多越快」的节奏吐字，每个字带一次微光
class Typewriter {
  constructor(el, { onProgress } = {}) {
    this.el = el; this.target = ''; this.shown = 0; this.raf = 0; this.last = 0; this.onProgress = onProgress;
  }
  get busy() { return this.shown < this.target.length; }
  set(text) {
    text = text || '';
    if (text === this.target) return;
    const prefix = this.target.slice(0, this.shown);
    if (!text.startsWith(prefix)) { this.el.textContent = ''; this.shown = 0; }
    this.target = text;
    if (!text) { this.el.textContent = ''; this.shown = 0; }
    this.kick();
  }
  instant(text) {
    this.target = text || ''; this.shown = this.target.length; this.el.textContent = this.target;
  }
  kick() { if (!this.raf) this.raf = requestAnimationFrame((t) => this.step(t)); }
  step(t) {
    this.raf = 0;
    const backlog = this.target.length - this.shown;
    if (backlog <= 0) { this.onProgress && this.onProgress(false); return; }
    const dt = this.last ? Math.min(100, t - this.last) : 16;
    this.last = t;
    const rate = 38 + backlog * 4; // 字/秒
    this.carry = (this.carry || 0) + (rate * dt) / 1000;
    const n = Math.min(backlog, Math.max(1, Math.floor(this.carry)));
    this.carry -= n;
    const frag = document.createDocumentFragment();
    for (let i = 0; i < n; i++) {
      const sp = document.createElement('span');
      sp.className = 'ch';
      sp.textContent = this.target[this.shown + i];
      frag.appendChild(sp);
    }
    this.el.appendChild(frag);
    this.shown += n;
    this.onProgress && this.onProgress(true);
    this.raf = requestAnimationFrame((tt) => this.step(tt));
  }
}

export class View {
  // handlers: setStage, talkDown, talkUp, execute, copy, dispatch, selectTarget, cue, type, browse, adopt, reject,
  //           compareDown, compareUp, pickImage, dropFile, export, settings, fullscreen, newSession
  constructor({ lasso = null, handlers = {} } = {}) {
    this.h = handlers;
    this.lasso = lasso;
    this.s = null;
    this.cache = {};
    this.imgRect = null;
    this.displayedUrl = '';
    this.el = {
      body: document.body,
      stages: $('#stages'),
      status: $('#status'),
      said: $('#said-text'), saidCard: $('#card-said'), saidSrc: $('#said-src'), saidEmpty: $('#said-empty'),
      typeBox: $('#type-box'), typeInput: $('#type-input'),
      promptCard: $('#card-prompt'), tag: $('#tag'), promptText: $('#prompt-text'), promptMeta: $('#prompt-meta'),
      promptEmpty: $('#prompt-empty'), reuse: $('#reuse'),
      target: $('#target'), targetWrap: $('#target-wrap'), btnCopy: $('#btn-copy'), btnDispatch: $('#btn-dispatch'),
      talk: $('#talk-btn'), talkKey: $('#talk-key'),
      canvasCol: $('#col-canvas'), canvas: $('#canvas'), art: $('#art'), lassoLayer: $('#lasso-layer'),
      empty: $('#canvas-empty'), badge: $('#canvas-badge'), veil: $('#busy-veil'), drop: $('#drop-veil'), banner: $('#banner'),
      versions: $('#versions'), exportBtn: $('#btn-export'),
      flowbar: $('#flowbar'), hints: $('#hints'), cues: $('#cues'),
      offline: $('#offline'), boot: $('#boot'),
    };
    this.tw = new Typewriter(this.el.promptText, { onProgress: (on) => this.el.promptCard.classList.toggle('typing', on || !!(this.s && this.s.streaming)) });
    this.buildStatic();
    this.bind();
    this.timer = setInterval(() => this.tickTimers(), 100);
  }

  // ---------- 一次性骨架 ----------
  buildStatic() {
    this.el.stages.innerHTML = STAGES.map((s) => `
      <button class="stage-btn" data-stage="${s.n}" title="${esc(s.segment)} · ${esc(s.shots)}（数字键 ${s.n}）">
        <b>${s.n}</b><span>${esc(s.name)}</span>
      </button>`).join('');
  }

  bind() {
    const h = this.h;
    this.el.stages.addEventListener('click', (e) => {
      const b = e.target.closest('[data-stage]');
      if (b) h.setStage && h.setStage(Number(b.dataset.stage));
    });
    // 大「按住说话」按钮：指针按下 = 输入键按下
    const talk = this.el.talk;
    let talkPointer = null;
    talk.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      talkPointer = e.pointerId;
      try { talk.setPointerCapture(e.pointerId); } catch { /* ignore */ }
      h.talkDown && h.talkDown();
    });
    const up = (e) => {
      if (talkPointer === null || (e.pointerId !== undefined && e.pointerId !== talkPointer)) return;
      talkPointer = null;
      h.talkUp && h.talkUp();
    };
    talk.addEventListener('pointerup', up);
    talk.addEventListener('pointercancel', up);
    talk.addEventListener('lostpointercapture', up);
    talk.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') e.preventDefault(); });

    this.el.btnCopy.addEventListener('click', () => h.copy && h.copy());
    this.el.btnDispatch.addEventListener('click', () => h.dispatch && h.dispatch());
    // 选完就让下拉框失焦：焦点留在 <select> 上时键盘快捷键（空格、回车…）全被它吃掉（DEV-4）
    this.el.target.addEventListener('change', () => {
      h.selectTarget && h.selectTarget(this.el.target.value);
      this.el.target.blur();
    });
    this.el.typeBox.addEventListener('submit', (e) => {
      e.preventDefault();
      const v = this.el.typeInput.value.trim();
      if (!v) return;
      this.el.typeInput.value = '';
      this.el.typeInput.blur();
      h.type && h.type(v);
    });
    this.el.cues.addEventListener('click', (e) => {
      const b = e.target.closest('[data-cue]');
      if (!b) return;
      const st = stageInfo(this.s && this.s.stage);
      const cue = st.cues[Number(b.dataset.cue)];
      if (cue) h.cue && h.cue(cue);
    });
    this.el.versions.addEventListener('click', (e) => {
      const b = e.target.closest('[data-vid]');
      if (b) h.browse && h.browse(b.dataset.vid);
    });
    this.el.banner.addEventListener('click', (e) => {
      const b = e.target.closest('[data-act]');
      if (!b) return;
      const act = b.dataset.act;
      if (act === 'adopt') h.adopt && h.adopt();
      else if (act === 'reject') h.reject && h.reject();
      else if (act === 'back') h.exitBrowse && h.exitBrowse();
    });
    // 按住「对比」按钮 = 按住 C
    const cmp = $('#btn-compare');
    if (cmp) {
      cmp.addEventListener('pointerdown', (e) => { e.preventDefault(); try { cmp.setPointerCapture(e.pointerId); } catch { /* ignore */ } h.compareDown && h.compareDown(); });
      const cu = () => h.compareUp && h.compareUp();
      cmp.addEventListener('pointerup', cu); cmp.addEventListener('pointercancel', cu); cmp.addEventListener('lostpointercapture', cu);
    }
    this.el.exportBtn.addEventListener('click', () => h.export && h.export());
    $('#btn-pick').addEventListener('click', () => h.pickImage && h.pickImage());
    $('#btn-settings').addEventListener('click', () => h.settings && h.settings());
    $('#btn-full').addEventListener('click', () => h.fullscreen && h.fullscreen());

    // 拖图进来
    let depth = 0;
    const isFile = (e) => Array.from((e.dataTransfer && e.dataTransfer.types) || []).includes('Files');
    window.addEventListener('dragenter', (e) => {
      if (!isFile(e)) return;
      e.preventDefault();
      depth++;
      this.el.body.classList.add('dragging');
    });
    window.addEventListener('dragover', (e) => { if (isFile(e)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; } });
    window.addEventListener('dragleave', (e) => {
      if (!isFile(e)) return;
      depth = Math.max(0, depth - 1);
      if (!depth) this.el.body.classList.remove('dragging');
    });
    window.addEventListener('drop', (e) => {
      if (!isFile(e)) return;
      e.preventDefault();
      depth = 0;
      this.el.body.classList.remove('dragging');
      const f = Array.from(e.dataTransfer.files || []).find((x) => /^image\//.test(x.type));
      if (f) h.dropFile && h.dropFile(f);
      else h.toast && h.toast('只能拖图片进来', 'warn');
    });

    // 画布尺寸变化 → 重新算图片的显示区域，并告诉圈选层
    this.ro = new ResizeObserver(() => this.layoutImage());
    this.ro.observe(this.el.canvas);
    this.el.art.addEventListener('load', () => this.layoutImage());
  }

  // ---------- 主渲染 ----------
  render(s) {
    this.s = s;
    const b = this.el.body;
    const cfg = s.config || {};
    const ui = cfg.ui || {};
    const st = stageInfo(s.stage);
    b.dataset.stage = String(st.n);
    b.dataset.phase = s.phase;
    b.dataset.boot = s.boot;
    b.classList.toggle('rec', !!ui.recordingMode);
    b.classList.toggle('show-cues', !!s.cuesVisible);
    b.classList.toggle('offline', !s.online);
    b.classList.toggle('comparing', !!s.compare);
    b.classList.toggle('has-lasso', !!(s.lasso && (s.lasso.has || s.lasso.drawing)));
    document.documentElement.style.setProperty('--fs', String(Math.min(1.6, Math.max(0.7, Number(ui.fontScale) || 1)) * (ui.recordingMode ? 1.15 : 1)));

    this.renderBoot(s);
    this.renderStages(s);
    this.renderStatus(s);
    this.renderSaid(s);
    this.renderPrompt(s);
    this.renderDispatchRow(s);
    this.renderTalk(s);
    this.renderCanvas(s);
    this.renderVersions(s);
    this.renderFlow(s);
    this.renderBottom(s);
  }

  changed(key, val) {
    if (this.cache[key] === val) return false;
    this.cache[key] = val;
    return true;
  }

  renderBoot(s) {
    const el = this.el.boot;
    if (!el) return;
    if (!this.changed('boot', s.boot + '|' + s.bootError)) return;
    el.hidden = s.boot === 'ready';
    if (s.boot === 'loading') el.innerHTML = `<div class="boot-card"><div class="boot-mark"></div><p>正在连本机服务…</p></div>`;
    else if (s.boot === 'offline') el.innerHTML = `<div class="boot-card"><div class="boot-mark warn"></div><h2>本机服务没开</h2><p>双击「启动AI品胜手柄工作台.command」，或在终端运行 <code>npm start</code>。<br>服务起来后这里会自动连上。</p></div>`;
    else if (s.boot === 'error') el.innerHTML = `<div class="boot-card"><div class="boot-mark warn"></div><h2>启动出错</h2><p>${esc(s.bootError)}</p><button class="btn" onclick="location.reload()">刷新</button></div>`;
  }

  renderStages(s) {
    if (!this.changed('stage', s.stage)) return;
    this.el.stages.querySelectorAll('.stage-btn').forEach((btn) => {
      const on = Number(btn.dataset.stage) === s.stage;
      btn.classList.toggle('on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  renderStatus(s) {
    const k = s.keys && s.keys.dashscope;
    const chk = s.check && s.check.results;
    const keyOk = k && k.has ? (chk && chk.key && chk.key.ok === false ? 'bad' : 'ok') : 'bad';
    const mic = s.mic.ok === true ? 'ok' : s.mic.ok === false ? 'bad' : 'idle';
    const handle = s.handle.connected ? 'ok' : (s.handle.phase === 'connecting' ? 'busy' : 'idle');
    const sig = [keyOk, mic, handle, s.mic.label, s.mic.error, s.handle.name, s.handle.text, s.online].join('|');
    if (!this.changed('status', sig)) return;
    const pill = (name, cls, title) => `<span class="pill ${cls}" title="${esc(title)}"><i></i>${name}</span>`;
    this.el.status.innerHTML =
      pill('麦克风', mic, s.mic.ok === false ? s.mic.error : (s.mic.label || '按住说话时才会打开麦克风')) +
      pill('百炼', s.online ? keyOk : 'bad', !s.online ? '本机服务没开' : k && k.has ? '密钥已就绪' : '还没导入百炼密钥') +
      pill('手柄', handle, s.handle.connected ? (s.handle.name || '手柄已连接') : (s.handle.text || '手柄没连接'));
  }

  renderSaid(s) {
    const listening = s.phase === 'listening';
    const hearing = s.phase === 'transcribing';
    const rec = !!(s.config && s.config.ui && s.config.ui.recordingMode);
    const empty = saidEmptyHtml(s);
    const sig = [s.utterance, s.utterSource, listening, hearing, s.steps.listen.ms, rec, empty].join('|');
    if (!this.changed('said', sig)) return;
    const card = this.el.saidCard;
    card.classList.toggle('listening', listening);
    card.classList.toggle('hearing', hearing);
    const text = s.utterance || '';
    this.el.said.textContent = text;
    const len = [...text].length;
    card.dataset.len = len > 46 ? 'xl' : len > 24 ? 'l' : 's';
    card.classList.toggle('empty', !text);
    if (text) {
      card.classList.remove('pop'); void card.offsetWidth; card.classList.add('pop');
    }
    const src = utterSourceLabel(s.utterSource, { recordingMode: !!(s.config && s.config.ui && s.config.ui.recordingMode) });
    const ms = s.steps.listen.ms;
    this.el.saidSrc.textContent = listening ? '● 在听' : hearing ? '听懂中…' : src ? src + (ms != null && (s.utterSource === 'voice' || s.utterSource === 'sample') ? ` · 识别 ${fmtSec(ms)}` : '') : '';
    this.el.saidEmpty.innerHTML = empty;
  }

  renderPrompt(s) {
    const card = this.el.promptCard;
    const tag = s.tag || '';
    if (this.changed('tag', tag)) {
      const t = TAGS[tag];
      this.el.tag.textContent = tag ? `[${tag}]` : '';
      this.el.tag.className = 'tag' + (t ? ' t-' + t.tone : '');
      this.el.tag.title = t ? t.hint : '';
      if (tag) { this.el.tag.classList.remove('stamp'); void this.el.tag.offsetWidth; this.el.tag.classList.add('stamp'); }
    }
    this.tw.set(s.prompt || '');
    card.classList.toggle('typing', !!s.streaming || this.tw.busy);
    card.classList.toggle('streaming', !!s.streaming);
    card.classList.toggle('empty', !s.prompt && !s.streaming);
    card.classList.toggle('askback', tag === '反问');
    const len = [...(s.prompt || '')].length;
    card.dataset.len = len > 140 ? 'xl' : len > 80 ? 'l' : 's';
    const tr = s.steps.translate;
    const meta = tr.status === 'done' && tr.ms != null ? (tr.first != null ? `首字 ${fmtSec(tr.first)} · 全文 ${fmtSec(tr.ms)}` : `用时 ${fmtSec(tr.ms)}`) : (s.streaming ? '翻译中…' : '');
    if (this.changed('pmeta', meta)) this.el.promptMeta.textContent = meta;
    const reuse = s.plan && s.plan.reuse;
    if (this.changed('reuse', reuse ? reuse.text : '')) {
      this.el.reuse.hidden = !reuse;
      if (reuse) this.el.reuse.innerHTML = `<span class="reuse-k">用上一条提示词</span><span class="reuse-t">${esc(reuse.text)}</span>`;
    }
    this.el.promptEmpty.textContent = s.phase === 'translating' ? '' : '翻译好的提示词会一个字一个字出现在这里';
  }

  renderDispatchRow(s) {
    const st = stageInfo(s.stage);
    const cfg = s.config || {};
    const list = availableTargets(cfg.tools, s.stage);
    const sigOpts = list.map((t) => t.id + ':' + t.name).join(',') + '|' + s.target;
    if (this.changed('targets', sigOpts)) {
      this.el.target.innerHTML = list.map((t) => `<option value="${esc(t.id)}">${esc(t.name)}</option>`).join('');
      if (s.target) this.el.target.value = s.target;
    }
    // 编程 / 派活 时显示真正会派给谁
    let hint = '';
    if (st.dispatch && (s.tag === '编程' || s.tag === '派活')) {
      const { tool, blocked } = resolveTool({ tag: s.tag, serverTarget: s.serverTarget, targetSaid: s.targetSaid, selectedId: s.target, tools: cfg.tools, config: cfg, stage: s.stage });
      if (tool && tool.id !== s.target) hint = `→ ${tool.name}`;
      if (blocked) hint = `${blocked.name} 要第 5 档`;
    }
    this.el.targetWrap.dataset.hint = hint;
    this.el.targetWrap.hidden = !st.dispatch;
    this.el.targetWrap.classList.toggle('single', list.length <= 1);
    const busy = BUSY_PHASES.includes(s.phase);
    const can = !!(s.prompt && s.tag && !s.streaming && s.tag !== '反问');
    this.el.btnCopy.disabled = !s.prompt || s.streaming;
    this.el.btnDispatch.hidden = !st.dispatch;
    this.el.btnDispatch.disabled = !can || busy;
    // 键帽跟着 executeStep 走（候选 / 回看时回车是采用 / 切回，不画）；签名带上 act，执行键的含义一变就重画
    const b = actionButtonsHtml(s);
    if (this.changed('dlabel', b.act + '|' + b.dispatch)) this.el.btnDispatch.innerHTML = b.dispatch;
    if (this.changed('clabel', b.act + '|' + b.copy)) this.el.btnCopy.innerHTML = b.copy;
    this.el.btnCopy.classList.toggle('btn-gold', !st.dispatch);
  }

  renderTalk(s) {
    const keys = (s.config && s.config.keys) || {};
    const name = firstKeyName(keys, 'talk') || '空格';
    if (this.changed('talkkey', name)) this.el.talkKey.textContent = name;
    this.el.talk.classList.toggle('on', s.phase === 'listening');
    this.el.talk.classList.toggle('busy', s.phase === 'transcribing');
  }

  // ---------- 画布 ----------
  renderCanvas(s) {
    const st = stageInfo(s.stage);
    if (!st.canvas) return;
    const sess = s.session;
    const baseId = baseVersionId(s);
    const showId = displayedVersionId(s);
    const v = versionOf(sess, showId);
    const url = v ? (s.composites[v.id] || v.url) : '';
    const empty = !v;
    this.el.canvas.classList.toggle('empty', empty);
    this.el.empty.hidden = !empty;
    if (url !== this.displayedUrl) this.swapImage(url);
    // 圈选层只在显示「底图」时出现（对比时藏起来但不清掉）
    this.el.lassoLayer.classList.toggle('dim', !!s.compare || showId !== baseId);

    // 角标
    let badge = '';
    if (v) {
      const lb = versionLabel(sess, v.id);
      if (s.compare) badge = `<b>对比</b> ${lb}${v.id === sess.currentId ? ' · 当前版' : ' · 上一版'}`;
      else if (s.browseId) badge = `<b>回看</b> ${lb}`;
      else if (s.candidateId === v.id) badge = `<b class="mint">候选</b> ${lb}`;
      else badge = `${lb} · 当前`;
      if (s.composites[v.id] && !s.compare) badge += ' · 严格圈选';
      if (v.kind === 'import') badge += ' · 导入';
    }
    if (this.changed('badge', badge)) { this.el.badge.innerHTML = badge; this.el.badge.hidden = !badge; }

    // 横幅：候选 / 回看
    const banner = bannerHtml(s);
    if (this.changed('banner', banner)) {
      this.el.banner.innerHTML = banner;
      this.el.banner.hidden = !banner;
      // 只在换了一条横幅（另一版候选 / 回看）时弹入；键帽、disabled 随相位变化不重播动画
      const who = s.browseId ? 'b:' + s.browseId : s.candidateId ? 'c:' + s.candidateId : '';
      if (this.changed('bannerWho', who) && banner) { this.el.banner.classList.remove('in'); void this.el.banner.offsetWidth; this.el.banner.classList.add('in'); }
    }

    // 忙碌罩：生图 / 改图时
    const making = s.phase === 'dispatching' && s.plan && s.plan.kind !== 'deliver';
    this.el.canvas.classList.toggle('making', !!making);
    if (this.changed('veil', making ? s.plan.kind + (s.plan.toolName || '') : '')) {
      this.el.veil.hidden = !making;
      if (making) this.el.veil.innerHTML = `<div class="veil-in"><span class="spinner gold"></span><span>${s.plan.kind === 'edit' ? '改图中' : '生图中'} · ${esc(s.plan.toolName || '')}</span><span class="veil-t" data-make-timer></span></div>`;
    }
    this.el.exportBtn.disabled = !v;
  }

  swapImage(url) {
    this.displayedUrl = url;
    const art = this.el.art;
    if (!url) {
      art.removeAttribute('src');
      art.hidden = true;
      this.layoutImage();
      return;
    }
    const pre = new Image();
    pre.decoding = 'async';
    pre.onload = () => {
      if (this.displayedUrl !== url) return;
      art.src = url;
      art.hidden = false;
      art.classList.remove('enter'); void art.offsetWidth; art.classList.add('enter');
      this.layoutImage();
    };
    pre.onerror = () => {
      if (this.displayedUrl !== url) return;
      art.hidden = true;
      this.h.toast && this.h.toast('这张图读不出来（可能被删了）', 'warn');
    };
    pre.src = url;
  }

  // contain 居中：算出图片实际显示区域，图片元素和圈选层共用这一个矩形
  layoutImage() {
    const box = this.el.canvas.getBoundingClientRect();
    const art = this.el.art;
    const W = box.width; const H = box.height;
    let rect = null;
    if (!art.hidden && art.naturalWidth && W > 0 && H > 0) {
      const pad = Math.round(Math.min(W, H) * 0.035);
      const aw = W - pad * 2; const ah = H - pad * 2;
      const k = Math.min(aw / art.naturalWidth, ah / art.naturalHeight);
      const w = Math.round(art.naturalWidth * k); const hgt = Math.round(art.naturalHeight * k);
      rect = { left: Math.round((W - w) / 2), top: Math.round((H - hgt) / 2), width: w, height: hgt };
      Object.assign(art.style, { left: rect.left + 'px', top: rect.top + 'px', width: rect.width + 'px', height: rect.height + 'px' });
    }
    this.imgRect = rect;
    if (this.lasso) {
      try { this.lasso.setImageRect(rect); this.lasso.redraw(); } catch (e) { console.error(e); }
    }
  }

  renderVersions(s) {
    const st = stageInfo(s.stage);
    if (!st.canvas) return;
    const sess = s.session;
    const list = sess.versions || [];
    const shownBase = baseVersionId(s);
    const cmp = s.compare ? compareTargetId(s) : null;
    const sig = list.map((v) => v.id).join(',') + '|' + [sess.currentId, s.candidateId, s.browseId, cmp, s.rejected.join(',')].join('|');
    if (!this.changed('versions', sig)) return;
    if (!list.length) {
      this.el.versions.innerHTML = '<span class="ver-empty">每出一版都会排在这里，点一下回看</span>';
      return;
    }
    this.el.versions.innerHTML = list.map((v, i) => {
      const cls = ['ver'];
      if (v.id === sess.currentId) cls.push('current');
      if (v.id === s.candidateId) cls.push('candidate');
      if (v.id === s.browseId) cls.push('browsing');
      if (v.id === shownBase) cls.push('shown');
      if (v.id === cmp) cls.push('cmp');
      if (s.rejected.includes(v.id)) cls.push('rejected');
      const kind = v.kind === 'edit' ? '改' : v.kind === 'import' ? '导' : '生';
      const title = `v${i + 1} · ${v.kind === 'edit' ? '改图' : v.kind === 'import' ? '导入' : '生图'}${v.ms ? ' · ' + fmtSec(v.ms) : ''}${v.prompt ? '\n' + v.prompt : ''}`;
      return `<button class="${cls.join(' ')}" data-vid="${esc(v.id)}" title="${esc(title)}">
        <img src="${esc(v.url)}" alt="" loading="lazy" decoding="async"><span class="ver-n">v${i + 1}</span><span class="ver-k">${kind}</span></button>`;
    }).join('');
    const cur = this.el.versions.querySelector('.candidate, .browsing, .current');
    if (cur) cur.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' });
  }

  // ---------- 流程条 ----------
  renderFlow(s) {
    const names = flowSteps(s.stage);
    const sig = names.join(',') + '|' + names.map((n) => {
      const x = s.steps[n] || {};
      return [x.status, x.ms, x.note, x.first].join('~');
    }).join('|');
    if (!this.changed('flow', sig)) return;
    const prev = this.prevSteps || {};
    const litNow = {};
    const html = [];
    names.forEach((n, i) => {
      const x = s.steps[n] || { status: 'idle' };
      if (i) {
        const left = s.steps[names[i - 1]] || {};
        const lit = left.status === 'done' && x.status !== 'idle';
        const fresh = lit && !(prev['lit:' + n]);
        litNow['lit:' + n] = lit;
        html.push(`<li class="link${lit ? ' lit' : ''}${fresh ? ' fresh' : ''}${x.status === 'active' ? ' flowing' : ''}" aria-hidden="true"><i></i></li>`);
      }
      let val = '';
      if (x.status === 'done' && x.ms != null) val = fmtSec(x.ms);
      else if (x.status === 'active') val = `<span data-live="${n}"></span>`;
      const note = x.note || '';
      const popped = prev[n] !== x.status && (x.status === 'done' || x.status === 'error');
      html.push(`<li class="node s-${x.status || 'idle'}${popped ? ' pop' : ''}" data-step="${n}">
        <span class="dot"><i></i></span>
        <span class="nm">${STEP_LABELS[n]}</span>
        <span class="val">${val}</span>
        ${note ? `<span class="note" title="${esc(note)}">${esc(note)}</span>` : ''}
      </li>`);
    });
    this.el.flowbar.innerHTML = html.join('');
    this.prevSteps = { ...Object.fromEntries(names.map((n) => [n, (s.steps[n] || {}).status])), ...litNow };
    this.tickTimers();
  }

  tickTimers() {
    const s = this.s;
    if (!s) return;
    const now = Date.now();
    const lives = this.el.flowbar.querySelectorAll('[data-live]');
    lives.forEach((el) => {
      const n = el.dataset.live;
      const t0 = n === 'listen' ? s.listenStartedAt : n === 'translate' ? s.runStartedAt : (n === 'make' || n === 'dispatch') ? s.makeStartedAt : 0;
      el.textContent = t0 ? fmtSec(now - t0) : '';
    });
    const mt = this.el.veil.querySelector('[data-make-timer]');
    if (mt && s.makeStartedAt) mt.textContent = fmtSec(now - s.makeStartedAt);
  }

  // ---------- 底部：按键提示 + 提词卡 ----------
  renderBottom(s) {
    const keys = (s.config && s.config.keys) || {};
    const hints = keyHints(s.stage, keys, { handleConnected: !!s.handle.connected });
    const hsig = JSON.stringify(hints);
    if (this.changed('hints', hsig)) {
      this.el.hints.innerHTML = hints.map((x) => `<span class="hint">${x.keys.filter(Boolean).map((k) => `<kbd>${esc(k)}</kbd>`).join('<i class="or">/</i>')}${x.say ? '<span class="say">说「交给生图软件」</span>' : ''}<span class="ht">${esc(x.text)}</span></span>`).join('');
    }
    const st = stageInfo(s.stage);
    const csig = st.n + '|' + (s.lasso && s.lasso.has ? 1 : 0);
    if (this.changed('cues', csig)) {
      this.el.cues.innerHTML = `<span class="cues-h">提词卡 · ${esc(st.segment)}</span>` + st.cues.map((c, i) => `
        <button class="cue${c.needsLasso && !(s.lasso && s.lasso.has) ? ' needs' : ''}" data-cue="${i}" title="点一下就当成这句话跑一遍">
          ${c.pre ? `<span class="cue-pre">${esc(c.pre)}</span>` : ''}
          <span class="cue-t">${esc(c.text)}</span>
          <span class="cue-s">${esc(c.shot)}${c.note ? ' · ' + esc(c.note) : ''}</span>
        </button>`).join('');
    }
  }
}
