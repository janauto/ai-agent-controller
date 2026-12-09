// 状态机（DESIGN §4.5）：整个界面唯一写状态的地方。
// 不碰 DOM、不直接 import 设备模块：录音、圈选、手柄、剪贴板、读图、合成都由 main.js 注入，
// 所以前半截的纯函数和 Flow 类本身都能在 Node 下用假依赖测。

import { stageInfo, firstKeyName, SAMPLES, sampleUrl, TAG_NAMES } from './cues.js';
import { ApiError, isAbort } from './api.js';

// ======================= 纯函数（决策） =======================

export const PHASES = ['idle', 'listening', 'transcribing', 'translating', 'ready', 'dispatching', 'candidate', 'error'];
export const BUSY_PHASES = ['listening', 'transcribing', 'translating', 'dispatching'];
// 整段录音的最大振幅低于它就当成「录到的是静音」（recorder.buildRecording 算的 peak，0..1）
export const SILENT_PEAK = 0.002;
const EDITABLE_TAGS = ['生成', '修改'];

// 这一档结果回来后要不要先给人看、等执行键点头
export function needsConfirm(config, stage) {
  const c = config && config.confirmApply;
  const v = c ? c[String(stage)] : undefined;
  return v === undefined ? stage >= 3 : !!v;
}

// 这一档能派给哪些工具：第 1 档不能派；第 2–4 档只开放生图类；第 5 档才开放桌面工具（编程投递）
export function availableTargets(tools = [], stage) {
  const s = stageInfo(stage);
  if (!s.dispatch) return [];
  const on = (tools || []).filter((t) => t && t.id && t.enabled !== false);
  return s.desktop ? on : on.filter((t) => t.kind === 'image-api');
}

export function defaultTargetId(config, stage) {
  const list = availableTargets(config && config.tools, stage);
  const pref = list.find((t) => t.id === (config && config.defaultImageTool));
  return (pref || list[0] || {}).id || null;
}

export function nextTargetId(list, currentId) {
  if (!list || !list.length) return null;
  const i = list.findIndex((t) => t.id === currentId);
  return list[(i + 1) % list.length].id;
}

// 翻译完怎么办：'askback' 只显示；'no-dispatch' 第 1 档遇到派活；'auto' 自动派；'wait' 等执行键
export function afterTranslate({ stage, tag, force = false }) {
  if (tag === '反问') return 'askback';
  const s = stageInfo(stage);
  if (!s.dispatch) return tag === '派活' ? 'no-dispatch' : 'wait';
  if (force || s.autoDispatch) return 'auto';
  if (tag === '派活') return 'auto'; // 「交给生图软件」这句话本身就是确认
  return 'wait';
}

// 最近一条能拿来「再派一次」的提示词（生成 / 修改）
export function findLastPrompt(turns) {
  const list = turns || [];
  for (let i = list.length - 1; i >= 0; i--) {
    const t = list[i];
    if (t && EDITABLE_TAGS.includes(t.tag) && t.text) return { tag: t.tag, text: t.text };
  }
  return null;
}

// 选出这次真正要派给的工具。blocked：说中了一个工具，但这一档还没开放它
// targetSaid：服务端说原话里点名了 serverTarget（「让 Claude Code …」）。点名的优先于下拉框里手选的；
// 没点名（serverTarget 只是默认值）时，手选的目标优先。
export function resolveTool({ tag, serverTarget, targetSaid = false, selectedId, tools, config = {}, stage }) {
  const all = (tools || []).filter((t) => t && t.id);
  const avail = availableTargets(all, stage);
  const pick = (id) => avail.find((t) => t.id === id) || null;
  const known = (id) => all.find((t) => t.id === id && t.enabled !== false) || null;
  if (tag === '编程') {
    if (targetSaid && serverTarget) {
      const said = pick(serverTarget);
      if (said && said.kind === 'desktop') return { tool: said, blocked: null };
      const want = known(serverTarget);
      if (want && want.kind === 'desktop') return { tool: null, blocked: want };
    }
    const sel = pick(selectedId);
    if (sel && sel.kind === 'desktop') return { tool: sel, blocked: null };
    for (const id of [serverTarget, config.defaultCodeTool]) {
      const t = pick(id);
      if (t && t.kind === 'desktop') return { tool: t, blocked: null };
    }
    const anyDesk = avail.find((t) => t.kind === 'desktop');
    if (anyDesk) return { tool: anyDesk, blocked: null };
    const want = known(serverTarget) || known(config.defaultCodeTool);
    return { tool: null, blocked: want && want.kind === 'desktop' ? want : null };
  }
  if (tag === '派活' && serverTarget && !targetSaid && selectedId && pick(selectedId)) {
    return { tool: pick(selectedId), blocked: null };
  }
  if (tag === '派活' && serverTarget) {
    const t = pick(serverTarget);
    if (t) return { tool: t, blocked: null };
    const want = known(serverTarget);
    if (want) return { tool: null, blocked: want };
  }
  const t = pick(selectedId) || pick(config.defaultImageTool) || avail[0] || null;
  return { tool: t, blocked: null };
}

// 派活计划：deliver（投递桌面工具）/ generate / edit / none（不派）/ error
export function planDispatch({ tag, prompt, tool, blocked, hasImage, lastPrompt }) {
  if (tag === '反问') return { kind: 'none', message: '先在图上圈出来，再说一遍' };
  if (blocked) return { kind: 'error', message: `「${blocked.name}」要到第 5 档（手柄）才开放投递，按 5 切过去` };
  if (tag === '派活') {
    if (!lastPrompt || !lastPrompt.text) return { kind: 'error', message: '还没有可以派的提示词：先说一句想要什么图' };
    const inner = planDispatch({ tag: lastPrompt.tag, prompt: lastPrompt.text, tool, blocked: null, hasImage, lastPrompt: null });
    return inner.kind === 'error' || inner.kind === 'none' ? inner : { ...inner, reuse: lastPrompt };
  }
  if (!tool) {
    return {
      kind: 'error',
      message: tag === '编程' ? '没有能接编程任务的桌面工具：去 设置 · 派活工具 里打开一个' : '这一档没有可用的派活目标：去 设置 · 派活工具 里打开一个',
    };
  }
  if (!prompt) return { kind: 'error', message: '提示词是空的，先说一句话' };
  const base = { toolId: tool.id, toolName: tool.name, tag };
  if (tool.kind === 'desktop') return { kind: 'deliver', ...base, text: prompt };
  if (tag === '编程') return { kind: 'error', message: `「${tool.name}」不接编程任务，换一个桌面工具` };
  if (tag === '修改' && hasImage) return { kind: 'edit', ...base, instruction: prompt };
  return { kind: 'generate', ...base, prompt };
}

export function versionOf(session, id) {
  if (!session || !id) return null;
  return (session.versions || []).find((v) => v.id === id) || null;
}
export function versionNumber(session, id) {
  const i = ((session && session.versions) || []).findIndex((v) => v.id === id);
  return i < 0 ? 0 : i + 1;
}
export function versionLabel(session, id) {
  const n = versionNumber(session, id);
  return n ? 'v' + n : '';
}

// 在哪一版上继续改：正在回看的 → 候选 → 当前
export function baseVersionId(s) {
  const sess = s && s.session;
  for (const id of [s && s.browseId, s && s.candidateId, sess && sess.currentId]) {
    if (id && versionOf(sess, id)) return id;
  }
  return null;
}

// 按住 C 时显示哪一版：有候选 → 当前版（原图）；否则 → 正在看的那一版的上一版
export function compareTargetId(s) {
  const sess = s && s.session;
  if (!sess) return null;
  if (s.candidateId && !s.browseId) return versionOf(sess, sess.currentId) ? sess.currentId : null;
  const shownId = baseVersionId(s);
  const v = versionOf(sess, shownId);
  if (!v) return null;
  if (v.parentId && versionOf(sess, v.parentId)) return v.parentId;
  const i = sess.versions.findIndex((x) => x.id === shownId);
  return i > 0 ? sess.versions[i - 1].id : null;
}

// 画布此刻显示哪一版
export function displayedVersionId(s) {
  if (s && s.compare) return compareTargetId(s) || baseVersionId(s);
  return baseVersionId(s);
}

// 撤销回哪一版：parent；没有 parent 就退到列表里的前一版
export function undoTargetId(session) {
  const cur = versionOf(session, session && session.currentId);
  if (!cur) return null;
  if (cur.parentId && versionOf(session, cur.parentId)) return cur.parentId;
  const i = session.versions.findIndex((v) => v.id === cur.id);
  return i > 0 ? session.versions[i - 1].id : null;
}

// 忙碌相位里拦下动作时说的话（执行键提示、忙碌守卫共用，一处改全处改）
export function busyMessage(phase) {
  if (phase === 'listening') return '先松开输入键';
  if (phase === 'transcribing' || phase === 'translating') return '还在翻译，稍等';
  if (phase === 'dispatching') return 'AI 正在干活，稍等';
  return '';
}

// 这一档有没有画布。没画布的档（第 1 档）里，残留的候选 / 回看一律不算数：
// 不进 candidate 相位、执行键 / 取消键不碰它们（切回有画布的档再接着用）。
// 没带档位的纯数据（单测里常见）按「有画布」算。
function onCanvas(s) {
  return s.stage == null || !!stageInfo(s.stage).canvas;
}

// 一件事做完后该停在哪个相位
export function restPhase(s) {
  if (s.prompt && s.tag && !s.dispatched && !s.streaming) return 'ready';
  if (s.candidateId && onCanvas(s)) return 'candidate';
  return 'idle';
}

// 执行键：按顺序找第一件成立的事
export function executeStep(s) {
  if (s.phase === 'listening') return 'hint-listening';
  if (s.phase === 'transcribing' || s.phase === 'translating') return 'hint-translating';
  if (s.phase === 'dispatching') return 'hint-busy';
  const canvas = onCanvas(s);
  if (canvas && s.browseId) return 'adopt-browse';
  const st = stageInfo(s.stage);
  if (s.prompt && s.tag && !s.streaming) {
    if (!st.dispatch) return 'copy';
    if (!s.dispatched) return s.tag === '反问' ? 'hint-askback' : 'dispatch';
  }
  if (canvas && s.candidateId) return 'adopt';
  if (s.prompt && s.tag && s.dispatched) return 'hint-dispatched';
  return 'hint-empty';
}

// 取消键（DESIGN §4.5）：录音 → （预跑：连同手上的请求一起停） → 请求 → （回看） → 圈 → 候选 → 未派提示词 → 撤销
export function cancelStep(s, { lassoHas = false, lassoDrawing = false } = {}) {
  if (s.phase === 'listening') return 'discard-recording';
  if (s.preRun && s.preRun.running) return 'stop-prerun';
  if (s.phase === 'transcribing' || s.phase === 'translating' || s.phase === 'dispatching') return 'abort';
  const canvas = onCanvas(s);
  if (canvas && s.browseId) return 'exit-browse';
  if (lassoDrawing || lassoHas) return 'clear-lasso';
  if (canvas && s.candidateId) return 'reject';
  if (s.prompt && !s.dispatched) return 'clear-prompt';
  if (!stageInfo(s.stage).canvas) return 'nothing';
  return 'undo';
}

// 服务端 error.step → 流程条节点
export function stepOfError(step, fallback) {
  const map = {
    asr: 'listen', listen: 'listen', record: 'listen', mic: 'listen',
    translate: 'translate', copy: 'copy',
    deliver: 'dispatch', dispatch: 'dispatch',
    generate: 'make', edit: 'make', image: 'make', make: 'make', download: 'make',
    current: 'adopt', adopt: 'adopt', session: 'adopt',
  };
  return map[step] || fallback;
}

// 圈选信息四舍五入，发给服务端（0–1）
export function lassoPayload(bbox, area) {
  if (!bbox || !(area > 0)) return null;
  const r = (x) => Math.round(Math.min(1, Math.max(0, Number(x) || 0)) * 10000) / 10000;
  return { bbox: { x: r(bbox.x), y: r(bbox.y), w: r(bbox.w), h: r(bbox.h) }, area: r(area) };
}

export function freshSteps() {
  const blank = () => ({ status: 'idle', ms: null, note: '' });
  return { listen: blank(), translate: blank(), copy: blank(), dispatch: blank(), make: blank(), adopt: blank() };
}

export function fmtSec(ms) {
  if (ms == null || !isFinite(ms)) return '';
  return ms < 10000 ? (ms / 1000).toFixed(1) + ' s' : Math.round(ms / 1000) + ' s';
}

// ======================= 状态机 =======================

export function initialState() {
  return {
    boot: 'loading', // loading | ready | offline | error
    bootError: '',
    online: true,
    app: { version: '', dataDir: '', platform: '' },
    config: null,
    issues: [],
    keys: { dashscope: { has: false, source: '', last4: '' } },
    session: { id: '', currentId: null, versions: [], turns: [] },
    stage: 1,
    phase: 'idle',
    utterance: '',
    utterSource: '', // voice | typed | cue | sample
    tag: '',
    prompt: '',
    streaming: false,
    dispatched: false,
    serverTarget: null,
    targetSaid: false,
    target: null, // 「派给」选中的工具 id
    plan: null, // 正在 / 刚刚派的活 {kind, toolName, reuse}
    steps: freshSteps(),
    runStartedAt: 0,
    listenStartedAt: 0,
    makeStartedAt: 0,
    candidateId: null,
    browseId: null,
    compare: false,
    rejected: [],
    composites: {}, // versionId → 严格圈选合成后的 dataURL（只在本页有效）
    lasso: { has: false, drawing: false, bbox: null, area: 0 },
    error: null, // {step, message, kind}
    notice: null, // {id, text, tone, ms}
    mic: { label: '', ok: null, error: '' },
    handle: { supported: false, connected: false, claimed: false, name: '', phase: '', text: '' },
    cuesVisible: true,
    welcome: false,
    check: null, // 自检结果
    preRun: { running: false, current: '', results: [] },
  };
}

const noop = () => {};

export class Flow {
  // deps: { api, recorder, lasso, router, clipboard:{writeText}, loadImage(url), composite(baseImg, newUrl, mask),
  //         listMics(), pickMic(list, opts), storage, now(), setTimeout, clearTimeout, setInterval, clearInterval }
  constructor(deps = {}) {
    this.d = {
      now: () => Date.now(),
      setTimeout: (...a) => globalThis.setTimeout(...a),
      clearTimeout: (...a) => globalThis.clearTimeout(...a),
      setInterval: (...a) => globalThis.setInterval(...a),
      clearInterval: (...a) => globalThis.clearInterval(...a),
      ...deps,
    };
    this.state = initialState();
    this.listeners = new Set();
    this.ctrl = null; // 当前请求
    this.noticeSeq = 0;
    this.talkSeq = 0;
    this.startPromise = null;
    this.errTimer = null;
    this.pingTimer = null;
    this.lassoEnabled = null;
    this.lastBaseId = undefined;
    this.lassoByKey = false;
    this.preRunStop = false;
    this.cancelSeq = 0; // 每次「中止手上的请求」加一：预跑据此判断这一句是不是被取消了
    this.micIsBoard = false; // 这次录音用的是不是手柄麦（静音提示用）
    this.micGate = { gateOpen: false, reclaimed: false }; // 这次录音手柄麦闸门开没开、这一句开始时是不是该接管却没接上（静音提示用）
  }

  // ---------- 订阅与写状态 ----------
  subscribe(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  set(patch) {
    Object.assign(this.state, patch);
    this.syncLasso();
    for (const fn of this.listeners) { try { fn(this.state); } catch (e) { console.error(e); } }
  }
  setStep(name, patch) {
    const steps = { ...this.state.steps, [name]: { ...this.state.steps[name], ...patch } };
    this.set({ steps });
  }
  notice(text, tone = 'info', ms = 2400) {
    this.set({ notice: { id: ++this.noticeSeq, text, tone, ms } });
  }
  keyName(action) { return firstKeyName(this.state.config && this.state.config.keys, action) || action; }

  // 圈选可用性跟着档位和画面走；换了底图就清掉旧圈
  syncLasso() {
    const lasso = this.d.lasso;
    if (!lasso) return;
    const s = this.state;
    const base = baseVersionId(s);
    const want = !!(stageInfo(s.stage).lasso && base);
    if (want !== this.lassoEnabled) {
      this.lassoEnabled = want;
      try { lasso.setEnabled(want); } catch (e) { console.error(e); }
    }
    if (base !== this.lastBaseId) {
      const first = this.lastBaseId === undefined;
      this.lastBaseId = base;
      if (!first && lasso.hasShape) { try { lasso.clear(); } catch { /* ignore */ } }
    }
  }

  // ---------- 启动 ----------
  async boot() {
    try {
      const st = await this.d.api.state();
      this.applyServerState(st);
      this.set({ boot: 'ready', online: true });
      return true;
    } catch (e) {
      if (e.kind === 'offline' || e.kind === 'starting' || e.status === 503) {
        this.set({ boot: 'offline', online: false });
        this.startPing();
      } else {
        this.set({ boot: 'error', bootError: e.message || String(e) });
      }
      return false;
    }
  }

  applyServerState(st) {
    const config = st.config || this.state.config;
    const stage = stageInfo(config && config.stage).n;
    const keys = st.keys || this.state.keys;
    const skip = this.storageGet('daimao.skipWelcome') === '1';
    const session = normalizeSession(st.session);
    const ui = (config && config.ui) || {};
    const avail = availableTargets(config && config.tools, stage);
    const keepTarget = avail.some((t) => t.id === this.state.target) ? this.state.target : defaultTargetId(config, stage);
    this.set({
      app: { version: st.version || '', dataDir: st.dataDir || '', platform: st.platform || '' },
      config,
      issues: st.issues || [],
      keys,
      session,
      stage,
      target: keepTarget,
      rejected: this.loadRejected(session.id),
      cuesVisible: ui.showCues !== false && !ui.recordingMode,
      welcome: !(keys && keys.dashscope && keys.dashscope.has) && !skip,
    });
  }

  startPing() {
    if (this.pingTimer) return;
    this.pingTimer = this.d.setInterval(async () => {
      try {
        const st = await this.d.api.state();
        this.d.clearInterval(this.pingTimer);
        this.pingTimer = null;
        const wasBooting = this.state.boot !== 'ready';
        this.applyServerState(st);
        this.set({ online: true, boot: 'ready' });
        if (!wasBooting) this.notice('本机服务连上了', 'ok');
      } catch { /* 继续等 */ }
    }, 3000);
  }

  storageGet(k) { try { return this.d.storage ? this.d.storage.getItem(k) : null; } catch { return null; } }
  storageSet(k, v) { try { if (this.d.storage) this.d.storage.setItem(k, v); } catch { /* 隐私模式 */ } }
  loadRejected(sessionId) {
    if (!sessionId) return [];
    try { return JSON.parse(this.storageGet('daimao.rejected.' + sessionId) || '[]') || []; } catch { return []; }
  }
  saveRejected(list) {
    if (this.state.session.id) this.storageSet('daimao.rejected.' + this.state.session.id, JSON.stringify(list.slice(-200)));
  }

  // ---------- 请求控制 ----------
  newCtrl() {
    this.abortRequest();
    this.ctrl = new AbortController();
    return this.ctrl;
  }
  abortRequest() {
    if (this.ctrl) { try { this.ctrl.abort(); } catch { /* ignore */ } }
    this.ctrl = null;
  }

  // ---------- 忙碌守卫（F1/F2/F4/F5/F8/F11 同一条规矩） ----------
  // 忙碌相位（在听 / 听懂中 / 翻译中 / 派活中）里：
  //   1. 采用、退回、导入图、换会话、切档这类「改相位 / 换底图 / 换会话」的动作一律拦下，HUD 说清楚为什么（guardBusy）；
  //   2. 只有取消键能打断手上的事；说话键 / 提词卡 / 打字这类「新的一句」可以顶掉正在听、正在翻译的那句，
  //      但收尾和取消键走同一条路（abortBusy）：不留半截提示词、不留 streaming、不留孤儿请求。派活中一律不顶。
  isBusy() { return BUSY_PHASES.includes(this.state.phase); }
  guardBusy() {
    if (!this.isBusy()) return false;
    this.notice(busyMessage(this.state.phase), 'warn');
    return true;
  }
  // 非忙碌动作（采用、导入）等服务端回话期间，可能已经开始了一件忙碌的事（比如手柄 L 同时触发执行和按钮点击）：
  // 收尾时只在不忙时回落相位，别把别人的 dispatching / listening 改掉
  settle() {
    if (!this.isBusy()) this.set({ phase: restPhase(this.state) });
  }
  // 中止进行中的请求并收尾（取消键、说话键打断翻译、停预跑共用）。只管请求类相位，录音由 discard-recording 管。
  abortBusy() {
    const ph = this.state.phase;
    this.cancelSeq++;
    this.abortRequest();
    if (ph === 'dispatching') {
      this.set({ steps: { ...this.state.steps, make: { status: 'skip', ms: null, note: '已取消' }, dispatch: { ...this.state.steps.dispatch, status: 'skip' } } });
    } else if (ph === 'transcribing' || ph === 'translating') {
      const node = ph === 'transcribing' ? 'listen' : 'translate';
      this.set({ streaming: false, tag: '', prompt: '', steps: { ...this.state.steps, [node]: { status: 'skip', ms: null, note: '已取消' } } });
    } else {
      return ph;
    }
    this.set({ phase: restPhase(this.state) });
    return ph;
  }

  // ---------- 出错 ----------
  fail(step, err) {
    if (isAbort(err)) return;
    const e = err instanceof Error ? err : new Error(String(err));
    const node = stepOfError(e.step, step);
    if (e.kind === 'offline') { this.set({ online: false }); this.startPing(); }
    const steps = { ...this.state.steps, [node]: { ...this.state.steps[node], status: 'error', note: e.message } };
    this.set({ phase: 'error', steps, streaming: false, error: { step: node, message: e.message || '出错了', kind: e.kind || 'request' } });
    if (this.errTimer) this.d.clearTimeout(this.errTimer);
    this.errTimer = this.d.setTimeout(() => {
      this.errTimer = null;
      if (this.state.phase === 'error') this.set({ phase: restPhase(this.state) });
    }, 3000);
  }
  clearErrorTimer() { if (this.errTimer) { this.d.clearTimeout(this.errTimer); this.errTimer = null; } }
  // 旁支动作（复制、采用、导入、撤销）出错：不忙时和 fail 一样；忙时出错的不是手上这一步（F1/F2 同一条规矩），
  // 只发 HUD 提示，不改相位、不起 3 秒回落计时、不写 state.error（预跑据它判这一句成没成），
  // 不然 dispatching / listening 会被改成 error，忙碌罩消失、松手丢录音。
  // 流程条节点只在没被手上这一步占着（active）时才标红，免得把「生图中」盖成别人的错。
  failSoft(step, err, prefix = '') {
    if (isAbort(err)) return;
    if (!this.isBusy()) { this.fail(step, err); return; }
    const e = err instanceof Error ? err : new Error(String(err));
    const node = stepOfError(e.step, step);
    if (e.kind === 'offline') { this.set({ online: false }); this.startPing(); }
    const msg = e.message || '出错了';
    const cur = this.state.steps[node];
    if (cur && cur.status !== 'active') this.setStep(node, { status: 'error', ms: null, note: msg });
    this.notice(prefix ? `${prefix}：${msg}` : msg, 'error', 3600);
  }

  // ---------- 说话 ----------
  async talkDown() {
    const s = this.state;
    if (s.welcome) return;
    if (this.d.lasso && this.d.lasso.drawing) { this.notice('圈完再说', 'warn'); return; }
    if (s.phase === 'dispatching') { this.notice(busyMessage(s.phase), 'warn'); return; }
    if (s.phase === 'listening') return;
    if (s.preRun.running) { this.notice('正在预跑，先按取消停下', 'warn'); return; }
    if (!this.d.recorder) { this.fail('listen', new ApiError('录音模块没加载上，刷新页面试试', { kind: 'device' })); return; }
    // 新的一句顶掉正在识别 / 翻译的那句：和取消键同一条收尾（不留半截提示词和 streaming，F5）
    if (this.isBusy()) this.abortBusy(); else this.abortRequest();
    this.clearErrorTimer();
    const seq = ++this.talkSeq;
    const steps = freshSteps();
    steps.listen = { status: 'active', ms: null, note: '在听' };
    this.set({ phase: 'listening', listenStartedAt: this.d.now(), error: null, steps, compare: false });
    // 第 5 档开着「接管手柄麦」却掉了接管（比如页面进过后台、租约过期、回前台那次重接被回 HELD）：
    // 这里不发起重新接管（DEV-2 复核）。固件收到 CLAIM 会把正按着的键记进 blocked，之后每一帧上报的按键都是
    // buttons & ~blocked，正按着的 V 立刻变成 0：主机看到一个假的「V 松开」，这一句当场被掐断；
    // 用户真松手时也收不到任何边沿。所以这一句没接管就按「闸门没开」用系统默认麦照常录完，
    // 等 talkUp 收完音（V 已经松开）再发起重新接管，接管是给下一次按住 V 准备的。
    // 「这一句开始时该接管却没接上」在这里当场记下（静音提示用），不等 talkUp 看 flow 自己有没有发起接管：
    // 收音要多录一小段尾巴，这期间 InputRouter 可能已经把按住 V 时推迟的接管补发完了，
    // talkUp 再看就是「已接管」，提示会落回「去打开接管手柄麦」那句，让用户把刚做过的事再做一遍。
    const lostClaim = this.claimLost();
    this.startPromise = (async () => {
      // 量产固件的手柄麦只有「已接管 + RECORD 回 OK（手柄 V 真按着）」时才放音；闸门没开就别选它（DEV-1）
      let gateOpen = false;
      if (seq === this.talkSeq && this.handleMicActive()) {
        try { gateOpen = (await this.d.router.handleRecord(true)) === true; } catch { /* 闸门失败不挡录音 */ }
      }
      if (seq === this.talkSeq) this.micGate = { gateOpen, reclaimed: lostClaim };
      const deviceId = await this.pickDevice({ gateOpen });
      // 开麦前就被取消了（取消键、提词卡顶掉）：别再把麦克风打开
      if (seq !== this.talkSeq) return null;
      const info = await this.d.recorder.start({ deviceId });
      return info || {};
    })();
    try {
      const info = await this.startPromise;
      if (seq !== this.talkSeq) return;
      this.set({ mic: { label: (info && info.label) || this.state.mic.label, ok: true, error: '' } });
    } catch (e) {
      if (seq !== this.talkSeq) return;
      if (this.handleMicActive()) this.d.router.handleRecord(false).catch(noop);
      this.set({ mic: { ...this.state.mic, ok: false, error: e.message || String(e) } });
      this.fail('listen', new ApiError(micErrorText(e), { kind: 'device' }));
    }
  }

  // 发起重新接管（不等它回来），返回这次有没有发起。只在 talkUp 收完音之后调：这时说话的那一下 V 已经松开，
  // CLAIM 不会把它记进 blocked（还按着别的手柄键时，InputRouter.claimHandleMic 会等全部松开再发）。
  // 条件：第 5 档、配置要接管、手柄连着、接管却没了、页面在前台。页面在后台时不发：后台定时器被节流，
  // 接了也撑不过租约；回到前台时 InputRouter 的 maybeReclaim 会接。
  // 重复调用不会叠请求：controller 的 claim() 同一时间只跑一轮 HELLO/CLAIM。
  startReclaim() {
    const r = this.d.router;
    if (!this.claimLost() || this.pageHidden()) return false;
    Promise.resolve()
      .then(() => r.claimHandleMic(true))
      .catch(noop) // 接不回来就按没接管处理：原因 InputRouter 已经写进手柄状态
      .then(() => { if (r.handle) this.setHandle(r.handle); });
    return true;
  }

  // 该接管却没接上：第 5 档、配置要接管、手柄连着（路由能接管），接管却没了。
  // talkDown 用它记下这一句开始时的情况（静音提示用），startReclaim 用它判要不要发起重新接管。
  claimLost() {
    const r = this.d.router;
    const s = this.state;
    const want = !!(s.config && s.config.handle && s.config.handle.claimMic);
    if (!r || typeof r.claimHandleMic !== 'function' || !want) return false;
    return !!(stageInfo(s.stage).handle && s.handle.connected && !s.handle.claimed);
  }

  // 页面在不在后台。flow 不碰 DOM：document 由 deps.doc 注入（测试用），没注入就看全局的
  pageHidden() {
    const doc = 'doc' in this.d ? this.d.doc : globalThis.document;
    return !!(doc && doc.hidden);
  }

  async talkUp() {
    if (this.state.phase !== 'listening') {
      // 兜底（F2）：相位已经不是「在听」，麦克风却还开着 → 收掉，免得下一次录音混进这段旧音频
      const r = this.d.recorder;
      if (r && r.running) {
        this.talkSeq++;
        if (this.handleMicActive()) this.d.router.handleRecord(false).catch(noop);
        try { await r.cancel(); } catch { /* ignore */ }
      }
      return;
    }
    const seq = this.talkSeq;
    try { await this.startPromise; } catch { return; }
    if (seq !== this.talkSeq || this.state.phase !== 'listening') return;
    if (this.handleMicActive()) this.d.router.handleRecord(false).catch(noop);
    let rec;
    let stopErr = null;
    try { rec = await this.d.recorder.stop(); } catch (e) { stopErr = e; }
    // 这一句收完音了（说话键已经松开）：第 5 档掉了的接管现在才接回来，给下一次按住 V 用（DEV-2 复核）。
    // 收音出错也照样接。静音提示看的是 talkDown 时记下的 micGate.reclaimed，不看这里有没有发起：
    // 收尾巴那一小段里 InputRouter 可能已经先接上了，这里就不用再发。
    this.startReclaim();
    if (stopErr) { this.fail('listen', new ApiError(micErrorText(stopErr), { kind: 'device' })); return; }
    if (seq !== this.talkSeq) return;
    if (!rec) {
      this.set({ phase: restPhase(this.state), steps: freshSteps() });
      this.notice('太短了：按住说完再松手', 'warn');
      return;
    }
    // 整段几乎没有振幅＝录到的是静音（多半是手柄麦闸门没开）：别花钱去识别，直接说清原因（DEV-1）
    if (typeof rec.peak === 'number' && rec.peak < SILENT_PEAK) {
      this.fail('listen', new ApiError(silentMicText(this.micIsBoard, this.keyName('talk'), this.micGate), { kind: 'device', step: 'listen' }));
      return;
    }
    this.set({ phase: 'transcribing' });
    this.setStep('listen', { note: '听懂中' });
    const ctrl = this.newCtrl();
    try {
      const r = await this.d.api.asr({ wavBase64: rec.wavBase64 }, { signal: ctrl.signal });
      if (ctrl !== this.ctrl) return;
      this.ctrl = null;
      const text = String(r.text || '').trim();
      if (!text) throw new ApiError('没听清，再说一遍', { kind: 'empty', step: 'listen' });
      await this.runUtterance(text, { source: 'voice', listenMs: r.ms });
    } catch (e) {
      if (isAbort(e)) return;
      if (e.kind === 'empty') e.message = '没听清，靠近麦克风再说一遍';
      this.fail('listen', e);
    }
  }

  handleMicActive() {
    const r = this.d.router;
    return !!(r && stageInfo(this.state.stage).handle && this.state.handle.claimed && typeof r.handleRecord === 'function');
  }

  // gateOpen：这次说话手柄麦闸门真的打开了（第 5 档、已接管、RECORD 回 OK）。没开时 pickMic 不会挑闸门型手柄麦。
  async pickDevice({ gateOpen = false } = {}) {
    const a = (this.state.config && this.state.config.audio) || {};
    this.micIsBoard = false;
    if (!this.d.listMics || !this.d.pickMic) return a.deviceId || '';
    try {
      const list = await this.d.listMics();
      // 手柄麦要「接管」后固件才放音，没开接管时优先它只会录到一段静音
      const claim = !!(this.state.config && this.state.config.handle && this.state.config.handle.claimMic);
      const p = this.d.pickMic(list, { deviceId: a.deviceId || '', preferBoardMic: a.preferBoardMic !== false && claim, boardMicNames: a.boardMicNames, gateOpen });
      this.micIsBoard = !!(p && p.isBoard);
      return (p && p.deviceId) || '';
    } catch { return a.deviceId || ''; }
  }

  // ---------- 一句话跑一遍（提词卡、打字、语音、预跑都走这里） ----------
  async runUtterance(text, opts = {}) {
    text = String(text || '').trim();
    if (!text) return false;
    const s = this.state;
    if (s.welcome) return false;
    // 预跑途中点提词卡 / 打字：和说话键一样拦下（只有预跑自己发的示例句 source==='sample' 放行）。
    // 不拦的话新的一句会中止正在翻译的示例句，那句却照样记成「✓」，后面几句被悄悄跳过。
    if (s.preRun.running && opts.source !== 'sample') { this.notice('正在预跑，先按取消停下', 'warn'); return false; }
    if (s.phase === 'dispatching') { this.notice(busyMessage(s.phase), 'warn'); return false; }
    if (s.phase === 'listening') {
      this.talkSeq++;
      if (this.handleMicActive()) this.d.router.handleRecord(false).catch(noop);
      try { await this.d.recorder.cancel(); } catch { /* ignore */ }
    }
    this.clearErrorTimer();
    const ctrl = this.newCtrl();
    const source = opts.source || 'typed';
    const steps = freshSteps();
    // 录屏模式下不在画面里露出「提词卡」（script F3）
    const rec = !!(s.config && s.config.ui && s.config.ui.recordingMode);
    steps.listen = source === 'voice' || source === 'sample'
      ? { status: 'done', ms: opts.listenMs ?? null, note: source === 'sample' ? '示例语音' : '' }
      : { status: 'skip', ms: null, note: source === 'cue' ? (rec ? '' : '提词卡') : '打字' };
    steps.translate = { status: 'active', ms: null, note: '' };
    this.set({
      phase: 'translating', utterance: text, utterSource: source, tag: '', prompt: '', streaming: true,
      dispatched: false, serverTarget: null, targetSaid: false, plan: null, error: null, steps, runStartedAt: this.d.now(), compare: false,
    });
    const body = { utterance: text, stage: this.state.stage };
    const lp = this.lassoNow();
    if (lp) body.lasso = lp;
    const baseId = baseVersionId(this.state);
    if (baseId && stageInfo(this.state.stage).canvas) body.baseVersionId = baseId;
    let done;
    try {
      done = await this.d.api.translate(body, {
        signal: ctrl.signal,
        onTag: (tag) => { if (ctrl === this.ctrl) this.set({ tag: tag || '' }); },
        onDelta: (t) => { if (ctrl === this.ctrl && t) this.set({ prompt: this.state.prompt + t }); },
      });
    } catch (e) {
      if (isAbort(e) || ctrl !== this.ctrl) return false;
      this.ctrl = null;
      // 翻译中途断了：半截提示词不能留下来被派走 / 复制走（F8）
      this.set({ streaming: false, prompt: '', tag: '' });
      this.fail('translate', e);
      return false;
    }
    if (ctrl !== this.ctrl) return false;
    this.ctrl = null;
    const tag = TAG_NAMES.includes(done.tag) ? done.tag : (TAG_NAMES.includes(this.state.tag) ? this.state.tag : (baseId ? '修改' : '生成'));
    const prompt = String(done.text != null ? done.text : this.state.prompt).trim();
    const sess = this.state.session;
    const turns = [...(sess.turns || []), { ts: new Date(this.d.now()).toISOString(), utterance: text, tag, text: prompt }].slice(-20);
    const st2 = { ...this.state.steps, translate: { status: 'done', ms: done.ms ?? (this.d.now() - this.state.runStartedAt), first: done.firstMs ?? null, note: tag } };
    this.set({ tag, prompt, streaming: false, session: { ...sess, turns }, serverTarget: done.target || null, targetSaid: !!done.targetSaid, steps: st2, phase: 'ready' });

    const decision = afterTranslate({ stage: this.state.stage, tag, force: !!opts.force });
    if (decision === 'askback') {
      this.setStep('dispatch', { status: 'skip', note: '先问清楚' });
      this.notice('它在反问：先圈出来，再说一遍', 'warn', 3200);
      return true;
    }
    if (decision === 'no-dispatch') {
      // 「派活」标签的正文是工具名；执行键复制的是上一条提示词，卡片上也写出来是哪一条（F7）
      const lp = findLastPrompt(this.state.session.turns);
      if (lp) this.set({ plan: { kind: 'copy', toolName: '', reuse: lp } });
      this.notice(lp ? '第一次造物还不会派活：复制、切窗口、粘贴吧' : '第一次造物还不会派活：先说一句想要什么图，再复制', 'warn', 3600);
      return true;
    }
    if (decision === 'auto') return this.dispatch({ auto: true, force: !!opts.force });
    if (!stageInfo(this.state.stage).dispatch) this.notice(`按 ${this.keyName('execute')} 复制提示词`, 'info', 2600);
    else this.notice(`提示词好了 · 按 ${this.keyName('execute')} 派活`, 'info', 2600);
    return true;
  }

  lassoNow() {
    const l = this.d.lasso;
    if (!l || !stageInfo(this.state.stage).lasso || !l.hasShape) return null;
    try { return lassoPayload(l.bbox(), l.area()); } catch { return null; }
  }

  // ---------- 执行 / 派活 ----------
  async execute() {
    const act = executeStep(this.state);
    const ex = this.keyName('execute');
    switch (act) {
      case 'hint-listening':
      case 'hint-translating':
      case 'hint-busy': return this.notice(busyMessage(this.state.phase), 'warn');
      case 'adopt-browse': return this.adopt(this.state.browseId);
      case 'adopt': return this.adopt(this.state.candidateId);
      case 'copy': return this.copyPrompt();
      case 'dispatch': return this.dispatch();
      case 'hint-askback': return this.notice('先在图上圈出来，再说一遍', 'warn');
      case 'hint-dispatched': return this.notice('这条已经派过了；想再来一版，点「再派一次」', 'info');
      default: return this.notice(`先按住 ${this.keyName('talk')} 说一句话（${ex} 是执行键）`, 'info');
    }
  }

  async copyPrompt() {
    let text = this.state.prompt;
    // 「派活」标签的正文是工具名，要复制的是上一条「生成 / 修改」提示词（F7）
    if (this.state.tag === '派活') {
      const lp = findLastPrompt(this.state.session.turns);
      if (!lp) { this.notice('还没有可以复制的提示词：先说一句想要什么图', 'warn'); return false; }
      text = lp.text;
    }
    if (!text) { this.notice('还没有提示词可复制', 'warn'); return false; }
    try {
      if (!this.d.clipboard) throw new Error('这个浏览器不让写剪贴板');
      await this.d.clipboard.writeText(text);
      this.setStep('copy', { status: 'done', note: '已复制' });
      this.notice('已复制：切到生图软件，粘贴、提交', 'ok', 3000);
      return true;
    } catch (e) {
      // 录音 / 翻译 / 派活途中点了「复制」也可能走到这里：只提示，不动手上那一步
      this.failSoft('copy', new ApiError('复制失败：' + (e.message || e), { kind: 'device' }));
      return false;
    }
  }

  async dispatch(opts = {}) {
    const s = this.state;
    if (!stageInfo(s.stage).dispatch) return this.copyPrompt();
    if (this.guardBusy()) return false;
    if (!s.prompt || !s.tag) { this.notice(`先按住 ${this.keyName('talk')} 说一句话`, 'info'); return false; }
    this.clearErrorTimer();
    const cfg = s.config || {};
    const stage = s.stage; // 要不要先确认按发起时的档位算（F6；派活中切档也已被忙碌守卫拦下）
    const sessId = s.session.id;
    const { tool, blocked } = resolveTool({ tag: s.tag, serverTarget: s.serverTarget, targetSaid: s.targetSaid, selectedId: s.target, tools: cfg.tools, config: cfg, stage });
    // 「再派一次」（这条已经派过）：照上次的底图和圈原样再来一版，不拿刚出的候选当底图，
    // 也不因为圈已经清掉就丢了圈（F10）。这期间又圈了新的地方，就按新圈、在眼前这张图上改。
    // 正在回看某一版时，按回看的那一版来。
    const prev = s.dispatched && s.plan && s.plan.baseId !== undefined && !s.browseId && !this.lassoNow()
      && (s.plan.baseId === null || versionOf(s.session, s.plan.baseId)) ? s.plan : null;
    const baseId = prev ? prev.baseId : baseVersionId(s);
    const plan = planDispatch({ tag: s.tag, prompt: s.prompt, tool, blocked, hasImage: !!baseId, lastPrompt: findLastPrompt(s.session.turns) });
    if (plan.kind === 'none') { this.notice(plan.message, 'warn'); return false; }
    if (plan.kind === 'error') { this.fail('dispatch', new ApiError(plan.message, { kind: 'request' })); return false; }
    const prevEdit = prev && plan.kind === 'edit' ? prev.edit || null : null;

    const ctrl = this.newCtrl();
    const t0 = this.d.now();
    const steps = { ...this.state.steps,
      dispatch: { status: 'active', ms: null, note: plan.toolName },
      make: { status: 'idle', ms: null, note: '' },
      adopt: { status: 'idle', ms: null, note: '' } };
    this.set({ phase: 'dispatching', plan: { kind: plan.kind, toolName: plan.toolName, reuse: plan.reuse || null, baseId, edit: prevEdit }, steps, error: null, makeStartedAt: t0, compare: false });

    // ---- 桌面工具：切前台、粘贴、回车 ----
    if (plan.kind === 'deliver') {
      try {
        const r = await this.d.api.deliver({ toolId: plan.toolId, text: plan.text }, { signal: ctrl.signal });
        if (ctrl !== this.ctrl) return false;
        this.ctrl = null;
        const ms = this.d.now() - t0;
        this.set({ steps: { ...this.state.steps,
          dispatch: { status: 'done', ms, note: plan.toolName },
          make: { status: 'done', ms: null, note: r.dryRun ? '演练：只算了步骤' : '已投递' },
          adopt: { status: 'skip', ms: null, note: '在 ' + plan.toolName + ' 里看结果' } },
        dispatched: true });
        this.set({ phase: restPhase(this.state) });
        this.notice(r.dryRun ? `演练模式：已算好投递到 ${plan.toolName} 的步骤` : `已投递到 ${plan.toolName}`, 'ok', 3000);
        return true;
      } catch (e) {
        if (isAbort(e) || ctrl !== this.ctrl) return false;
        this.ctrl = null;
        this.fail('dispatch', e);
        return false;
      }
    }

    // ---- 生图 / 改图 ----
    this.set({ steps: { ...this.state.steps, dispatch: { status: 'done', ms: null, note: plan.toolName }, make: { status: 'active', ms: null, note: plan.kind === 'edit' ? '改图中' : '生图中' } } });
    let version;
    let mask = null;
    let baseImg = null;
    const usedLasso = plan.kind === 'edit' ? (prevEdit ? prevEdit.lasso : this.lassoNow()) : null;
    try {
      if (plan.kind === 'generate') {
        const r = await this.d.api.generate({ prompt: plan.prompt, utterance: s.utterance, tag: plan.tag }, { signal: ctrl.signal });
        version = r.version;
      } else {
        const sess = this.state.session;
        const base = versionOf(sess, baseId);
        const body = { baseVersionId: baseId, instruction: plan.instruction, utterance: s.utterance };
        if (prevEdit) {
          if (prevEdit.markedImage) body.markedImage = prevEdit.markedImage;
          if (prevEdit.lasso) body.lasso = prevEdit.lasso;
          mask = prevEdit.mask || null;
          baseImg = prevEdit.baseImg || null;
        } else {
          const composite = this.state.composites[baseId];
          if (usedLasso || composite) {
            if (!this.d.loadImage) throw new ApiError('读图模块没加载上', { kind: 'device', step: 'make' });
            baseImg = await this.d.loadImage(composite || base.url);
            if (usedLasso) {
              body.markedImage = this.d.lasso.markedImage(baseImg, { quality: 0.92 });
              body.lasso = usedLasso;
              if (cfg.image && cfg.image.strictLasso && this.d.composite) {
                mask = this.d.lasso.maskCanvas(baseImg.naturalWidth || baseImg.width, baseImg.naturalHeight || baseImg.height, { dilate: 12, feather: 16 });
              }
            } else {
              body.markedImage = composite; // 严格圈选合成过的那一版，按它的样子接着改
            }
          }
          // 记下这次改图用的底图和圈，「再派一次」原样再来
          if (ctrl === this.ctrl) this.set({ plan: { ...this.state.plan, edit: { markedImage: body.markedImage || null, lasso: body.lasso || null, mask, baseImg } } });
        }
        const r = await this.d.api.edit(body, { signal: ctrl.signal });
        version = r.version;
      }
      if (ctrl !== this.ctrl) return false;
      if (!version || !version.id) throw new ApiError('服务端没有返回新版本', { kind: 'server', step: 'make' });
    } catch (e) {
      if (isAbort(e) || ctrl !== this.ctrl) return false;
      this.ctrl = null;
      this.fail('make', e);
      return false;
    }
    this.ctrl = null;
    // 派活途中会话被换掉了（正常路径已被忙碌守卫拦下，这里兜底）：结果留在原会话，别塞进新会话的版本条（F11）
    if (this.state.session.id !== sessId) {
      this.set({ steps: { ...this.state.steps, make: { status: 'skip', ms: null, note: '会话换了' } } });
      this.set({ phase: restPhase(this.state) });
      this.notice('会话已经换了：这一版留在原来的会话里', 'warn', 3200);
      return false;
    }

    const sess = this.state.session;
    const versions = [...(sess.versions || []).filter((v) => v.id !== version.id), version];
    const session = { ...sess, versions };
    const label = versionLabel(session, version.id);
    const makeMs = version.ms || (this.d.now() - t0);
    this.set({ session, steps: { ...this.state.steps, make: { status: 'done', ms: makeMs, note: label } }, dispatched: true });
    if (usedLasso && this.d.lasso) { try { this.d.lasso.clear(); } catch { /* ignore */ } }

    if (mask && baseImg) {
      try {
        const url = await this.d.composite(baseImg, version.url, mask);
        if (url) this.set({ composites: { ...this.state.composites, [version.id]: url } });
      } catch (e) { console.warn('严格圈选合成失败', e); }
    }

    if (!opts.force && needsConfirm(cfg, stage)) {
      this.set({ candidateId: version.id, browseId: null, steps: { ...this.state.steps, adopt: { status: 'active', ms: null, note: '等你点头' } } });
      this.set({ phase: restPhase(this.state) });
      this.notice(`新版本 ${label} · ${this.keyName('execute')} 采用 · ${this.keyName('cancel')} 退回`, 'ok', 3600);
      return true;
    }
    try {
      const r = await this.d.api.setCurrent(version.id);
      this.applySession(r.session, { keepRun: true });
      this.set({ candidateId: null, browseId: null, steps: { ...this.state.steps, adopt: { status: 'done', ms: null, note: label } } });
      this.set({ phase: restPhase(this.state) });
      this.notice(`已更新到 ${label} · ${this.keyName('cancel')} 可撤销`, 'ok', 3200);
      return true;
    } catch (e) {
      this.fail('adopt', e);
      return false;
    }
  }

  async adopt(id) {
    if (this.guardBusy()) return false; // 派活 / 录音途中点横幅「采用」：不改相位（F1/F2）
    const sess = this.state.session;
    if (!id || !versionOf(sess, id)) { this.notice('没有可采用的版本', 'warn'); return false; }
    try {
      const r = await this.d.api.setCurrent(id);
      const label = versionLabel(sess, id);
      const wasCandidate = id === this.state.candidateId;
      this.applySession(r.session, { keepRun: true });
      const rejected = this.state.rejected.filter((x) => x !== id);
      this.saveRejected(rejected);
      this.set({ candidateId: wasCandidate ? null : this.state.candidateId, browseId: null, rejected,
        steps: { ...this.state.steps, adopt: { status: 'done', ms: null, note: label } } });
      this.settle();
      this.notice(wasCandidate ? `已采用 ${label}` : `已切回 ${label}`, 'ok');
      return true;
    } catch (e) {
      // 等服务端期间可能已经开始派活 / 录音：失败也别把那边的相位改掉（和 settle 同一条规矩）
      this.failSoft('adopt', e, '采用没成功');
      return false;
    }
  }

  reject() {
    if (this.guardBusy()) return false; // 同 adopt（F1/F2）
    const id = this.state.candidateId;
    if (!id) return false;
    const label = versionLabel(this.state.session, id);
    const rejected = [...new Set([...this.state.rejected, id])];
    this.saveRejected(rejected);
    this.set({ candidateId: null, rejected, steps: { ...this.state.steps, adopt: { status: 'skip', ms: null, note: '已退回' } } });
    this.set({ phase: restPhase(this.state) });
    this.notice(`已退回 ${label}，还留在版本条里`, 'info');
    return true;
  }

  async undo() {
    const sess = this.state.session;
    if (!versionOf(sess, sess.currentId)) { this.notice('还没有作品，没什么可撤销的', 'info'); return false; }
    const to = undoTargetId(sess);
    if (!to) { this.notice('已经是最早的一版了', 'info'); return false; }
    try {
      const r = await this.d.api.setCurrent(to);
      this.applySession(r.session, { keepRun: true });
      this.notice(`已撤销，回到 ${versionLabel(this.state.session, to)}`, 'info');
      return true;
    } catch (e) {
      this.failSoft('adopt', e, '撤销没成功'); // 同 adopt
      return false;
    }
  }

  // ---------- 取消 ----------
  async cancel() {
    const l = this.d.lasso;
    const step = cancelStep(this.state, { lassoHas: !!(l && l.hasShape), lassoDrawing: !!(l && l.drawing) });
    switch (step) {
      case 'discard-recording': {
        this.talkSeq++;
        if (this.handleMicActive()) this.d.router.handleRecord(false).catch(noop);
        try { await this.d.recorder.cancel(); } catch { /* ignore */ }
        this.set({ phase: restPhase(this.state), steps: freshSteps() });
        this.notice('这段录音丢掉了', 'info');
        return;
      }
      case 'abort': {
        const ph = this.abortBusy();
        this.notice(ph === 'dispatching' ? '已取消，提示词还在' : '已取消', 'info');
        return;
      }
      case 'stop-prerun':
        // 预跑几乎全程都在忙碌相位：停预跑要连同手上这一步一起中止，不然后面几句照样花钱（F3）
        this.preRunStop = true;
        if (this.isBusy()) this.abortBusy();
        this.notice('预跑停下了', 'info');
        return;
      case 'exit-browse':
        this.set({ browseId: null });
        this.notice('回到当前版本', 'info');
        return;
      case 'clear-lasso':
        if (this.lassoByKey) { try { l.followPointer(false); } catch { /* ignore */ } this.lassoByKey = false; }
        try { l.clear(); } catch { /* ignore */ }
        this.notice('圈清掉了', 'info');
        return;
      case 'reject':
        this.reject();
        return;
      case 'clear-prompt':
        this.set({ prompt: '', tag: '', utterance: '', streaming: false, dispatched: false, plan: null, steps: freshSteps(), error: null });
        this.set({ phase: restPhase(this.state) });
        this.notice('提示词清空了', 'info');
        return;
      case 'undo':
        await this.undo();
        return;
      default:
        this.notice('没有可以撤销的了', 'info');
    }
  }

  // ---------- 目标、对比、圈选、档位 ----------
  cycleTarget() {
    const s = this.state;
    const list = availableTargets(s.config && s.config.tools, s.stage);
    if (!list.length) { this.notice('这一档还不能派活', 'info'); return; }
    if (list.length === 1) { this.set({ target: list[0].id }); this.notice(`只有一个目标：${list[0].name}`, 'info'); return; }
    const id = nextTargetId(list, s.target);
    this.set({ target: id });
    this.notice(`派给：${list.find((t) => t.id === id).name}`, 'info');
  }
  selectTarget(id) {
    const list = availableTargets(this.state.config && this.state.config.tools, this.state.stage);
    if (list.some((t) => t.id === id)) this.set({ target: id });
  }

  compareDown() {
    if (!stageInfo(this.state.stage).canvas) return;
    if (this.state.compare) return;
    if (!compareTargetId(this.state)) { this.notice('没有上一版可以对比', 'info'); return; }
    this.set({ compare: true });
  }
  compareUp() { if (this.state.compare) this.set({ compare: false }); }

  browse(id) {
    const s = this.state;
    if (!versionOf(s.session, id)) return;
    if (id === s.session.currentId && !s.candidateId) { this.set({ browseId: null }); return; }
    if (id === s.candidateId) { this.set({ browseId: null }); return; }
    this.set({ browseId: id });
    this.notice(`正在看 ${versionLabel(s.session, id)} · ${this.keyName('execute')} 切回这一版 · ${this.keyName('cancel')} 返回`, 'info', 3200);
  }

  exitBrowse() {
    if (this.state.browseId) this.set({ browseId: null });
  }

  lassoDown() {
    const s = this.state;
    const l = this.d.lasso;
    if (!stageInfo(s.stage).lasso) { this.notice('圈选在第 4 档开放', 'info'); return; }
    if (!l) { this.notice('圈选模块没加载上', 'warn'); return; }
    if (s.phase === 'listening') { this.notice('说完再圈', 'warn'); return; }
    if (!baseVersionId(s)) { this.notice('先有一张图才能圈', 'info'); return; }
    if (l.drawing) return; // 鼠标正在画，别抢
    this.lassoByKey = true;
    try { l.followPointer(true); } catch (e) { console.error(e); }
  }
  lassoUp() {
    if (!this.lassoByKey) return;
    this.lassoByKey = false;
    try { this.d.lasso.followPointer(false); } catch (e) { console.error(e); }
  }

  // Lasso 回调（main.js 接到 Lasso 构造参数上）
  onLassoChange() {
    const l = this.d.lasso;
    if (!l) return;
    let bbox = null; let area = 0;
    if (l.hasShape) { try { bbox = l.bbox(); area = l.area(); } catch { /* ignore */ } }
    this.set({ lasso: { has: !!l.hasShape, drawing: !!l.drawing, bbox, area } });
  }
  onLassoBegin() {
    if (this.state.phase === 'listening') this.notice('圈画和说话一次只做一件', 'warn');
    this.onLassoChange();
  }
  onLassoEnd(valid) {
    this.onLassoChange();
    if (!valid) { this.notice('圈太小了，再圈一次', 'warn'); return; }
    const pct = Math.max(1, Math.round((this.state.lasso.area || 0) * 100));
    this.notice(`圈好了 · 约占画面 ${pct}% · 按住 ${this.keyName('talk')} 说要怎么改`, 'ok', 3000);
  }

  async setStage(n) {
    const st = stageInfo(n);
    if (st.n === this.state.stage) return;
    // 忙碌时不切档：结果回来要按哪一档的规矩处理（先确认 / 直接采用）会对不上（F6）
    if (this.guardBusy()) return;
    const cfg = this.state.config || {};
    const avail = availableTargets(cfg.tools, st.n);
    const target = avail.some((t) => t.id === this.state.target) ? this.state.target : defaultTargetId(cfg, st.n);
    const patch = { stage: st.n, target, compare: false };
    // 没画布的档：回看退出；候选留着但不算数（restPhase / 执行键 / 取消键都按档位屏蔽），切回有画布的档再接着用（F4）
    if (!st.canvas) patch.browseId = null;
    // 流程条要不要清，按「切过去以后停在哪个相位」算：切档前后都是待命才清。
    // 第 1 档里残留的候选让相位显示成 idle，切回有画布的档会恢复成 candidate，
    // 这时「采用 · 等你点头」和各段耗时要原样留着，不能看切档前的 idle 就清掉。
    const settles = ['idle', 'ready', 'candidate'].includes(this.state.phase);
    const after = settles ? restPhase({ ...this.state, ...patch }) : this.state.phase;
    patch.steps = this.state.phase === 'idle' && after === 'idle' ? freshSteps() : this.state.steps;
    this.set(patch);
    if (['idle', 'ready', 'candidate'].includes(this.state.phase)) this.set({ phase: restPhase(this.state) });
    // 录屏模式下不露镜号这类制作信息（script F3）
    const rec = !!(this.state.config && this.state.config.ui && this.state.config.ui.recordingMode);
    this.notice(rec ? `第 ${st.n} 档 · ${st.name}` : `第 ${st.n} 档 · ${st.name} · ${st.shots}`, 'info');
    try {
      const r = await this.d.api.putConfig({ stage: st.n });
      if (r && r.config) this.set({ config: r.config, issues: r.issues || [] });
    } catch (e) {
      this.notice('档位没存上：' + e.message, 'error');
    }
  }

  toggleCues() { this.set({ cuesVisible: !this.state.cuesVisible }); }

  setHandle(h) { this.set({ handle: { ...this.state.handle, ...(h || {}) } }); }

  // ---------- 配置、密钥、会话 ----------
  async updateConfig(partial) {
    const r = await this.d.api.putConfig(partial);
    const config = r.config;
    const patch = { config, issues: r.issues || [] };
    if (partial && partial.stage) patch.stage = stageInfo(config.stage).n;
    const avail = availableTargets(config.tools, patch.stage || this.state.stage);
    if (!avail.some((t) => t.id === this.state.target)) patch.target = defaultTargetId(config, patch.stage || this.state.stage);
    if (partial && partial.ui && ('recordingMode' in partial.ui || 'showCues' in partial.ui)) {
      patch.cuesVisible = config.ui.showCues !== false && !config.ui.recordingMode;
    }
    this.set(patch);
    return config;
  }

  async saveKey(key) {
    const r = await this.d.api.saveKey(key);
    this.set({ keys: r.keys || this.state.keys });
    return r.check ? { ...r.check, warning: r.warning || '' } : (r.warning ? { ok: true, warning: r.warning } : null);
  }
  async importKey(body) {
    const r = await this.d.api.importKey(body);
    this.set({ keys: r.keys || this.state.keys });
    return r.check ? { ...r.check, warning: r.warning || '' } : (r.warning ? { ok: true, warning: r.warning } : null);
  }
  async deleteKey() {
    const r = await this.d.api.deleteKey();
    this.set({ keys: r.keys || { dashscope: { has: false, source: '', last4: '' } }, check: null });
  }
  async runCheck() {
    this.set({ check: { running: true, results: null } });
    try {
      const r = await this.d.api.check();
      this.set({ check: { running: false, ok: !!r.ok, results: r.results || {}, at: this.d.now() } });
      return r;
    } catch (e) {
      this.set({ check: { running: false, ok: false, results: null, error: e.message } });
      throw e;
    }
  }
  dismissWelcome({ remember = false } = {}) {
    if (remember) this.storageSet('daimao.skipWelcome', '1');
    this.set({ welcome: false });
  }
  showWelcome() { this.set({ welcome: true }); }

  applySession(session, { keepRun = false } = {}) {
    const sess = normalizeSession(session);
    const changed = sess.id !== this.state.session.id;
    // 同一个会话：服务端返回的「最近几轮」比本地少时保留本地的（派活要靠它找上一条提示词）
    if (!changed && (this.state.session.turns || []).length > sess.turns.length) sess.turns = this.state.session.turns;
    const patch = { session: sess };
    if (changed) {
      Object.assign(patch, {
        rejected: this.loadRejected(sess.id), candidateId: null, browseId: null, compare: false, composites: {},
      });
    }
    if (changed && !keepRun) {
      Object.assign(patch, { utterance: '', prompt: '', tag: '', dispatched: false, plan: null, steps: freshSteps(), error: null, phase: 'idle' });
    }
    this.set(patch);
  }
  // 忙碌时不换会话（F11）：抛错让设置抽屉把原因写出来
  busySessionError() {
    if (!this.isBusy()) return null;
    return new ApiError(`${busyMessage(this.state.phase)}：等这一步做完（或关掉设置按 ${this.keyName('cancel')} 停下），再换会话`, { kind: 'busy' });
  }
  async newSession() {
    const busy = this.busySessionError();
    if (busy) throw busy;
    const r = await this.d.api.newSession();
    this.applySession(r.session);
    this.notice('开了一个新会话', 'ok');
  }
  async openSession(id) {
    const busy = this.busySessionError();
    if (busy) throw busy;
    const r = await this.d.api.openSession(id);
    this.applySession(r.session);
    this.notice(`切到会话：${(r.session.versions || []).length} 个版本`, 'ok');
  }
  async importImage(dataUrl, name) {
    if (!stageInfo(this.state.stage).canvas) { this.notice('第 1 档没有画布，按 2 切到派活档再拖图', 'info'); return false; }
    if (this.guardBusy()) return false; // 同 adopt（F1）
    try {
      const r = await this.d.api.importImage({ dataUrl, name });
      if (r.session) this.applySession(r.session, { keepRun: true });
      else if (r.version) {
        const sess = this.state.session;
        this.set({ session: { ...sess, versions: [...sess.versions, r.version], currentId: r.version.id } });
      }
      this.set({ candidateId: null, browseId: null });
      this.settle();
      this.notice(`已导入为 ${versionLabel(this.state.session, r.version && r.version.id)}`, 'ok');
      return true;
    } catch (e) {
      this.failSoft('make', e, '导入没成功'); // 同 adopt
      return false;
    }
  }

  // ---------- 预跑（示例语音 → 识别 → 翻译 → 派活 → 采用） ----------
  async runSample(sample, { force = false } = {}) {
    const s = this.state;
    if (this.guardBusy()) return null;
    const cancelAt = this.cancelSeq;
    this.clearErrorTimer();
    const ctrl = this.newCtrl();
    const steps = freshSteps();
    steps.listen = { status: 'active', ms: null, note: '示例语音' };
    this.set({ phase: 'transcribing', steps, error: null, utterance: '', prompt: '', tag: '', dispatched: false, compare: false });
    // 「生成」类示例在已经有作品图时，判成「修改」才是对的（翻译官会在当前图上改）
    const expect = sample.expect === '生成' && baseVersionId(s) ? '修改' : sample.expect;
    const result = { file: sample.file, expect, text: '', tag: '', asrMs: null, translateMs: null, firstMs: null, makeMs: null, ok: false, error: '' };
    try {
      const b64 = await this.d.api.sampleBase64(sampleUrl(sample.file), { signal: ctrl.signal });
      const r = await this.d.api.asr({ wavBase64: b64 }, { signal: ctrl.signal });
      if (ctrl !== this.ctrl) return null;
      this.ctrl = null;
      result.text = r.text || '';
      result.asrMs = r.ms ?? null;
      await this.runUtterance(result.text, { source: 'sample', listenMs: r.ms, force });
    } catch (e) {
      if (isAbort(e)) return null;
      this.fail('listen', e);
    }
    // 途中按了取消（翻译 / 出图被中止）：这一句不算数，别记成「✓」（F3）
    if (this.cancelSeq !== cancelAt) return null;
    const st = this.state.steps;
    result.tag = this.state.tag;
    result.translateMs = st.translate.ms;
    result.firstMs = st.translate.first ?? null;
    result.makeMs = st.make.ms;
    result.error = this.state.error ? this.state.error.message : '';
    result.ok = !this.state.error;
    // 标签对不上不算失败（真模型可能判得不一样），只在预跑表里提醒
    result.tagMatch = !expect || result.tag === expect;
    return result;
  }

  // 自动在画面中央圈一个椭圆（预跑「把这个放大一点」用）
  autoLasso() {
    const l = this.d.lasso;
    if (!l || !stageInfo(this.state.stage).lasso || !baseVersionId(this.state)) return false;
    try {
      l.clear();
      const N = 36;
      for (let i = 0; i <= N; i++) {
        const a = (i / N) * Math.PI * 2;
        const x = 0.5 + Math.cos(a) * 0.2;
        const y = 0.5 + Math.sin(a) * 0.18;
        if (i === 0) l.begin(x, y); else l.extend(x, y);
      }
      return l.end();
    } catch (e) { console.error(e); return false; }
  }

  async runAllSamples() {
    if (this.state.preRun.running) return;
    if (!stageInfo(this.state.stage).dispatch) { this.notice('整条链路预跑要在第 2 档以上（第 1 档不派活）', 'warn'); return; }
    this.preRunStop = false;
    const results = [];
    this.set({ preRun: { running: true, current: '', results } });
    for (const sample of SAMPLES) {
      if (this.preRunStop) break;
      this.set({ preRun: { running: true, current: sample.file, results: [...results] } });
      let lassoNote = '';
      if (sample.lasso) lassoNote = this.autoLasso() ? '自动圈了画面中央' : '这一档不能圈，没圈';
      const r = await this.runSample(sample, { force: true });
      if (!r) break;
      r.note = lassoNote;
      results.push(r);
      this.set({ preRun: { running: true, current: '', results: [...results] } });
      if (!r.ok) break;
    }
    this.set({ preRun: { running: false, current: '', results: [...results] } });
    const okN = results.filter((r) => r.ok).length;
    const offN = results.filter((r) => r.ok && r.tagMatch === false).length;
    const tail = offN ? `，${offN} 句标签和预期不一样` : '';
    const head = this.preRunStop ? '预跑停下了' : '预跑结束';
    this.notice(`${head}：${okN}/${SAMPLES.length} 句跑通${tail}`, okN === SAMPLES.length && !offN ? 'ok' : 'warn', 3600);
  }
}

function normalizeSession(s) {
  const x = s || {};
  return { id: x.id || '', createdAt: x.createdAt, updatedAt: x.updatedAt, currentId: x.currentId || null, versions: Array.isArray(x.versions) ? x.versions : [], turns: Array.isArray(x.turns) ? x.turns : [] };
}

// 录到静音时的说法。gate 是这次录音的闸门情况（{gateOpen, reclaimed}）：
// gateOpen＝这一句手柄麦闸门开了；reclaimed＝这一句开始时就该接管却没接上（接管掉了），收完音会重新接上
// （InputRouter 补发或 flow 自己发，谁先都行）。
// 用户刚做过的事（第 5 档接管、按住 V）别再让他做一遍——比如没有内置麦的 Mac mini，系统默认麦就是手柄麦。
export function silentMicText(isBoard, talkKey = '', { gateOpen = false, reclaimed = false } = {}) {
  if (isBoard && reclaimed) return '录到的是静音：手柄的接管刚才掉了，这一句手柄麦没放音；正在重新接管，再按住手柄 V 说一遍';
  if (isBoard && gateOpen) return '录到的是静音：手柄麦开着却没收到声音，凑近手柄再说一遍；还不行就去 设置 · 麦克风 换个麦';
  if (isBoard) return '录到的是静音：手柄麦要在第 5 档打开「接管手柄麦」、按住手柄 V 说话才放音；不用手柄说话就去 设置 · 麦克风 关掉「手柄麦优先」或换个麦';
  return `录到的是静音：看看麦克风是不是被静音了，或去 设置 · 麦克风 换一个${talkKey ? `，再按住 ${talkKey} 说` : ''}`;
}

// 启动器用 Chrome 应用窗口全屏打开，没有地址栏：给能照着做的步骤（DEV-7）
function micErrorText(e) {
  const name = e && e.name;
  if (name === 'NotAllowedError' || name === 'SecurityError') return '麦克风被拦了：鼠标移到屏幕顶部，点菜单栏 Chrome → 设置 → 隐私和安全 → 网站设置 → 麦克风，把 127.0.0.1 改成允许，回来按 ⌘R 刷新；如果是系统拦的，去 系统设置 → 隐私与安全性 → 麦克风 给 Chrome 打开';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return '找不到选中的麦克风：去 设置 · 麦克风 换一个';
  if (name === 'NotReadableError') return '麦克风被别的程序占着，关掉它再试';
  return (e && e.message) || '麦克风打不开';
}
