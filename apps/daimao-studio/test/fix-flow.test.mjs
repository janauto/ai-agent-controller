// 评审问题回归测试（flow 组）：忙碌守卫、档位与候选、预跑停止、再派一次、选麦与静音检测、横幅 / HUD 键帽文案。
// 全部假依赖：不碰 DOM、不联网、不花钱。
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  Flow, executeStep, cancelStep, restPhase, busyMessage, initialState, SILENT_PEAK, silentMicText,
} from '../public/js/flow.js';
import { ApiError } from '../public/js/api.js';
import { pickMic, GATED_BOARD_MIC_NAMES } from '../public/js/mic.js';
import { bannerHtml, utterSourceLabel, saidEmptyHtml } from '../public/js/view.js';
import { Hud } from '../public/js/hud.js';

// ---------- 假数据 ----------
const TOOLS = [
  { id: 'image-api', name: '我的生图软件', kind: 'image-api', enabled: true },
  { id: 'claude-code', name: 'Claude Code', kind: 'desktop', enabled: true },
];
const KEYS = { talk: ['Space', 'KeyV'], execute: ['Enter'], cancel: ['Escape'], lasso: ['KeyL'], cycle: ['KeyR'], compare: ['KeyC'] };
const CONFIG = {
  version: 1, stage: 1, tools: TOOLS, defaultImageTool: 'image-api', defaultCodeTool: 'claude-code',
  confirmApply: { 1: false, 2: false, 3: true, 4: true, 5: true },
  image: { size: '1024*1024', strictLasso: false },
  keys: KEYS,
  ui: { recordingMode: false, showCues: true, fontScale: 1 },
  audio: { deviceId: '', preferBoardMic: true, boardMicNames: ['Held-key microphone', 'AI KEY Mic POC'] },
  handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: false },
};
const V1 = { id: 'a1', parentId: null, kind: 'generate', url: '/files/a1.png' };
const V2 = { id: 'a2', parentId: 'a1', kind: 'edit', url: '/files/a2.png' };

const dev = (deviceId, label) => ({ kind: 'audioinput', deviceId, label });
const MICS = [dev('default', '默认 - MacBook Pro麦克风'), dev('builtin', 'MacBook Pro麦克风'), dev('board', 'Held-key microphone (cafe:4031)')];

function deferred() {
  let resolve; let reject;
  const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}
// 等到被中止才失败的请求（模拟 fetch + AbortController）
const hangUntilAbort = (signal) => new Promise((_, rej) => signal.addEventListener('abort', () => rej(new ApiError('已取消', { kind: 'abort' }))));
const flush = () => new Promise((r) => setTimeout(r, 0));

function fakeTimers() {
  let seq = 0; const q = new Map();
  return {
    setTimeout: (fn) => { const id = ++seq; q.set(id, fn); return id; },
    clearTimeout: (id) => q.delete(id),
    setInterval: () => 0, clearInterval: () => {},
    runAll() { const fns = [...q.values()]; q.clear(); fns.forEach((f) => f()); },
  };
}

function fakeLasso() {
  return {
    enabled: false, drawing: false, hasShape: false, cleared: 0,
    setEnabled(on) { this.enabled = on; if (!on) this.hasShape = false; },
    clear() { this.hasShape = false; this.cleared++; },
    bbox() { return { x: 0.3, y: 0.3, w: 0.4, h: 0.36 }; },
    area() { return 0.11; },
    markedImage() { return 'data:image/jpeg;base64,MARKED'; },
    maskCanvas() { return { mask: true }; },
    followPointer() {},
  };
}

function makeFlow({ stage = 1, versions = [], currentId = null, turns = [], config = {}, translate, overrides = {}, recorder: rec = {}, deps = {} } = {}) {
  const calls = [];
  let vSeq = 10;
  const session = { id: 's1', currentId, versions: [...versions], turns: [...turns] };
  const cfg = { ...CONFIG, ...config, stage };
  const api = {
    state: async () => ({ ok: true, version: '1.0.0', config: cfg, issues: [], keys: { dashscope: { has: true, source: 'keychain', last4: 'abcd' } }, session }),
    translate: translate || (async (body, h) => { calls.push(['translate', body]); h.onTag('生成'); h.onDelta('以深黑为底'); return { tag: '生成', text: '以深黑为底', ms: 900, firstMs: 300 }; }),
    generate: async (body) => { calls.push(['generate', body]); const v = { id: 'g' + (++vSeq), parentId: null, kind: 'generate', url: `/files/g${vSeq}.png`, ms: 2100 }; session.versions.push(v); return { ok: true, version: v }; },
    edit: async (body) => { calls.push(['edit', body]); const v = { id: 'e' + (++vSeq), parentId: body.baseVersionId, kind: 'edit', url: `/files/e${vSeq}.png`, ms: 3900 }; session.versions.push(v); return { ok: true, version: v }; },
    setCurrent: async (id) => { calls.push(['current', id]); session.currentId = id; return { ok: true, session: { ...session, versions: [...session.versions] } }; },
    deliver: async (body) => { calls.push(['deliver', body]); return { ok: true, dryRun: true }; },
    asr: async (body) => { calls.push(['asr', body]); return { ok: true, text: '帮我把背景改成五彩斑斓的黑', ms: 600 }; },
    putConfig: async (p) => { calls.push(['config', p]); return { ok: true, config: { ...cfg, ...p }, issues: [] }; },
    sampleBase64: async (url) => { calls.push(['sample', url]); return 'UklGRg=='; },
    newSession: async () => { calls.push(['newSession']); return { ok: true, session: { id: 's2', currentId: null, versions: [], turns: [] } }; },
    openSession: async (id) => { calls.push(['openSession', id]); return { ok: true, session: { id, currentId: null, versions: [], turns: [] } }; },
    importImage: async () => { calls.push(['import']); const v = { id: 'i1', kind: 'import', url: '/files/i1.png' }; return { ok: true, version: v }; },
    ...overrides,
  };
  const timers = fakeTimers();
  const lasso = fakeLasso();
  const copied = [];
  const recorder = {
    running: false, starts: [],
    async start(o) { this.starts.push(o); this.running = true; return { label: 'MacBook 麦克风', sampleRate: 16000 }; },
    async stop() { this.running = false; return { wavBase64: 'AAAA', durationMs: 1200, sampleRate: 16000, peak: 0.3 }; },
    async cancel() { this.running = false; calls.push(['rec-cancel']); },
    ...rec,
  };
  const flow = new Flow({
    api, lasso, recorder, ...timers,
    clipboard: { writeText: async (t) => { copied.push(t); } },
    loadImage: async (url) => ({ url, naturalWidth: 1024, naturalHeight: 1024 }),
    composite: async () => 'data:image/jpeg;base64,COMPOSITE',
    now: (() => { let t = 1000; return () => (t += 10); })(),
    ...deps,
  });
  return { flow, api, calls, timers, lasso, copied, recorder, session };
}

const editTranslate = (text = '整体更高级') => async (b, h) => { h.onTag('修改'); h.onDelta(text); return { tag: '修改', text, ms: 800 }; };

// ======================= flow/F1 · F6 · F11：忙碌守卫 =======================
test('F1/F6/F11：派活途中点「采用 / 退回」、拖图、切档、换会话都被拦下，派活不被打断也不重复', async () => {
  const pending = deferred();
  let editN = 0;
  const { flow, calls } = makeFlow({ stage: 3, versions: [V1], currentId: 'a1', translate: editTranslate() });
  await flow.boot();
  await flow.runUtterance('再高级一点');
  await flow.execute(); // 第一次改图 → 候选
  const cand = flow.state.candidateId;
  assert.ok(cand);
  // 第二句：候选还在，直接再改
  flow.d.api.edit = async (body, { signal }) => { editN++; calls.push(['edit', body]); await Promise.race([pending.promise, hangUntilAbort(signal)]); return { version: { id: 'e99', parentId: body.baseVersionId, kind: 'edit', url: '/files/e99.png', ms: 1 } }; };
  await flow.runUtterance('低调地炸一下');
  const p = flow.execute();
  await flush();
  assert.equal(flow.state.phase, 'dispatching');

  assert.equal(await flow.adopt(cand), false);
  assert.equal(flow.state.phase, 'dispatching', '采用不能把 dispatching 改掉');
  assert.equal(flow.state.notice.text, busyMessage('dispatching'));
  assert.equal(flow.reject(), false);
  assert.equal(flow.state.candidateId, cand);
  assert.equal(await flow.importImage('data:image/png;base64,AA', 'x.png'), false);
  await flow.setStage(1);
  assert.equal(flow.state.stage, 3, '派活中不切档（F6）');
  await assert.rejects(flow.newSession(), /再换会话/);
  await assert.rejects(flow.openSession('s9'), /再换会话/);
  assert.ok(!calls.some((c) => ['current', 'import', 'newSession', 'openSession'].includes(c[0])));
  assert.equal(executeStep(flow.state), 'hint-busy');

  pending.resolve();
  await p;
  assert.equal(editN, 1, '只发了一次改图');
  assert.equal(flow.state.candidateId, 'e99');
  assert.equal(flow.state.phase, 'candidate', '第 3 档的结果照样先给人看');
});

test('F1：采用等服务端回话期间又开始派活（手柄 L 同时触发执行和按钮点击）→ 采用收尾不改掉 dispatching', async () => {
  const cur = deferred();
  const gen = deferred();
  const { flow, calls } = makeFlow({ stage: 3, versions: [V1], currentId: 'a1', translate: editTranslate() });
  await flow.boot();
  await flow.runUtterance('再高级一点');
  await flow.execute();
  const cand = flow.state.candidateId;
  const realSet = flow.d.api.setCurrent;
  flow.d.api.setCurrent = async (id) => { await cur.promise; return realSet(id); };
  flow.d.api.edit = async (body) => { calls.push(['edit', body]); await gen.promise; return { version: { id: 'e77', parentId: body.baseVersionId, kind: 'edit', url: '/e77.png', ms: 1 } }; };
  const pa = flow.adopt(cand);
  const pd = flow.dispatch(); // 「再派一次」
  await flush();
  assert.equal(flow.state.phase, 'dispatching');
  cur.resolve();
  await pa;
  assert.equal(flow.state.phase, 'dispatching', '采用的收尾不改掉派活中的相位');
  assert.equal(executeStep(flow.state), 'hint-busy');
  gen.resolve();
  await pd;
  assert.equal(flow.state.candidateId, 'e77');
});

test('F1 残留：采用等服务端回话期间又开始派活，采用失败 → 只提示，不把 dispatching 改成 error，3 秒后也不回落', async () => {
  const cur = deferred();
  const gen = deferred();
  const { flow, calls, timers } = makeFlow({ stage: 3, versions: [V1], currentId: 'a1', translate: editTranslate() });
  await flow.boot();
  await flow.runUtterance('再高级一点');
  await flow.execute();
  const cand = flow.state.candidateId;
  flow.d.api.setCurrent = async () => { await cur.promise; throw new ApiError('这个版本找不到了', { kind: 'request' }); };
  flow.d.api.edit = async (body, { signal }) => { calls.push(['edit', body]); await Promise.race([gen.promise, hangUntilAbort(signal)]); return { version: { id: 'e77', parentId: body.baseVersionId, kind: 'edit', url: '/e77.png', ms: 1 } }; };
  const editsBefore = calls.filter((c) => c[0] === 'edit').length;
  const pa = flow.adopt(cand);
  const pd = flow.dispatch(); // 「再派一次」
  await flush();
  assert.equal(flow.state.phase, 'dispatching');
  cur.resolve();
  assert.equal(await pa, false);
  assert.equal(flow.state.phase, 'dispatching', '采用失败不改掉派活中的相位');
  assert.equal(flow.state.error, null, '不写 state.error（预跑靠它判成败）');
  assert.equal(flow.state.notice.tone, 'error');
  assert.match(flow.state.notice.text, /采用没成功：这个版本找不到了/);
  assert.equal(flow.state.steps.adopt.status, 'error', '流程条「采用」节点标红');
  assert.equal(flow.state.steps.make.status, 'active', '「做」节点还是生图中，不被盖掉');
  assert.equal(executeStep(flow.state), 'hint-busy', '忙碌罩还在，执行键不会当成「采用」');
  timers.runAll(); // 3 秒错误计时（不该有）
  assert.equal(flow.state.phase, 'dispatching');
  // 这时按说话键：照旧被拦下，不会悄悄中止付费改图
  await flow.talkDown();
  assert.equal(flow.state.phase, 'dispatching');
  gen.resolve();
  assert.equal(await pd, true);
  assert.equal(calls.filter((c) => c[0] === 'edit').length - editsBefore, 1, '再派一次只发了一次改图');
  assert.equal(flow.state.candidateId, 'e77');
  assert.equal(flow.state.phase, 'candidate');
});

test('F1 残留：导入图 / 撤销等服务端期间开始录音，随后失败 → 不改 listening，松开照常识别', async () => {
  const imp = deferred();
  const { flow, calls, timers, recorder } = makeFlow({ stage: 3, versions: [V1, V2], currentId: 'a2', overrides: {
    importImage: async () => { await imp.promise; throw new ApiError('图太大了', { kind: 'request' }); },
  } });
  await flow.boot();
  const pi = flow.importImage('data:image/png;base64,AA', 'x.png');
  await flow.talkDown();
  assert.equal(flow.state.phase, 'listening');
  imp.resolve();
  assert.equal(await pi, false);
  assert.equal(flow.state.phase, 'listening');
  assert.match(flow.state.notice.text, /导入没成功：图太大了/);
  timers.runAll();
  assert.equal(flow.state.phase, 'listening');
  assert.equal(recorder.running, true);
  await flow.talkUp();
  assert.equal(calls.filter((c) => c[0] === 'asr').length, 1, '这段录音照常送去识别');
  // 撤销同理
  const und = deferred();
  flow.d.api.setCurrent = async () => { await und.promise; throw new ApiError('撤销失败', { kind: 'request' }); };
  flow.set({ prompt: '', tag: '', dispatched: false, phase: 'idle' });
  const pu = flow.undo();
  await flow.talkDown();
  und.resolve();
  assert.equal(await pu, false);
  assert.equal(flow.state.phase, 'listening');
  assert.match(flow.state.notice.text, /撤销没成功/);
  // 不忙时失败照旧走 fail：相位进 error，3 秒后回落
  await flow.cancel();
  flow.d.api.setCurrent = async () => { throw new ApiError('撤销失败', { kind: 'request' }); };
  await flow.undo();
  assert.equal(flow.state.phase, 'error');
  timers.runAll();
  assert.notEqual(flow.state.phase, 'error');
});

test('F11 兜底：派活途中会话被换掉，结果不塞进新会话的版本条', async () => {
  const pending = deferred();
  const { flow } = makeFlow({ stage: 3, overrides: {
    generate: async () => { await pending.promise; return { version: { id: 'g1', url: '/files/g1.png', ms: 1 } }; },
  } });
  await flow.boot();
  await flow.runUtterance('来一张发布会主视觉');
  const p = flow.execute();
  await flush();
  flow.set({ session: { id: 's2', currentId: null, versions: [], turns: [] } }); // 绕过守卫的换会话
  pending.resolve();
  assert.equal(await p, false);
  assert.deepEqual(flow.state.session.versions, []);
  assert.equal(flow.state.candidateId, null);
  assert.notEqual(flow.state.phase, 'dispatching');
  assert.match(flow.state.notice.text, /会话已经换了/);
});

// ======================= flow/F2：录音中点横幅 =======================
test('F2：按住说话时点横幅「退回」被拦下，松开照常识别；相位被意外改掉时松开会收掉麦克风', async () => {
  const { flow, calls, recorder } = makeFlow({ stage: 3, versions: [V1, V2], currentId: 'a1' });
  await flow.boot();
  flow.set({ candidateId: 'a2', phase: 'candidate' });
  await flow.talkDown();
  assert.equal(flow.state.phase, 'listening');
  assert.equal(flow.reject(), false);
  assert.equal(await flow.adopt('a2'), false);
  assert.equal(flow.state.phase, 'listening');
  assert.equal(flow.state.candidateId, 'a2');
  await flow.talkUp();
  assert.equal(recorder.running, false);
  assert.ok(calls.some((c) => c[0] === 'asr'));
  // 兜底：相位被改掉（不该发生），麦克风还开着
  await flow.talkDown();
  assert.equal(recorder.running, true);
  flow.state.phase = 'idle';
  await flow.talkUp();
  assert.equal(recorder.running, false, '麦克风收掉了');
  assert.equal(calls.filter((c) => c[0] === 'asr').length, 1, '不把这段送去识别');
});

test('F1 残留 / F2：录音中点「复制」而剪贴板失败 → 不把 listening 改成 error，松开照常识别', async () => {
  const { flow, calls, recorder, timers } = makeFlow({ stage: 3, versions: [V1], currentId: 'a1' });
  await flow.boot();
  await flow.runUtterance('来一张');
  flow.d.clipboard = { writeText: async () => { throw new Error('不让写'); } };
  await flow.talkDown();
  assert.equal(await flow.copyPrompt(), false);
  assert.equal(flow.state.phase, 'listening');
  assert.equal(flow.state.error, null);
  assert.match(flow.state.notice.text, /复制失败/);
  assert.equal(flow.state.steps.copy.status, 'error');
  timers.runAll();
  assert.equal(flow.state.phase, 'listening');
  assert.equal(recorder.running, true);
  await flow.talkUp();
  assert.equal(recorder.running, false);
  assert.equal(calls.filter((c) => c[0] === 'asr').length, 1, '录音没被丢掉');
  // 翻译途中复制失败：streaming 不被复位
  const tr = deferred();
  flow.d.api.translate = async (b, h) => { h.onTag('生成'); h.onDelta('半截'); await tr.promise; return { tag: '生成', text: '整句', ms: 1 }; };
  const pr = flow.runUtterance('再来一张');
  await flush();
  assert.equal(flow.state.phase, 'translating');
  flow.set({ tag: '生成' });
  await flow.copyPrompt();
  assert.equal(flow.state.streaming, true, '翻译还在流，不被旁支失败打断');
  assert.equal(flow.state.phase, 'translating');
  tr.resolve();
  await pr;
  assert.equal(flow.state.prompt, '整句');
});

// ======================= flow/F3：预跑中按取消 =======================
test('F3：预跑生图途中按取消 → 中止这一步、整条停下，被中止的那句不记「✓」，后面几句不再花钱', async () => {
  const genCalled = deferred();
  let genN = 0;
  const { flow } = makeFlow({ stage: 4, overrides: {
    generate: (body, { signal }) => { genN++; genCalled.resolve(); return hangUntilAbort(signal); },
  } });
  await flow.boot();
  const p = flow.runAllSamples();
  await genCalled.promise;
  assert.equal(flow.state.phase, 'dispatching');
  assert.equal(cancelStep(flow.state), 'stop-prerun');
  await flow.cancel();
  await p;
  assert.equal(genN, 1);
  assert.equal(flow.state.preRun.running, false);
  assert.equal(flow.state.preRun.results.length, 0, '被中止的那句不算跑通');
  assert.match(flow.state.notice.text, /预跑停下了/);
  assert.notEqual(flow.state.phase, 'dispatching');
});

test('F3：cancelStep 预跑优先于中止请求（纯函数）', () => {
  const b = { ...initialState(), stage: 4, preRun: { running: true } };
  for (const phase of ['transcribing', 'translating', 'dispatching']) assert.equal(cancelStep({ ...b, phase }), 'stop-prerun');
  assert.equal(cancelStep({ ...b, phase: 'translating', preRun: { running: false } }), 'abort');
});

// ======================= flow/F4：第 1 档的残留回看 / 候选 =======================
test('F4：回看中切到第 1 档 → 退出回看；执行键复制，不去服务端改当前版', async () => {
  const { flow, calls, copied } = makeFlow({ stage: 3, versions: [V1, V2], currentId: 'a2' });
  await flow.boot();
  flow.browse('a1');
  assert.equal(flow.state.browseId, 'a1');
  await flow.setStage(1);
  assert.equal(flow.state.browseId, null);
  await flow.runUtterance('帮我把背景改成五彩斑斓的黑', { source: 'cue' });
  assert.equal(executeStep(flow.state), 'copy');
  await flow.execute();
  assert.deepEqual(copied, ['以深黑为底']);
  assert.ok(!calls.some((c) => c[0] === 'current'));
});

test('F4：候选留着切到第 1 档 → 不进 candidate、执行 / 取消不碰它；切回第 3 档候选还在', async () => {
  const { flow, calls, timers } = makeFlow({ stage: 3, versions: [V1], currentId: 'a1' });
  await flow.boot();
  await flow.runUtterance('来一张');
  await flow.execute();
  const cand = flow.state.candidateId;
  assert.equal(flow.state.phase, 'candidate');
  await flow.setStage(1);
  assert.equal(flow.state.phase, 'idle');
  assert.notEqual(executeStep(flow.state), 'adopt');
  assert.notEqual(cancelStep(flow.state), 'reject');
  await flow.cancel();
  assert.equal(flow.state.candidateId, cand, '第 1 档按取消不会在看不见的画布上退回候选');
  assert.ok(!calls.some((c) => c[0] === 'current'));
  // 出错 3 秒后回落的相位也不能是 candidate
  flow.fail('copy', new ApiError('复制失败', { kind: 'device' }));
  timers.runAll();
  assert.equal(flow.state.phase, 'idle');
  assert.equal(restPhase(flow.state), 'idle');
  // 第 1 档 HUD 不会出现「新版本 · 回车 采用」
  assert.doesNotMatch(hudView(flow.state).html, /采用/);
  await flow.setStage(3);
  assert.equal(flow.state.phase, 'candidate');
  assert.equal(executeStep(flow.state), 'adopt');
});

// ======================= flow/F5：说话键打断翻译 =======================
test('F5：翻译中按说话键、太短松开 → 不留 streaming 和半截提示词，候选相位能回来', async () => {
  const delta = deferred();
  const { flow, recorder } = makeFlow({ stage: 3, versions: [V1, V2], currentId: 'a1', translate: async (b, h) => { h.onTag('生成'); h.onDelta('半截'); delta.resolve(); return hangUntilAbort(h.signal); } });
  await flow.boot();
  flow.set({ candidateId: 'a2', phase: 'candidate' });
  const p = flow.runUtterance('一句很长的话');
  await delta.promise;
  assert.equal(flow.state.streaming, true);
  recorder.stop = async () => { recorder.running = false; return null; };
  await flow.talkDown();
  await p;
  assert.equal(flow.state.streaming, false);
  assert.equal(flow.state.prompt, '');
  await flow.talkUp();
  assert.match(flow.state.notice.text, /太短/);
  assert.equal(flow.state.phase, 'candidate');
  assert.equal(flow.state.streaming, false);
  assert.equal(executeStep(flow.state), 'adopt');
});

test('F5：清空提示词时一并复位 streaming', async () => {
  const { flow } = makeFlow({ stage: 3 });
  await flow.boot();
  flow.set({ prompt: '半截', tag: '', streaming: true, phase: 'idle' });
  await flow.cancel();
  assert.equal(flow.state.prompt, '');
  assert.equal(flow.state.streaming, false);
});

// ======================= flow/F7：第 1 档「派活」标签复制 =======================
test('F7：第 1 档说「交给生图软件」→ 复制的是上一条提示词，不是工具名', async () => {
  const relay = async (b, h) => { h.onTag('派活'); h.onDelta('我的生图软件'); return { tag: '派活', text: '我的生图软件', target: 'image-api' }; };
  const a = makeFlow({ stage: 1, turns: [{ tag: '生成', text: '以深黑为底', utterance: 'x' }], translate: relay });
  await a.flow.boot();
  await a.flow.runUtterance('把刚才的提示词交给我设置的生图软件');
  assert.match(a.flow.state.notice.text, /第一次造物还不会派活/);
  assert.equal(a.flow.state.plan.reuse.text, '以深黑为底');
  await a.flow.execute();
  assert.deepEqual(a.copied, ['以深黑为底']);
  // 没有上一条提示词：不复制工具名
  const b = makeFlow({ stage: 1, translate: relay });
  await b.flow.boot();
  await b.flow.runUtterance('交给生图软件');
  await b.flow.execute();
  assert.deepEqual(b.copied, []);
  assert.match(b.flow.state.notice.text, /还没有可以复制的提示词/);
});

// ======================= flow/F8：翻译中途出错 =======================
test('F8：翻译中途断了 → 半截提示词清掉，执行键不会把它派出去', async () => {
  const { flow, calls, timers } = makeFlow({ stage: 3, translate: async (b, h) => { h.onTag('生成'); h.onDelta('一只猫在'); throw new ApiError('翻译中途断了', { kind: 'server', step: 'translate' }); } });
  await flow.boot();
  await flow.runUtterance('一只猫在月球上');
  assert.equal(flow.state.phase, 'error');
  assert.equal(flow.state.prompt, '');
  assert.equal(flow.state.tag, '');
  assert.equal(executeStep(flow.state), 'hint-empty');
  await flow.execute();
  timers.runAll();
  assert.equal(flow.state.phase, 'idle');
  assert.ok(!calls.some((c) => c[0] === 'generate'));
});

// ======================= flow/F9：横幅 / HUD 键帽和真实动作一致 =======================
function hudView(s) {
  const node = () => ({ dataset: {}, classList: { add() {}, remove() {} }, querySelectorAll: () => [], querySelector: () => null });
  const hud = new Hud({ innerHTML: '', querySelector: node });
  return hud.phaseView(s);
}

test('F9：候选横幅只在回车真的「采用」时画回车键帽；忙碌时按钮 disabled', () => {
  const session = { id: 's', currentId: 'a1', versions: [V1, V2], turns: [] };
  const base = { ...initialState(), stage: 4, config: { ...CONFIG, stage: 4 }, session, candidateId: 'a2', phase: 'candidate', dispatched: true, prompt: 'p', tag: '修改' };
  const plain = bannerHtml(base);
  assert.match(plain, /<kbd>回车<\/kbd>采用/);
  assert.match(plain, /<kbd>Esc<\/kbd>退回/);
  assert.doesNotMatch(plain, /disabled/);
  // A：有候选时得到反问 → 回车只是提示圈选
  const ask = bannerHtml({ ...base, phase: 'ready', dispatched: false, tag: '反问', prompt: '哪里？' });
  assert.doesNotMatch(ask, /<kbd>回车<\/kbd>采用/);
  assert.match(ask, /<kbd>Esc<\/kbd>退回/);
  // B：有候选时说了新的一句 → 回车是派活
  const fresh = bannerHtml({ ...base, phase: 'ready', dispatched: false, tag: '修改', prompt: '再改改' });
  assert.doesNotMatch(fresh, /<kbd>回车<\/kbd>/);
  // 有圈时 Esc 先清圈
  const lassoed = bannerHtml({ ...base, lasso: { has: true, drawing: false } });
  assert.doesNotMatch(lassoed, /<kbd>Esc<\/kbd>退回/);
  // 忙碌：按钮 disabled（F1）
  const busy = bannerHtml({ ...base, phase: 'dispatching' });
  assert.equal((busy.match(/disabled/g) || []).length, 2);
  // 回看
  const browse = bannerHtml({ ...base, candidateId: null, browseId: 'a1', phase: 'idle' });
  assert.match(browse, /<kbd>回车<\/kbd>切回这一版/);
  assert.match(browse, /<kbd>Esc<\/kbd>回到当前/);
  assert.equal(bannerHtml({ ...base, candidateId: null }), '');
});

test('F9：HUD 键帽按 executeStep / cancelStep 写（回看时说一句、候选 + 圈、候选 + 回看）', () => {
  const session = { id: 's', currentId: 'a2', versions: [V1, V2, { id: 'a3', parentId: 'a2', url: '/a3.png' }], turns: [] };
  const base = { ...initialState(), stage: 4, config: { ...CONFIG, stage: 4 }, session };
  // C：回看 v1 时说了一句 → 回车实际是切回 v1
  const c = hudView({ ...base, phase: 'ready', browseId: 'a1', prompt: 'p', tag: '修改' });
  assert.match(c.html, /先切回 <em>v1<\/em>/);
  assert.doesNotMatch(c.html, /派活/);
  const r = hudView({ ...base, phase: 'ready', prompt: 'p', tag: '修改' });
  assert.match(r.html, /<kbd>回车<\/kbd> 派活/);
  // 候选 + 圈：Esc 先清圈
  const cl = hudView({ ...base, phase: 'candidate', candidateId: 'a3', lasso: { has: true, drawing: false } });
  assert.match(cl.html, /<kbd>回车<\/kbd> 采用/);
  assert.match(cl.html, /<kbd>Esc<\/kbd> 清掉圈/);
  assert.doesNotMatch(cl.html, /退回/);
  // 候选 + 回看：回车是切回回看的那一版
  const cb = hudView({ ...base, phase: 'candidate', candidateId: 'a3', browseId: 'a1' });
  assert.match(cb.html, /正在回看 <em>v1<\/em>/);
  assert.match(cb.html, /<kbd>Esc<\/kbd> 回到当前/);
  // 普通候选
  const cn = hudView({ ...base, phase: 'candidate', candidateId: 'a3' });
  assert.match(cn.html, /<kbd>回车<\/kbd> 采用 · <kbd>Esc<\/kbd> 退回/);
});

// ======================= flow/F10：再派一次沿用底图和圈 =======================
test('F10：圈选改图后点「再派一次」→ 仍以原底图 + 原圈改，不叠加在候选上', async () => {
  const { flow, calls, lasso } = makeFlow({ stage: 4, versions: [V1], currentId: 'a1', translate: editTranslate('把圈选区域内的手柄放大') });
  await flow.boot();
  lasso.hasShape = true;
  await flow.runUtterance('把这个放大一点');
  await flow.execute();
  const first = flow.state.candidateId;
  assert.equal(lasso.hasShape, false);
  await flow.dispatch(); // 「再派一次」
  const edits = calls.filter((c) => c[0] === 'edit').map((c) => c[1]);
  assert.equal(edits.length, 2);
  assert.equal(edits[1].baseVersionId, 'a1', '底图还是原来那张，不是候选 ' + first);
  assert.equal(edits[1].markedImage, 'data:image/jpeg;base64,MARKED');
  assert.deepEqual(edits[1].lasso, edits[0].lasso);
  assert.notEqual(flow.state.candidateId, first);
});

test('F10：再派一次前又圈了新地方 → 按新圈、在眼前这张图上改', async () => {
  const { flow, calls, lasso } = makeFlow({ stage: 4, versions: [V1], currentId: 'a1', translate: editTranslate('把圈选区域内的手柄放大') });
  await flow.boot();
  lasso.hasShape = true;
  await flow.runUtterance('把这个放大一点');
  await flow.execute();
  const cand = flow.state.candidateId;
  lasso.hasShape = true;
  await flow.dispatch();
  const last = calls.filter((c) => c[0] === 'edit').at(-1)[1];
  assert.equal(last.baseVersionId, cand);
});

// ======================= devices/DEV-1 · DEV-2：选麦与闸门 =======================
test('DEV-1：pickMic 闸门没开时跳过闸门型手柄麦（POC 麦照用），开了才选它', () => {
  assert.deepEqual(GATED_BOARD_MIC_NAMES, ['Held-key microphone']);
  assert.equal(pickMic(MICS, { preferBoardMic: true, gateOpen: false }).deviceId, '');
  assert.equal(pickMic(MICS, { preferBoardMic: true, gateOpen: true }).deviceId, 'board');
  assert.equal(pickMic(MICS, { preferBoardMic: true }).deviceId, 'board', '不传 gateOpen 行为不变');
  const poc = [...MICS, dev('poc', 'AI KEY Mic POC')];
  assert.equal(pickMic(poc, { preferBoardMic: true, gateOpen: false }).deviceId, 'poc');
  // 设置里明确选了的设备照用（静音由录音后的峰值检测兜底）
  assert.equal(pickMic(MICS, { deviceId: 'board', gateOpen: false }).deviceId, 'board');
});

function fakeRouter({ gate = true, claimed = true, connected = true, claimOk = true } = {}) {
  const r = {
    calls: [], flow: null,
    handle: { supported: true, connected, claimed, name: 'AI KEY', phase: '', text: '' },
    async handleRecord(on) { r.calls.push(['record', on]); return on ? gate : true; },
    async claimHandleMic(on) {
      r.calls.push(['claim', on]);
      if (!claimOk) throw new Error('手柄没回应接管请求');
      r.handle = { ...r.handle, claimed: true };
      if (r.flow) r.flow.setHandle(r.handle);
      return true;
    },
  };
  return r;
}

async function bootWithMic({ stage, claimMic = true, router = null, recorder } = {}) {
  const m = makeFlow({ stage, config: { handle: { ...CONFIG.handle, claimMic } }, recorder, deps: { listMics: async () => MICS, pickMic } });
  await m.flow.boot();
  if (router) { router.flow = m.flow; m.flow.d.router = router; m.flow.setHandle(router.handle); }
  return m;
}

test('DEV-1：第 1–4 档开着「接管手柄麦」也不选手柄麦（闸门不会开），退回系统默认', async () => {
  const { flow, recorder } = await bootWithMic({ stage: 3 });
  await flow.talkDown();
  assert.equal(recorder.starts.at(-1).deviceId, '');
});

test('DEV-1：第 5 档已接管、RECORD 回 OK → 用手柄麦；回 HELD（键盘说话）→ 不用', async () => {
  const ok = fakeRouter({ gate: true });
  const a = await bootWithMic({ stage: 5, router: ok });
  await a.flow.talkDown();
  assert.equal(a.recorder.starts.at(-1).deviceId, 'board');
  assert.deepEqual(ok.calls[0], ['record', true]);
  const held = fakeRouter({ gate: false });
  const b = await bootWithMic({ stage: 5, router: held });
  await b.flow.talkDown();
  assert.equal(b.recorder.starts.at(-1).deviceId, '');
});

test('DEV-1：录到的是静音 → 不调识别，直接说清原因（手柄麦 / 普通麦两种说法）', async () => {
  const silent = { async stop() { this.running = false; return { wavBase64: 'AAAA', durationMs: 1500, sampleRate: 16000, peak: 0 }; } };
  const board = fakeRouter({ gate: true });
  const a = await bootWithMic({ stage: 5, router: board, recorder: silent });
  await a.flow.talkDown();
  await a.flow.talkUp();
  assert.ok(!a.calls.some((c) => c[0] === 'asr'), '静音不花识别的钱');
  assert.equal(a.flow.state.phase, 'error');
  assert.equal(a.flow.state.error.step, 'listen');
  assert.match(a.flow.state.error.message, /静音/);
  // 第 5 档已接管、按着 V、闸门开了还是静音：不再叫人去开接管、按住 V（DEV-2 复核：别让人重做刚做过的事）
  assert.equal(a.flow.state.error.message, silentMicText(true, '空格', { gateOpen: true }));
  assert.doesNotMatch(a.flow.state.error.message, /打开「接管手柄麦」/);
  const b = await bootWithMic({ stage: 3, claimMic: false, recorder: silent });
  await b.flow.talkDown();
  await b.flow.talkUp();
  assert.ok(!b.calls.some((c) => c[0] === 'asr'));
  assert.match(b.flow.state.error.message, /静音/);
  assert.equal(b.flow.state.error.message, silentMicText(false, '空格'));
  // 有声音照常识别；没有 peak 字段（旧录音模块）也照常识别
  assert.ok(SILENT_PEAK > 0 && SILENT_PEAK < 0.01);
  const c = await bootWithMic({ stage: 3, recorder: { async stop() { this.running = false; return { wavBase64: 'AAAA', durationMs: 1500, sampleRate: 16000, peak: 0.01 }; } } });
  await c.flow.talkDown();
  await c.flow.talkUp();
  assert.ok(c.calls.some((x) => x[0] === 'asr'));
});

// 照固件 controller.c 的规则做的假手柄：CLAIM 时正按着的键记进 blocked（:95）；RECORD 要求 V 按着且不在 blocked 里（:103），
// 否则回 HELD；键松开才从 blocked 里清掉（:69）。controller.record() 回 HELD 时会再要一次，结果一样。
function fwRouter({ claimed = false, connected = true, claimOk = true } = {}) {
  const r = {
    calls: [], flow: null, vHeld: false, blocked: false, claimed, claimGate: null,
    get handle() { return { supported: true, connected, claimed: r.claimed, name: 'AI KEY', phase: r.claimed ? 'host' : 'pointer', text: '' }; },
    pressV() { r.vHeld = true; },
    releaseV() { r.vHeld = false; r.blocked = false; },
    async claimHandleMic(on) {
      r.calls.push(['claim', on]);
      if (r.claimGate) await r.claimGate;
      if (!claimOk) throw new Error('手柄没回应接管请求');
      r.claimed = true; r.blocked = r.vHeld;
      if (r.flow) r.flow.setHandle(r.handle);
      return true;
    },
    async handleRecord(on) {
      r.calls.push(['record', on]);
      if (!r.claimed) return false;
      return on ? r.vHeld && !r.blocked : true;
    },
  };
  return r;
}

// 集成复核改过：按着 V 时发 CLAIM 会让固件把 V 记进 blocked，主机收到假的「V 松开」，这一句当场被掐断。
// 所以 talkDown 不再发起重新接管，改到 talkUp 收完音（V 已松开）之后再发（INT-1，详见 fix-int-flow.test.mjs）。
test('DEV-2：第 5 档要接管但接管掉了 → 这一句不发接管、用系统默认麦录完；收完音才重新接管，再按 V 才走手柄麦', async () => {
  const r = fwRouter({ claimed: false });
  const gate = deferred();
  r.claimGate = gate.promise; // 固件迟迟不回 HELLO / CLAIM
  const { flow, recorder } = await bootWithMic({ stage: 5, router: r });
  assert.equal(flow.state.handle.claimed, false);
  r.pressV();
  await flow.talkDown();
  await flush();
  assert.equal(recorder.starts.length, 1, '麦克风照常打开');
  assert.equal(recorder.starts.at(-1).deviceId, '', '这一句不选闸门型手柄麦');
  assert.deepEqual(r.calls, [], '按着 V 时既不发 CLAIM（会把 V 记进 blocked）也不发 RECORD（只会回 HELD）');
  assert.equal(r.blocked, false);
  assert.equal(flow.state.phase, 'listening');
  r.releaseV();
  await flow.talkUp();
  assert.deepEqual(r.calls.map((c) => c[0]), ['claim'], '收完音才发起重新接管');
  assert.equal(recorder.running, false);
  gate.resolve();
  await flush();
  assert.equal(flow.state.handle.claimed, true, '接管回来了');
  assert.equal(r.blocked, false, 'CLAIM 时 V 已松开，没被记进 blocked');
  // 下一次按住 V：闸门打开，用手柄麦
  r.pressV();
  await flow.talkDown();
  assert.equal(recorder.starts.at(-1).deviceId, 'board');
  assert.equal(r.calls.filter((c) => c[0] === 'claim').length, 1, '已接管就不再接管');
  r.releaseV();
  await flow.talkUp();
  // 接不回来：这一句照样用系统默认麦说完，收完音那次接管失败也不影响
  const bad = fwRouter({ claimed: false, claimOk: false });
  const b = await bootWithMic({ stage: 5, router: bad });
  await b.flow.talkDown();
  await flush();
  assert.deepEqual(bad.calls, []);
  assert.equal(b.recorder.starts.at(-1).deviceId, '');
  assert.equal(b.flow.state.phase, 'listening');
  await b.flow.talkUp();
  await flush();
  assert.deepEqual(bad.calls.map((c) => c[0]), ['claim']);
  assert.equal(b.flow.state.handle.claimed, false);
  assert.ok(b.calls.some((x) => x[0] === 'asr'), '这一句照常识别');
  // 配置没要接管：不去接管
  const off = fwRouter({ claimed: false });
  const c = await bootWithMic({ stage: 5, claimMic: false, router: off });
  await c.flow.talkDown();
  await c.flow.talkUp();
  await flush();
  assert.deepEqual(off.calls, []);
});

test('DEV-2：重新接管还没回来就按取消 → 这段录音照常丢掉、麦克风收掉', async () => {
  const gate = deferred();
  const r = fwRouter({ claimed: false });
  r.claimGate = gate.promise;
  const { flow, recorder, calls } = await bootWithMic({ stage: 5, router: r });
  await flow.talkDown();
  assert.equal(recorder.running, true);
  await flow.cancel();
  assert.equal(recorder.running, false);
  assert.ok(calls.some((c) => c[0] === 'rec-cancel'));
  assert.equal(flow.state.notice.text, '这段录音丢掉了');
  gate.resolve();
  await flush();
  assert.equal(recorder.running, false, '接管回来也不会再把麦克风打开');
  assert.equal(recorder.starts.length, 1);
});

test('DEV-2：开麦前（选麦途中）就被取消了 → 不再打开麦克风', async () => {
  const mics = deferred();
  const m = makeFlow({ stage: 3, deps: { listMics: () => mics.promise, pickMic } });
  await m.flow.boot();
  const p = m.flow.talkDown();
  await flush();
  await m.flow.cancel();
  mics.resolve(MICS);
  await p;
  assert.equal(m.recorder.starts.length, 0);
  assert.equal(m.recorder.running, false);
});

test('DEV-2：刚重新接管的那一句录到静音（系统默认麦就是手柄麦）→ 不让人再去开接管，只说松开再按 V', async () => {
  // 没有内置麦的 Mac mini：系统默认就是手柄麦
  const onlyBoard = [dev('default', '默认 - Held-key microphone (cafe:4031)'), dev('board', 'Held-key microphone (cafe:4031)')];
  const silent = { async stop() { this.running = false; return { wavBase64: 'AAAA', durationMs: 1500, sampleRate: 16000, peak: 0 }; } };
  const r = fwRouter({ claimed: false });
  const m = makeFlow({ stage: 5, config: { handle: { ...CONFIG.handle, claimMic: true } }, recorder: silent, deps: { listMics: async () => onlyBoard, pickMic } });
  await m.flow.boot();
  r.flow = m.flow; m.flow.d.router = r; m.flow.setHandle(r.handle);
  r.pressV();
  await m.flow.talkDown();
  await flush();
  await m.flow.talkUp();
  assert.ok(!m.calls.some((c) => c[0] === 'asr'));
  assert.equal(m.flow.state.error.message, silentMicText(true, '空格', { reclaimed: true }));
  assert.doesNotMatch(m.flow.state.error.message, /打开「接管手柄麦」/);
  assert.match(m.flow.state.error.message, /再按住手柄 V/);
  // 三种说法互不相同；不带闸门信息时和原来一样
  assert.notEqual(silentMicText(true, '', { gateOpen: true }), silentMicText(true));
  assert.match(silentMicText(true), /接管/);
  assert.equal(silentMicText(false, '空格', { reclaimed: true }), silentMicText(false, '空格'));
});

// ======================= devices/DEV-7：权限被拒的提示 =======================
test('DEV-7：麦克风权限被拒 → 提示走菜单栏，不再说「地址栏」', async () => {
  const err = Object.assign(new Error('Permission denied'), { name: 'NotAllowedError' });
  const { flow } = makeFlow({ stage: 1, recorder: { async start() { throw err; } } });
  await flow.boot();
  await flow.talkDown();
  assert.equal(flow.state.phase, 'error');
  assert.match(flow.state.error.message, /菜单栏/);
  assert.doesNotMatch(flow.state.error.message, /地址栏/);
});

// ======================= script/F4 · script/F3 =======================
test('script F4：录音中按执行键提示「先松开输入键」（和键帽叫法一致）', async () => {
  const { flow } = makeFlow({ stage: 3 });
  await flow.boot();
  await flow.talkDown();
  await flow.execute();
  assert.equal(flow.state.notice.text, '先松开输入键');
  assert.equal(busyMessage('listening'), '先松开输入键');
});

test('script F3：录屏模式切档不露镜号，提词卡跑的那句不标「提词卡」', async () => {
  const rec = makeFlow({ stage: 1, config: { ui: { ...CONFIG.ui, recordingMode: true } } });
  await rec.flow.boot();
  await rec.flow.setStage(2);
  assert.equal(rec.flow.state.notice.text, '第 2 档 · 派活');
  await rec.flow.setStage(1);
  await rec.flow.runUtterance('帮我把背景改成五彩斑斓的黑', { source: 'cue' });
  assert.equal(rec.flow.state.steps.listen.note, '');
  const normal = makeFlow({ stage: 1 });
  await normal.flow.boot();
  await normal.flow.setStage(2);
  assert.match(normal.flow.state.notice.text, /镜33–36/);
  await normal.flow.setStage(1);
  await normal.flow.runUtterance('帮我把背景改成五彩斑斓的黑', { source: 'cue' });
  assert.equal(normal.flow.state.steps.listen.note, '提词卡');
  assert.equal(utterSourceLabel('cue', { recordingMode: true }), '');
  assert.equal(utterSourceLabel('cue'), '提词卡');
  assert.equal(utterSourceLabel('voice', { recordingMode: true }), '语音');
});

test('script F3 残留：录屏模式下原话卡空态不露「提词卡」；提词卡藏着时也不叫人去点', () => {
  const base = { ...initialState(), config: { ...CONFIG }, cuesVisible: true, phase: 'idle' };
  assert.match(saidEmptyHtml(base), /按住 <kbd>空格<\/kbd> 说一句话，或者点下面的提词卡/);
  const rec = { ...base, config: { ...CONFIG, ui: { ...CONFIG.ui, recordingMode: true } }, cuesVisible: false };
  assert.equal(saidEmptyHtml(rec), '按住 <kbd>空格</kbd> 说一句话');
  // 录屏中手动按 T 把提词卡调出来：画面里照样不写「提词卡」
  assert.doesNotMatch(saidEmptyHtml({ ...rec, cuesVisible: true }), /提词卡/);
  assert.doesNotMatch(saidEmptyHtml({ ...base, cuesVisible: false }), /提词卡/);
  assert.match(saidEmptyHtml({ ...rec, phase: 'listening' }), /说吧，我在听/);
  assert.equal(saidEmptyHtml({ ...rec, phase: 'transcribing' }), '听懂中…');
});
