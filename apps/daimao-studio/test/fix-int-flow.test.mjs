// 集成复核回归测试（flow 组）：第 5 档按住手柄 V 时的重新接管、派活 / 复制按钮的键帽、
// 候选留着时 3→1→3 切档的流程条、预跑途中点提词卡 / 打字。
// 全部 Node 下跑、全部假依赖：假 WebHID 固件、假 api、假录音。不碰 DOM、不联网、不花钱。
import test from 'node:test';
import assert from 'node:assert/strict';

import { Flow, executeStep } from '../public/js/flow.js';
import { pickMic } from '../public/js/mic.js';
import { SAMPLES } from '../public/js/cues.js';
import { View, actionButtonsHtml } from '../public/js/view.js';
import { InputRouter } from '../public/js/input.js';
import { AIKEY_FILTER } from '../public/js/controller.js';
import { encodeDeviceFrame, EVT, CMD, KEY_BITS } from '../public/js/aikey-frames.js';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const flush = () => new Promise((r) => setTimeout(r, 0));
function deferred() {
  let resolve; let reject;
  const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}
async function waitFor(pred, ms = 1500) {
  for (let i = 0; i < ms / 5 && !pred(); i += 1) await sleep(5);
  return pred();
}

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
const dev = (deviceId, label) => ({ kind: 'audioinput', deviceId, label });
const MICS = [dev('default', '默认 - MacBook Pro麦克风'), dev('builtin', 'MacBook Pro麦克风'), dev('board', 'Held-key microphone (cafe:4031)')];

// 和服务端翻译官大致一样的判标签规则（预跑四句用）
function fakeTag(body) {
  const u = body.utterance;
  if (/交给/.test(u)) return { tag: '派活', text: '我的生图软件', target: 'image-api' };
  if (body.lasso) return { tag: '修改', text: '把圈选区域内的东西放大一点，其余保持不变' };
  if (body.baseVersionId) return { tag: '修改', text: '在当前图上：' + u };
  return { tag: '生成', text: '生图提示词：' + u };
}

function fakeLasso() {
  return {
    enabled: false, drawing: false, hasShape: false, cleared: 0,
    setEnabled(on) { this.enabled = on; if (!on) this.hasShape = false; },
    clear() { this.hasShape = false; this.cleared++; },
    begin() {}, extend() {}, end() { this.hasShape = this.enabled; return this.hasShape; },
    bbox() { return { x: 0.3, y: 0.3, w: 0.4, h: 0.36 }; },
    area() { return 0.11; },
    markedImage() { return 'data:image/jpeg;base64,MARKED'; },
    maskCanvas() { return { mask: true }; },
    followPointer() {},
  };
}

function fakeTimers() {
  let seq = 0; const q = new Map();
  return {
    setTimeout: (fn) => { const id = ++seq; q.set(id, fn); return id; },
    clearTimeout: (id) => q.delete(id),
    setInterval: () => 0, clearInterval: () => {},
  };
}

// 假录音：和 recorder.js 一样，按住不足 350 ms 返回 null（当成误触）
function fakeRecorder() {
  return {
    running: false, t0: 0, starts: [], stops: [],
    async start(o) { this.starts.push(o); this.running = true; this.t0 = Date.now(); return { label: 'MacBook 麦克风', sampleRate: 16000 }; },
    async stop() {
      this.running = false;
      const held = Date.now() - this.t0;
      this.stops.push(held);
      return held < 350 ? null : { wavBase64: 'AAAA', durationMs: held, sampleRate: 16000, peak: 0.3 };
    },
    async cancel() { this.running = false; },
  };
}

function makeFlow({ stage = 1, versions = [], currentId = null, config = {}, overrides = {}, recorder, deps = {} } = {}) {
  const calls = [];
  let vSeq = 10;
  let asrN = 0;
  const session = { id: 's1', currentId, versions: [...versions], turns: [] };
  const cfg = { ...CONFIG, ...config, stage };
  const api = {
    state: async () => ({ ok: true, version: '1.0.0', config: cfg, issues: [], keys: { dashscope: { has: true, source: 'keychain', last4: 'abcd' } }, session: { ...session, versions: [...session.versions] } }),
    translate: async (body, h) => {
      calls.push(['translate', body]);
      const r = fakeTag(body);
      h.onTag(r.tag); h.onDelta(r.text);
      return { ...r, ms: 300, firstMs: 100 };
    },
    generate: async (body) => { calls.push(['generate', body]); const v = { id: 'g' + (++vSeq), parentId: null, kind: 'generate', url: `/files/g${vSeq}.png`, ms: 2100 }; session.versions.push(v); return { ok: true, version: v }; },
    edit: async (body) => { calls.push(['edit', body]); const v = { id: 'e' + (++vSeq), parentId: body.baseVersionId, kind: 'edit', url: `/files/e${vSeq}.png`, ms: 3900 }; session.versions.push(v); return { ok: true, version: v }; },
    setCurrent: async (id) => { calls.push(['current', id]); session.currentId = id; return { ok: true, session: { ...session, versions: [...session.versions] } }; },
    deliver: async (body) => { calls.push(['deliver', body]); return { ok: true, dryRun: true }; },
    // 预跑：按示例顺序认出每一句；平时说话：固定一句
    asr: async (body) => { calls.push(['asr', body]); const s = SAMPLES[asrN++ % SAMPLES.length]; return { ok: true, text: s.text, ms: 600 }; },
    putConfig: async (p) => { calls.push(['config', p]); return { ok: true, config: { ...cfg, ...p }, issues: [] }; },
    sampleBase64: async (url) => { calls.push(['sample', url]); return 'UklGRg=='; },
    ...overrides,
  };
  const lasso = fakeLasso();
  const rec = recorder || fakeRecorder();
  const flow = new Flow({
    api, lasso, recorder: rec, ...fakeTimers(),
    clipboard: { writeText: async () => {} },
    loadImage: async (url) => ({ url, naturalWidth: 1024, naturalHeight: 1024 }),
    composite: async () => 'data:image/jpeg;base64,COMPOSITE',
    doc: { hidden: false },
    ...deps,
  });
  return { flow, api, calls, lasso, recorder: rec, session };
}
const count = (calls, k) => calls.filter((c) => c[0] === k).length;

// ======================= 1. 第 5 档按住手柄 V 说话时不发 CLAIM =======================
// 照固件 controller.c / protocol.c 的规则做的假手柄：
//   CLAIM 成功（L/R 没按着）时 blocked |= 正按着的键（:95）；每一帧上报的按键是 raw & ~blocked（protocol.c:21）；
//   键松开才从 blocked 里清掉（:69）；CLAIM 时 L/R 按着回 HELD；RECORD 要求 V 按着且不在 blocked 里。
// 状态帧 10 ms 一帧（真固件 100 ms），测试跑得快。
const { L, R, V } = KEY_BITS;
const u32 = (b, o) => (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0;
const CMD_NAME = (c) => Object.keys(CMD).find((k) => CMD[k] === c) || String(c);

class FwDevice extends EventTarget {
  constructor() {
    super();
    Object.assign(this, {
      vendorId: AIKEY_FILTER.vendorId, productId: AIKEY_FILTER.productId, productName: 'AI KEY 假固件',
      collections: [{ usagePage: 0xff00, usage: 1 }], opened: false,
      session: 9, owner: 'POINTER', raw: 0, blocked: 0, evSeq: 0, cmds: [],
    });
    this.timer = setInterval(() => this.frame(EVT.STATUS), 10);
  }
  async open() { this.opened = true; }
  async close() { this.opened = false; clearInterval(this.timer); }
  frame(type, value = 0, commandSequence = 0) {
    const bytes = encodeDeviceFrame({ type, owner: this.owner, buttons: this.raw & ~this.blocked, session: this.session, sequence: ++this.evSeq, value, commandSequence });
    const ev = new Event('inputreport');
    ev.reportId = 2;
    ev.data = new DataView(bytes.buffer);
    this.dispatchEvent(ev);
  }
  press(bit) { this.raw |= bit; this.frame(EVT.EDGE, bit); }
  release(bit) { this.raw &= ~bit; this.blocked &= ~bit; this.frame(EVT.EDGE, bit); }
  async sendReport(id, b) {
    const cmd = b[1]; const seq = u32(b, 8); const value = b[16];
    let res = 0;
    if (cmd === CMD.CLAIM) {
      if (this.raw & (L | R)) res = 4; // HELD
      else { this.blocked |= this.raw; this.owner = 'HOST'; setTimeout(() => this.frame(EVT.OWNER), 1); }
    } else if (cmd === CMD.RELEASE) {
      this.blocked |= this.raw; this.owner = 'POINTER'; setTimeout(() => this.frame(EVT.OWNER), 1);
    } else if (cmd === CMD.RECORD && value) {
      if (this.owner !== 'HOST') res = 5; else if (!(this.raw & ~this.blocked & V)) res = 4;
    }
    if (cmd !== CMD.KEEPALIVE) this.cmds.push({ cmd: CMD_NAME(cmd), raw: this.raw, blocked: this.blocked, res, at: Date.now() });
    setTimeout(() => this.frame(EVT.ACK, res, seq), 2);
  }
}
class FakeHid extends EventTarget {
  constructor(d) { super(); this.d = d; }
  async requestDevice() { return [this.d]; }
  async getDevices() { return []; }
}

// 真 Flow + 真 InputRouter + 真 ControllerSession + 假固件。手柄连着、配置要接管，但接管没了（claimed=false）。
async function stage5LostClaim() {
  const device = new FwDevice();
  const recorder = fakeRecorder();
  const doc = new EventTarget();
  doc.hidden = false;
  const win = new EventTarget();
  win.document = doc;
  const m = makeFlow({ stage: 5, recorder, deps: { listMics: async () => MICS, pickMic, doc } });
  await m.flow.boot();
  const events = [];
  const actions = {
    talkDown: () => { events.push(['talkDown', Date.now()]); return m.flow.talkDown(); },
    talkUp: () => { events.push(['talkUp', Date.now()]); return m.flow.talkUp(); },
    execute: () => m.flow.execute(), cancel: () => m.flow.cancel(),
    lassoDown: () => m.flow.lassoDown(), lassoUp: () => m.flow.lassoUp(), cycle: () => m.flow.cycleTarget(),
  };
  const router = new InputRouter({ getConfig: () => m.flow.state.config || {}, actions, hid: new FakeHid(device), getGamepads: () => [], requestFrame: () => null });
  router.attach(win);
  m.flow.d.router = router;
  router.onHandleState((h) => m.flow.setHandle(h));
  await router.connectHandle(); // claimMic=false：只连不接管
  m.flow.setHandle(router.handle);
  // 等价于：之前接管过，后来掉了（租约过期 / 回前台那次重接被回 HELD），配置仍然要接管
  m.flow.state.config = { ...m.flow.state.config, handle: { ...m.flow.state.config.handle, claimMic: true } };
  const teardown = async () => {
    await router.disconnectHandle().catch(() => {});
    router.detach();
    await device.close();
  };
  return { ...m, device, router, doc, events, teardown };
}

test('INT-1：第 5 档掉了接管时按住手柄 V 说话 → 这一句不被假「V 松开」掐断，照常识别一次；松手收完音才重新接管', async () => {
  const t = await stage5LostClaim();
  try {
    assert.equal(t.flow.state.stage, 5);
    assert.equal(t.router.handle.connected, true);
    assert.equal(t.router.handle.claimed, false, '前提：接管没了');
    t.device.press(V);
    const pressedAt = Date.now();
    await sleep(500); // 按住说 0.5 秒（> 350 ms 误触线）
    // 按住期间：没有发 HELLO / CLAIM，固件没把 V 记进 blocked，主机也没收到假的松开
    assert.deepEqual(t.device.cmds.map((c) => c.cmd), [], '按着 V 时不发接管命令');
    assert.equal(t.device.blocked, 0);
    assert.deepEqual(t.events.map((e) => e[0]), ['talkDown'], '按住期间没有提前 talkUp');
    assert.equal(t.flow.state.phase, 'listening');
    assert.equal(t.recorder.starts.at(-1).deviceId, '', '这一句按闸门没开，用系统默认麦');
    const releasedAt = Date.now();
    t.device.release(V);
    assert.equal(await waitFor(() => count(t.calls, 'asr') === 1), true, '松手后识别一次');
    const ups = t.events.filter((e) => e[0] === 'talkUp');
    assert.equal(ups.length, 1);
    assert.ok(ups[0][1] >= releasedAt, 'talkUp 是真松手触发的');
    assert.ok(t.recorder.stops[0] >= 450, `整句都录上了（${t.recorder.stops[0]} ms，按了 ${releasedAt - pressedAt} ms）`);
    assert.notEqual(t.flow.state.notice && t.flow.state.notice.text, '太短了：按住说完再松手');
    // 收完音才重新接管：CLAIM 发出时 V 已经松开，没被记进 blocked
    assert.equal(await waitFor(() => t.router.handle.claimed), true, '收音后接管接回来了');
    const claims = t.device.cmds.filter((c) => c.cmd === 'CLAIM');
    assert.equal(claims.length, 1);
    assert.equal(claims[0].raw & V, 0, 'CLAIM 时 V 已经松开');
    assert.equal(claims[0].res, 0);
    assert.ok(claims[0].at >= releasedAt);
    assert.equal(t.flow.state.handle.claimed, true);
  } finally {
    await t.teardown();
  }
});

test('INT-1：重新接管之后下一次按住手柄 V → 闸门打开、用手柄麦；全程只接管一次', async () => {
  const t = await stage5LostClaim();
  try {
    t.device.press(V);
    await sleep(400);
    t.device.release(V);
    assert.equal(await waitFor(() => t.router.handle.claimed && count(t.calls, 'asr') === 1), true);
    await waitFor(() => !['transcribing', 'translating'].includes(t.flow.state.phase));
    t.device.press(V);
    assert.equal(await waitFor(() => t.recorder.starts.length === 2), true);
    assert.equal(t.recorder.starts.at(-1).deviceId, 'board', '已接管 + RECORD 回 OK → 手柄麦');
    await sleep(400);
    assert.deepEqual(t.events.map((e) => e[0]), ['talkDown', 'talkUp', 'talkDown'], '第二句按住期间也没有假松开');
    t.device.release(V);
    assert.equal(await waitFor(() => count(t.calls, 'asr') === 2), true);
    assert.equal(t.device.cmds.filter((c) => c.cmd === 'CLAIM').length, 1, '已接管就不再接管');
    const rec = t.device.cmds.find((c) => c.cmd === 'RECORD' && c.raw & V);
    assert.ok(rec && rec.res === 0, 'RECORD 回 OK');
  } finally {
    await t.teardown();
  }
});

// 轻量假路由：claimHandleMic 照固件语义——V 按着时 CLAIM 会让主机收到假的「V 松开」（直接调 flow.talkUp）
function maskingRouter() {
  const r = {
    calls: [], flow: null, vHeld: false, claimed: false,
    get handle() { return { supported: true, connected: true, claimed: r.claimed, name: 'AI KEY', phase: r.claimed ? 'host' : 'pointer', text: '' }; },
    async claimHandleMic(on) {
      r.calls.push(['claim', on, r.vHeld]);
      r.claimed = true;
      if (r.vHeld) { r.vHeld = false; r.flow.talkUp(); } // 被 blocked 的 V 在上报帧里变成 0
      if (r.flow) r.flow.setHandle(r.handle);
      return true;
    },
    async handleRecord(on) { r.calls.push(['record', on]); if (!r.claimed) return false; return on ? r.vHeld : true; },
  };
  return r;
}
async function bootMasking({ hidden = false, stage = 5 } = {}) {
  const doc = { hidden };
  const m = makeFlow({ stage, config: { handle: { ...CONFIG.handle, claimMic: true } }, deps: { listMics: async () => MICS, pickMic, doc } });
  await m.flow.boot();
  const r = maskingRouter();
  r.flow = m.flow; m.flow.d.router = r; m.flow.setHandle(r.handle);
  return { ...m, r, doc };
}

test('INT-1：talkDown 不发重新接管（轻量假路由：CLAIM 会抹掉按着的 V）；talkUp 收完音才发', async () => {
  const t = await bootMasking();
  t.r.vHeld = true;
  await t.flow.talkDown();
  await flush();
  assert.deepEqual(t.r.calls, [], '按着 V 时既不接管也不发 RECORD');
  assert.equal(t.flow.state.phase, 'listening');
  await sleep(400);
  t.r.vHeld = false; // 真松手
  await t.flow.talkUp();
  await flush();
  assert.deepEqual(t.r.calls.map((c) => c.slice(0, 1)), [['claim']]);
  assert.equal(t.r.calls[0][2], false, '发 CLAIM 时 V 已松开');
  assert.equal(count(t.calls, 'asr'), 1);
  assert.equal(t.flow.state.handle.claimed, true);
});

test('INT-1：页面在后台时 talkUp 不发重新接管（回前台由 InputRouter 接）；第 1–4 档、配置没要接管也不发', async () => {
  const hidden = await bootMasking({ hidden: true });
  await hidden.flow.talkDown();
  await sleep(400);
  await hidden.flow.talkUp();
  await flush();
  assert.deepEqual(hidden.r.calls, []);
  assert.equal(count(hidden.calls, 'asr'), 1, '这一句照常识别');
  // 回到前台后的下一句收完音才接
  hidden.doc.hidden = false;
  await hidden.flow.talkDown();
  await sleep(400);
  await hidden.flow.talkUp();
  await flush();
  assert.deepEqual(hidden.r.calls.map((c) => c[0]), ['claim']);

  const s3 = await bootMasking({ stage: 3 });
  await s3.flow.talkDown();
  await sleep(400);
  await s3.flow.talkUp();
  await flush();
  assert.deepEqual(s3.r.calls, [], '第 3 档不接管手柄');
});

test('INT-1：收完音时录到静音（系统默认麦就是手柄麦）→ 提示知道已经在重新接管，只说再按住手柄 V', async () => {
  const onlyBoard = [dev('default', '默认 - Held-key microphone (cafe:4031)'), dev('board', 'Held-key microphone (cafe:4031)')];
  const silent = { ...fakeRecorder(), async stop() { this.running = false; return { wavBase64: 'AAAA', durationMs: 1500, sampleRate: 16000, peak: 0 }; } };
  const m = makeFlow({ stage: 5, config: { handle: { ...CONFIG.handle, claimMic: true } }, recorder: silent, deps: { listMics: async () => onlyBoard, pickMic } });
  await m.flow.boot();
  const r = maskingRouter();
  r.flow = m.flow; m.flow.d.router = r; m.flow.setHandle(r.handle);
  await m.flow.talkDown();
  await m.flow.talkUp();
  assert.equal(count(m.calls, 'asr'), 0, '静音不花识别的钱');
  assert.deepEqual(r.calls.map((c) => c[0]), ['claim']);
  assert.match(m.flow.state.error.message, /正在重新接管/);
  assert.match(m.flow.state.error.message, /再按住手柄 V/);
  assert.doesNotMatch(m.flow.state.error.message, /打开「接管手柄麦」/);
});

test('INT-1：收尾巴那一小段里接管已经被 InputRouter 补发接上（flow 自己不用再发）→ 静音提示照样说正在重新接管', async () => {
  // 真录音件松手后还要多录 120 ms 尾巴；同一时刻 InputRouter 在 V 松开时补发按住期间推迟的接管，
  // HELLO/CLAIM 比尾巴先回来。stop() 里先把接管接上，再交出一段静音，复现这个先后。
  const onlyBoard = [dev('default', '默认 - Held-key microphone (cafe:4031)'), dev('board', 'Held-key microphone (cafe:4031)')];
  let r;
  const silent = {
    ...fakeRecorder(),
    async stop() {
      this.running = false;
      r.claimed = true; // InputRouter 补发的接管先回来了
      r.flow.setHandle(r.handle);
      await sleep(20); // 尾巴
      return { wavBase64: 'AAAA', durationMs: 1500, sampleRate: 16000, peak: 0 };
    },
  };
  const m = makeFlow({ stage: 5, config: { handle: { ...CONFIG.handle, claimMic: true } }, recorder: silent, deps: { listMics: async () => onlyBoard, pickMic } });
  await m.flow.boot();
  r = maskingRouter();
  r.flow = m.flow; m.flow.d.router = r; m.flow.setHandle(r.handle);
  assert.equal(m.flow.state.handle.claimed, false, '前提：这一句开始时接管是掉的');
  await m.flow.talkDown();
  await m.flow.talkUp();
  await flush();
  assert.deepEqual(r.calls.filter((c) => c[0] === 'claim'), [], 'flow 收音后看到已接管，不再重复发');
  assert.equal(m.flow.state.handle.claimed, true);
  assert.equal(count(m.calls, 'asr'), 0, '静音不花识别的钱');
  assert.equal(m.flow.micGate.reclaimed, true, '按 talkDown 那一刻的情况记');
  assert.match(m.flow.state.error.message, /正在重新接管/);
  assert.match(m.flow.state.error.message, /再按住手柄 V/);
  assert.doesNotMatch(m.flow.state.error.message, /打开「接管手柄麦」/);
});

test('INT-1：这一句开始时本来就接着管（只是闸门没开）→ 静音提示不说「接管掉了」', async () => {
  const onlyBoard = [dev('default', '默认 - Held-key microphone (cafe:4031)'), dev('board', 'Held-key microphone (cafe:4031)')];
  const silent = { ...fakeRecorder(), async stop() { this.running = false; return { wavBase64: 'AAAA', durationMs: 1500, sampleRate: 16000, peak: 0 }; } };
  const m = makeFlow({ stage: 5, config: { handle: { ...CONFIG.handle, claimMic: true } }, recorder: silent, deps: { listMics: async () => onlyBoard, pickMic } });
  await m.flow.boot();
  const r = maskingRouter();
  r.claimed = true; // 已接管；V 没按着（键盘说话）→ RECORD 闸门不开
  r.flow = m.flow; m.flow.d.router = r; m.flow.setHandle(r.handle);
  await m.flow.talkDown();
  await m.flow.talkUp();
  assert.deepEqual(m.flow.micGate, { gateOpen: false, reclaimed: false });
  assert.deepEqual(r.calls.filter((c) => c[0] === 'claim'), []);
  assert.doesNotMatch(m.flow.state.error.message, /接管刚才掉了/);
});

// ======================= 2. 派活 / 复制按钮的键帽跟着 executeStep 走 =======================
async function candidateFlow() {
  const m = makeFlow({ stage: 3, versions: [V1], currentId: 'a1' });
  await m.flow.boot();
  await m.flow.runUtterance('再高级一点', { source: 'typed' });
  await m.flow.execute(); // 第 3 档：派活 → 候选
  return m;
}

test('INT-2：候选时「再派一次」按钮不印回车键帽（回车是采用），按钮照样能点；有新提示词待派时才印', async () => {
  const { flow } = await candidateFlow();
  const s = flow.state;
  assert.equal(s.phase, 'candidate');
  assert.equal(executeStep(s), 'adopt');
  const b = actionButtonsHtml(s);
  assert.equal(b.act, 'adopt');
  assert.match(b.dispatch, /再派一次/);
  assert.doesNotMatch(b.dispatch, /<kbd>/);
  assert.doesNotMatch(b.copy, /<kbd>/, '第 3 档复制按钮不印键帽');
  // 候选还在时又说了一句：回车是派活 → 印键帽
  await flow.runUtterance('再亮一点', { source: 'typed' });
  assert.equal(executeStep(flow.state), 'dispatch');
  assert.match(actionButtonsHtml(flow.state).dispatch, /<span>派活<\/span><kbd>回车<\/kbd>/);
  // 派活中：不印
  assert.doesNotMatch(actionButtonsHtml({ ...flow.state, phase: 'dispatching' }).dispatch, /<kbd>/);
});

test('INT-2：回看旧版时说了一句（回车＝切回这一版）→「派活」按钮不印键帽；第 1 档复制按钮有提示词才印', async () => {
  const m = makeFlow({ stage: 3, versions: [V1, { id: 'a2', parentId: 'a1', kind: 'edit', url: '/files/a2.png' }], currentId: 'a2' });
  await m.flow.boot();
  m.flow.browse('a1');
  await m.flow.runUtterance('再高级一点', { source: 'typed' });
  assert.equal(executeStep(m.flow.state), 'adopt-browse');
  const b = actionButtonsHtml(m.flow.state);
  assert.match(b.dispatch, /<span>派活<\/span>/);
  assert.doesNotMatch(b.dispatch, /<kbd>/);
  // 第 1 档：执行键＝复制
  const one = makeFlow({ stage: 1 });
  await one.flow.boot();
  assert.doesNotMatch(actionButtonsHtml(one.flow.state).copy, /<kbd>/, '还没有提示词：回车不是复制');
  await one.flow.runUtterance('帮我把背景改成五彩斑斓的黑', { source: 'typed' });
  assert.equal(executeStep(one.flow.state), 'copy');
  assert.match(actionButtonsHtml(one.flow.state).copy, /<span>复制<\/span><kbd>回车<\/kbd>/);
  // 自定义执行键照样写真名字
  const custom = { ...one.flow.state, config: { ...one.flow.state.config, keys: { ...KEYS, execute: ['NumpadEnter'] } } };
  assert.doesNotMatch(actionButtonsHtml(custom).copy, /<kbd>回车<\/kbd>/);
  assert.match(actionButtonsHtml(custom).copy, /<kbd>/);
});

// renderDispatchRow 用的是 this.el.*：给它一个只有这几个属性的假 this，验证执行键含义一变就重画
function fakeEl() {
  return { innerHTML: '', disabled: false, hidden: false, value: '', dataset: {}, classList: { toggle() {} } };
}
function fakeView() {
  return {
    cache: {},
    changed: View.prototype.changed,
    el: { target: fakeEl(), targetWrap: fakeEl(), btnCopy: fakeEl(), btnDispatch: fakeEl() },
  };
}

test('INT-2：renderDispatchRow 按钮文字不变、执行键含义变了也会重画（回看 → 退出回看，键帽补上）', async () => {
  const m = makeFlow({ stage: 3, versions: [V1, { id: 'a2', parentId: 'a1', kind: 'edit', url: '/files/a2.png' }], currentId: 'a2' });
  await m.flow.boot();
  m.flow.browse('a1');
  await m.flow.runUtterance('再高级一点', { source: 'typed' });
  const v = fakeView();
  View.prototype.renderDispatchRow.call(v, m.flow.state);
  assert.equal(v.el.btnDispatch.innerHTML, '<span>派活</span>');
  assert.equal(v.el.btnDispatch.disabled, false, '按钮照样能点');
  m.flow.exitBrowse();
  View.prototype.renderDispatchRow.call(v, m.flow.state);
  assert.equal(v.el.btnDispatch.innerHTML, '<span>派活</span><kbd>回车</kbd>');
  await m.flow.execute();
  View.prototype.renderDispatchRow.call(v, m.flow.state);
  assert.equal(m.flow.state.phase, 'candidate');
  assert.equal(v.el.btnDispatch.innerHTML, '<span>再派一次</span>');
  assert.equal(v.el.btnDispatch.disabled, false);
});

// ======================= 3. 候选留着时 3→1→3 不清流程条 =======================
test('INT-3：候选留着时从第 3 档切到第 1 档再切回来 →「采用 · 等你点头」和各段耗时原样保住', async () => {
  const { flow } = await candidateFlow();
  const before = JSON.parse(JSON.stringify(flow.state.steps));
  assert.equal(before.adopt.status, 'active');
  assert.equal(before.adopt.note, '等你点头');
  await flow.setStage(1);
  assert.equal(flow.state.phase, 'idle', '第 1 档里候选不算数');
  await flow.setStage(3);
  assert.equal(flow.state.phase, 'candidate');
  assert.deepEqual(flow.state.steps, before, '流程条和切档前一样');
  // 第 4、5 档同理；经第 2 档（有画布）也一样
  for (const n of [4, 1, 5, 1, 2]) await flow.setStage(n);
  assert.equal(flow.state.phase, 'candidate');
  assert.deepEqual(flow.state.steps, before);
});

test('INT-3：切档前后都是待命 → 流程条照旧清空（上一档的「完成」不带过去）', async () => {
  const m = makeFlow({ stage: 2 });
  await m.flow.boot();
  await m.flow.runUtterance('帮我把背景改成五彩斑斓的黑', { source: 'typed' }); // 第 2 档自动派活、直接采用
  assert.equal(m.flow.state.phase, 'idle');
  assert.equal(m.flow.state.steps.make.status, 'done');
  await m.flow.setStage(3);
  assert.equal(m.flow.state.phase, 'idle');
  for (const st of Object.values(m.flow.state.steps)) assert.equal(st.status, 'idle');
  // 有提示词待派（ready）时切档：保留
  await m.flow.runUtterance('再亮一点', { source: 'typed' });
  assert.equal(m.flow.state.phase, 'ready');
  const ready = JSON.parse(JSON.stringify(m.flow.state.steps));
  await m.flow.setStage(4);
  assert.deepEqual(m.flow.state.steps, ready);
});

// ======================= 4. 预跑途中点提词卡 / 打字不顶掉示例句 =======================
test('INT-4：预跑翻译示例句途中点提词卡 / 打字 → 拦下并提示，示例句不被中止，四句照常跑完', async () => {
  const firstGate = deferred();
  let translateN = 0;
  const signals = [];
  const m = makeFlow({ stage: 4, versions: [V1], currentId: 'a1', overrides: {
    translate: async (body, h) => {
      translateN += 1;
      signals.push(h.signal);
      if (translateN === 1) await firstGate.promise; // 第 1 句翻译卡住，等提词卡来顶
      const r = fakeTag(body);
      h.onTag(r.tag); h.onDelta(r.text);
      return { ...r, ms: 300 };
    },
  } });
  await m.flow.boot();
  const p = m.flow.runAllSamples();
  assert.equal(await waitFor(() => m.flow.state.phase === 'translating'), true);
  assert.equal(m.flow.state.preRun.running, true);
  const cue = await m.flow.runUtterance('我再简单补充两句，整体不错，再高级一点就好了', { source: 'cue' });
  assert.equal(cue, false);
  assert.equal(m.flow.state.notice.text, '正在预跑，先按取消停下');
  const typed = await m.flow.runUtterance('随便打一句', { source: 'typed' });
  assert.equal(typed, false);
  assert.equal(m.flow.state.phase, 'translating', '示例句还在翻译');
  assert.equal(m.flow.state.utterance, SAMPLES[0].text);
  assert.equal(signals[0].aborted, false, '示例句的翻译请求没被中止');
  firstGate.resolve();
  await p;
  const pr = m.flow.state.preRun;
  assert.equal(pr.running, false);
  assert.deepEqual(pr.results.map((r) => r.file), SAMPLES.map((s) => s.file), '四句都跑了，没有被悄悄跳过');
  assert.ok(pr.results.every((r) => r.ok));
  assert.equal(pr.results[0].tag, '修改', '第 1 句按它自己的翻译记标签（有作品图 → 修改）');
  assert.equal(count(m.calls, 'asr'), 4);
  assert.equal(translateN, 4, '提词卡 / 打字那两句没去翻译');
  assert.match(m.flow.state.notice.text, /^预跑结束：4\/4 句跑通/);
  // 预跑结束后提词卡照常能用
  assert.equal(await m.flow.runUtterance('我再简单补充两句，整体不错，再高级一点就好了', { source: 'cue' }), true);
  assert.equal(translateN, 5);
});

test('INT-4：预跑自己发的示例句（source=sample）不被拦；预跑派活途中点提词卡也提示「正在预跑」', async () => {
  const genGate = deferred();
  let genN = 0;
  const m = makeFlow({ stage: 3, overrides: {
    generate: async (body) => {
      genN += 1;
      if (genN === 1) await genGate.promise;
      return { ok: true, version: { id: 'g' + genN, parentId: null, kind: 'generate', url: `/files/g${genN}.png`, ms: 2100 } };
    },
  } });
  await m.flow.boot();
  const p = m.flow.runAllSamples();
  assert.equal(await waitFor(() => m.flow.state.phase === 'dispatching'), true);
  assert.equal(await m.flow.runUtterance('来一张发布会主视觉', { source: 'cue' }), false);
  assert.equal(m.flow.state.notice.text, '正在预跑，先按取消停下');
  genGate.resolve();
  await p;
  assert.equal(m.flow.state.preRun.results.length, 4);
  assert.ok(m.flow.state.preRun.results.every((r) => r.ok));
});

test('INT-4：没在预跑时 runUtterance 照旧（各来源都能跑）', async () => {
  const m = makeFlow({ stage: 3 });
  await m.flow.boot();
  for (const source of ['cue', 'typed', 'sample', undefined]) {
    assert.equal(await m.flow.runUtterance('帮我把背景改成五彩斑斓的黑', source ? { source } : {}), true);
  }
  assert.equal(count(m.calls, 'translate'), 4);
  // 拦截只看预跑：预跑没在跑时不会冒出「正在预跑」
  assert.notEqual(m.flow.state.notice && m.flow.state.notice.text, '正在预跑，先按取消停下');
});
