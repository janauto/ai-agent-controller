// 集成复核后设备组修复的回归测试：
//   1. 有手柄键按着时不发 CLAIM（固件会把按着的键屏蔽，主机收到假的「V 松开」），记成待接管、全松开后补发
//      （窗口失焦 / 页面隐藏时 releaseAll 不作废待接管：只失焦不隐藏时回到焦点没有 visibilitychange，清了就丢）
//   2. 手柄当鼠标用（没接管）、页面在后台 / 没焦点时按下不算数，只有「取消」例外
//   3. 录键中途切分区摘掉录键监听
//   4. 焦点停在 <select> 上时动作键 / 固定键先失焦再照常处理
//   5. 一个动作已绑 6 个键时不再绑、不改配置
//   6. 给「取消」录键时 Esc 就绑 Esc
//   7. 设置·麦克风「将使用」按 gateOpen 规则显示
// 全部 Node 下跑、全部假设备。假固件按 e24 固件 controller.c / protocol.c 的语义：
//   CLAIM：L/R 按着回 HELD；否则 blocked |= raw；所有上报帧的按键字节都是 raw & ~blocked；物理松开才清 blocked 位。
import test from 'node:test';
import assert from 'node:assert/strict';

import { InputRouter, DEFAULT_KEYS } from '../public/js/input.js';
import { AIKEY_FILTER } from '../public/js/controller.js';
import { encodeDeviceFrame, EVT, CMD } from '../public/js/aikey-frames.js';
import { Settings } from '../public/js/settings.js';
import { describeMics, pickMic } from '../public/js/mic.js';
import { Flow } from '../public/js/flow.js';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const L = 1, R = 2, V = 4, S = 8;
const RESULT_CODE = { OK: 0, HELD: 4, CONFLICT: 5 };

async function waitFor(pred, ms = 1500) {
  for (let i = 0; i < ms / 5 && !pred(); i += 1) await sleep(5);
  return pred();
}

// ───────────────────────── 假固件（按 controller.c 的 blocked 语义） ─────────────────────────

class FirmwareLikeDevice extends EventTarget {
  constructor({ session = 7, helloDelay = 1 } = {}) {
    super();
    this.vendorId = AIKEY_FILTER.vendorId;
    this.productId = AIKEY_FILTER.productId;
    this.productName = 'AI KEY 假固件';
    this.collections = [{ usagePage: 0xff00, usage: 1 }];
    this.opened = false;
    this.session = session;
    this.raw = 0;
    this.blocked = 0;
    this.owner = 'POINTER';
    this.helloDelay = helloDelay;
    this.log = [];      // [命令名, 结果]
    this.timer = setInterval(() => this.status(), 10); // 真固件 100 ms 一帧，这里加快
  }
  async open() { this.opened = true; }
  async close() { this.opened = false; this.stop(); }
  stop() { clearInterval(this.timer); }
  get shown() { return this.raw & ~this.blocked; }
  emit(fields) {
    const bytes = encodeDeviceFrame({ session: this.session, owner: this.owner, buttons: this.shown, ...fields });
    const ev = new Event('inputreport');
    ev.reportId = 2;
    ev.data = new DataView(bytes.buffer);
    this.dispatchEvent(ev);
  }
  status() { this.emit({ type: EVT.STATUS }); }
  press(bit) { this.raw |= bit; this.status(); }
  release(bit) { this.raw &= ~bit; this.blocked &= ~bit; this.status(); }
  // 租约过期：release_inputs（blocked |= raw，交还指针）+ 会话号加一
  expire() {
    this.blocked |= this.raw;
    this.owner = 'POINTER';
    this.emit({ type: EVT.OWNER, owner: 'POINTER' });
    this.session += 1;
  }
  count(name) { return this.log.filter(([n]) => n === name).length; }
  async sendReport(id, bytes) {
    const cmd = bytes[1];
    const seq = bytes[8] | (bytes[9] << 8) | (bytes[10] << 16) | (bytes[11] << 24);
    const value = bytes[16];
    const name = Object.keys(CMD).find((k) => CMD[k] === cmd);
    let result = RESULT_CODE.OK;
    if (cmd === CMD.CLAIM) {
      if (this.raw & (L | R)) result = RESULT_CODE.HELD;
      else {
        this.blocked |= this.raw;
        this.owner = 'HOST';
        setTimeout(() => this.emit({ type: EVT.OWNER, owner: 'HOST' }), 1);
      }
    } else if (cmd === CMD.RECORD && value) {
      if (this.owner !== 'HOST') result = RESULT_CODE.CONFLICT;
      else if (!(this.raw & ~this.blocked & V)) result = RESULT_CODE.HELD;
    }
    if (cmd !== CMD.KEEPALIVE) this.log.push([name, Object.keys(RESULT_CODE).find((k) => RESULT_CODE[k] === result)]);
    const delay = cmd === CMD.HELLO ? this.helloDelay : 1;
    setTimeout(() => this.emit({ type: EVT.ACK, commandSequence: seq, value: result }), delay);
  }
}

class FakeHid extends EventTarget {
  constructor(dev) { super(); this.dev = dev; }
  async requestDevice() { return [this.dev]; }
  async getDevices() { return []; }
}

// 路由器的定时器（重接延迟、长短按）用假钟，手里控制；ControllerSession 的回执 / KEEPALIVE 用真定时器
function fakeTimers() {
  let now = 0;
  let nextId = 0;
  const queue = new Map();
  return {
    setTimeout(fn, ms) { nextId += 1; queue.set(nextId, { at: now + ms, fn }); return nextId; },
    clearTimeout(id) { queue.delete(id); },
    advance(ms) {
      now += ms;
      for (const [id, t] of [...queue].sort((a, b) => a[1].at - b[1].at)) {
        if (t.at <= now) { queue.delete(id); t.fn(); }
      }
    },
    get pending() { return queue.size; },
  };
}

function recorderActions(extra = {}) {
  const calls = [];
  const names = ['talkDown', 'talkUp', 'execute', 'cancel', 'lassoDown', 'lassoUp', 'cycle', 'compareDown', 'compareUp',
    'setStage', 'toggleFullscreen', 'toggleCues', 'openSettings'];
  const actions = {};
  for (const n of names) {
    actions[n] = (...args) => {
      calls.push(args.length ? `${n}(${args.join(',')})` : n);
      return extra[n]?.(...args);
    };
  }
  return { calls, actions };
}

function setupRouter({ claimMic = true, hid = null, extra = {}, hasFocus } = {}) {
  const timers = fakeTimers();
  const { calls, actions } = recorderActions(extra);
  const cfg = { keys: { ...DEFAULT_KEYS }, handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic } };
  const keyLog = [];
  const router = new InputRouter({
    getConfig: () => cfg, actions, hid, timers, getGamepads: () => [], requestFrame: () => null,
    onKey: (k) => keyLog.push(`${k.key}${k.down ? '↓' : '↑'}`),
  });
  const doc = new EventTarget();
  doc.hidden = false;
  if (hasFocus) doc.hasFocus = hasFocus;
  const win = new EventTarget();
  win.document = doc;
  router.attach(win);
  const setHidden = (h) => { doc.hidden = h; doc.dispatchEvent(new Event('visibilitychange')); };
  return { router, timers, calls, keyLog, doc, win, cfg, setHidden };
}

async function connectAndClaim(router, dev) {
  await router.connectHandle();
  assert.equal(await waitFor(() => router.handle.claimed), true, '连上后自动接管');
}

// 接管被固件收回（租约过期），重接的定时器先不跑：模拟「重接失败 / 还在途中」的掉接管状态
async function dropClaim(router, dev) {
  dev.expire();
  assert.equal(await waitFor(() => !router.handle.claimed), true);
  await sleep(30); // 拿到新会话号的状态帧
}

// ───────────────────────── 1. 有键按着不发 CLAIM ─────────────────────────

test('INT-1 按住手柄 V 说话时发起的重新接管（talkDown 里调 claimHandleMic(true)）：不发 CLAIM、立即回 false；V 一直算按着，真松开后才补发', async () => {
  const dev = new FirmwareLikeDevice();
  let claimResult = null;
  const env = setupRouter({
    hid: new FakeHid(dev),
    extra: { talkDown: () => { env.router.claimHandleMic(true).then((v) => { claimResult = v; }); } },
  });
  try {
    await connectAndClaim(env.router, dev);
    await dropClaim(env.router, dev);
    const claims = dev.count('CLAIM');

    dev.press(V);
    assert.equal(await waitFor(() => env.calls.includes('talkDown')), true);
    assert.equal(await waitFor(() => claimResult !== null), true);
    assert.equal(claimResult, false, '有键按着：立即回 false（不抛错、不等）');
    assert.equal(env.router.pendingReclaim, true, '记成待接管');
    await sleep(120); // 十几帧状态帧
    assert.equal(dev.count('CLAIM'), claims, '按着 V 时没发 CLAIM');
    assert.equal(dev.blocked & V, 0, 'V 没被固件屏蔽');
    assert.ok(!env.calls.includes('talkUp'), '没有假的「V 松开」：这一句没被提前收掉');

    dev.release(V);
    assert.equal(await waitFor(() => env.calls.includes('talkUp')), true, '真松开才 talkUp');
    assert.equal(await waitFor(() => env.router.handle.claimed), true, '松开后补发接管');
    assert.equal(dev.count('CLAIM'), claims + 1);
    assert.equal(env.router.pendingReclaim, false);
    assert.deepEqual(env.calls.filter((c) => c === 'talkDown' || c === 'talkUp'), ['talkDown', 'talkUp']);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 流程组的做法：talkUp 收尾时（V 已松开）调 claimHandleMic(true) → 马上发出，接上', async () => {
  const dev = new FirmwareLikeDevice();
  let claimResult = null;
  const env = setupRouter({
    hid: new FakeHid(dev),
    extra: { talkUp: () => env.router.claimHandleMic(true).then((v) => { claimResult = v; }) },
  });
  try {
    await connectAndClaim(env.router, dev);
    await dropClaim(env.router, dev);
    dev.press(V);
    await sleep(60);
    dev.release(V);
    assert.equal(await waitFor(() => claimResult !== null), true);
    assert.equal(claimResult, true, 'V 已经松开：照常接管，返回 true');
    assert.equal(env.router.handle.claimed, true);
    assert.equal(dev.blocked, 0);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 回到前台（visibilitychange → maybeReclaim）那一刻按着 V：先不接，松开后补发', async () => {
  const dev = new FirmwareLikeDevice();
  const env = setupRouter({ hid: new FakeHid(dev) });
  try {
    await connectAndClaim(env.router, dev);
    env.setHidden(true);
    await dropClaim(env.router, dev);
    env.timers.advance(1000); // 后台不抢
    env.setHidden(false);
    // 回前台后立刻按住 V 说话（maybeReclaim 的 HELLO 还在等回执）
    dev.press(V);
    await sleep(150);
    assert.equal(dev.count('CLAIM'), 1, '只有最初那次接管，按着 V 时没再发 CLAIM');
    assert.ok(!env.calls.includes('talkUp'), 'V 没被屏蔽');
    dev.release(V);
    assert.equal(await waitFor(() => env.router.handle.claimed), true, '松开后接上');
    assert.deepEqual(env.calls.filter((c) => c.startsWith('talk')), ['talkDown', 'talkUp']);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 接管在途（HELLO 等回执）时用户按下 V：发 CLAIM 前再问一次，推迟到松开', async () => {
  const dev = new FirmwareLikeDevice({ helloDelay: 60 });
  const env = setupRouter({ hid: new FakeHid(dev), claimMic: false }); // 不自动接管，手动发起
  try {
    await env.router.connectHandle();
    await sleep(30);
    env.cfg.handle.claimMic = true;
    const p = env.router.claimHandleMic(true); // 这时没键按着，开始 HELLO
    await sleep(15);
    dev.press(V);                              // HELLO 回执还没到就按下了 V
    assert.equal(await p, false, 'CLAIM 被推迟：回 false');
    assert.equal(dev.count('HELLO'), 1);
    assert.equal(dev.count('CLAIM'), 0, '没发 CLAIM');
    assert.equal(env.router.pendingReclaim, true);
    await sleep(60);
    assert.ok(!env.calls.includes('talkUp'));
    dev.release(V);
    assert.equal(await waitFor(() => env.router.handle.claimed), true, '松开后补发');
    assert.equal(dev.count('CLAIM'), 1);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 连上那一刻 L 正按着：自动接管不再被回 HELD 报错，L 松开后接上', async () => {
  const dev = new FirmwareLikeDevice();
  const env = setupRouter({ hid: new FakeHid(dev) });
  const phases = [];
  env.router.onHandleState((h) => phases.push(h.phase));
  try {
    dev.raw = L; // 用户拿手柄当鼠标按着左键
    await env.router.connectHandle();
    await sleep(80);
    assert.equal(dev.count('CLAIM'), 0, 'L 按着：不发 CLAIM（发了会回 HELD）');
    assert.ok(!phases.includes('error'), '没报「接管失败」');
    dev.release(L);
    assert.equal(await waitFor(() => env.router.handle.claimed), true, 'L 松开后接上');
    assert.deepEqual(dev.log.filter(([n]) => n === 'CLAIM'), [['CLAIM', 'OK']]);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 待接管期间自己交还 / 断开：不再补发；已经接管时按着键调 claimHandleMic(true) 照样回 true', async () => {
  const dev = new FirmwareLikeDevice();
  const env = setupRouter({ hid: new FakeHid(dev) });
  try {
    await connectAndClaim(env.router, dev);
    dev.press(S);
    await sleep(30);
    assert.equal(await env.router.claimHandleMic(true), true, '已接管：不推迟');
    dev.release(S);
    await sleep(30);

    await dropClaim(env.router, dev);
    dev.press(V);
    await sleep(30);
    assert.equal(await env.router.claimHandleMic(true), false);
    assert.equal(env.router.pendingReclaim, true);
    assert.equal(await env.router.claimHandleMic(false), false, '用户关掉接管开关');
    assert.equal(env.router.pendingReclaim, false, '待接管作废');
    const claims = dev.count('CLAIM');
    dev.release(V);
    await sleep(80);
    assert.equal(dev.count('CLAIM'), claims, '松开后也不补发');
    assert.equal(env.router.handle.claimed, false);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 待接管时窗口失焦（不隐藏）：待接管不作废，V 松开后照样补发；回到焦点不靠 visibilitychange', async () => {
  const dev = new FirmwareLikeDevice();
  let focused = true;
  const env = setupRouter({ hid: new FakeHid(dev), hasFocus: () => focused });
  try {
    await connectAndClaim(env.router, dev);
    env.setHidden(true);
    await dropClaim(env.router, dev);
    env.timers.advance(1000); // 后台不抢
    dev.press(V);             // 后台时按住 V（V 不是鼠标键，照常算说话）
    await sleep(20);
    env.setHidden(false);     // 按着 V 回到前台 → maybeReclaim → 有键按着，记成待接管
    assert.equal(env.router.pendingReclaim, true, '回前台那一刻 V 按着：待接管');
    assert.equal(dev.count('CLAIM'), 1, '只有最初那次接管');
    focused = false;
    env.win.dispatchEvent(new Event('blur')); // 窗口失焦，但页面没被隐藏
    assert.equal(env.router.pendingReclaim, true, '失焦不作废待接管');
    dev.release(V);
    assert.equal(await waitFor(() => env.router.handle.claimed), true, 'V 松开后补发接管，不用等 visibilitychange');
    focused = true;
    assert.deepEqual(dev.log.filter(([n]) => n === 'CLAIM'), [['CLAIM', 'OK'], ['CLAIM', 'OK']]);
    assert.equal(dev.blocked, 0, '补发时没有键按着，没屏蔽任何键');
    assert.equal(env.router.pendingReclaim, false);
    assert.deepEqual(env.calls.filter((c) => c.startsWith('talk')), ['talkDown', 'talkUp'], '后台按下的 V 照常说话（V 不是鼠标键）');
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 失焦清掉了 handleActive，但 V 仍按着：中途按松别的键不补发（看 session.buttons），V 松开才发', async () => {
  const dev = new FirmwareLikeDevice();
  let focused = true;
  const env = setupRouter({ hid: new FakeHid(dev), hasFocus: () => focused });
  try {
    await connectAndClaim(env.router, dev);
    await dropClaim(env.router, dev); // 前台掉了接管，重接的定时器还没到点
    dev.press(V);                     // 前台按住 V 说话（照常登记）
    await sleep(20);
    env.timers.advance(1000);         // 到点 maybeReclaim：V 按着 → 待接管
    assert.equal(env.router.pendingReclaim, true);
    assert.equal(dev.count('CLAIM'), 1);
    focused = false;
    env.win.dispatchEvent(new Event('blur')); // releaseAll：说话收尾、handleActive 清空
    assert.deepEqual(env.calls.filter((c) => c.startsWith('talk')), ['talkDown', 'talkUp'], '失焦时说话照常收尾');
    assert.equal(env.router.handleActive.size, 0);
    assert.equal(env.router.pendingReclaim, true, '待接管还在');
    dev.press(S);                     // V 还按着，按一下 S（取消在没焦点时也算数，会登记进 handleActive）
    await sleep(20);
    dev.release(S);
    await sleep(40);
    assert.equal(dev.count('CLAIM'), 1, 'S 松开时 V 还按着：不补发');
    assert.equal(env.router.pendingReclaim, true);
    dev.release(V);
    assert.equal(await waitFor(() => env.router.handle.claimed), true, 'V 松开后补发');
    assert.equal(dev.count('CLAIM'), 2);
    assert.equal(dev.blocked, 0);
    assert.deepEqual(env.calls.filter((c) => c.startsWith('talk')), ['talkDown', 'talkUp'], 'V 松开不再多出一次 talkUp');
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 待接管时页面进后台：键在后台松开不发 CLAIM；回前台再接（不因 releaseAll 留着待接管而在后台抢）', async () => {
  const dev = new FirmwareLikeDevice();
  const env = setupRouter({ hid: new FakeHid(dev) });
  try {
    await connectAndClaim(env.router, dev);
    await dropClaim(env.router, dev);
    dev.press(V);
    await sleep(20);
    env.timers.advance(1000);
    assert.equal(env.router.pendingReclaim, true);
    env.setHidden(true);
    assert.equal(env.router.pendingReclaim, true, '隐藏也不在 releaseAll 里作废');
    dev.release(V);
    await sleep(60);
    assert.equal(dev.count('CLAIM'), 1, '后台不抢');
    assert.equal(env.router.pendingReclaim, false, '松开时已经消费掉（maybeReclaim 因页面隐藏跳过）');
    env.setHidden(false);
    assert.equal(await waitFor(() => env.router.handle.claimed), true, '回前台接上');
    assert.equal(dev.count('CLAIM'), 2);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 detach 时待接管作废', async () => {
  const dev = new FirmwareLikeDevice();
  const env = setupRouter({ hid: new FakeHid(dev) });
  try {
    await connectAndClaim(env.router, dev);
    await dropClaim(env.router, dev);
    dev.press(V);
    await sleep(20);
    env.timers.advance(1000);
    assert.equal(env.router.pendingReclaim, true);
    env.router.detach();
    assert.equal(env.router.pendingReclaim, false);
    dev.release(V);
    await sleep(60);
    assert.equal(dev.count('CLAIM'), 1, '卸下后不再补发');
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-1 端到端（真 Flow + 真 InputRouter + 假固件）：第 5 档掉了接管时按住手柄 V 说 0.6 秒，这一句完整识别，不报「太短了」', async () => {
  const dev = new FirmwareLikeDevice();
  const cfg = {
    version: 1, stage: 5,
    tools: [{ id: 'image-api', name: '我的生图软件', kind: 'image-api', enabled: true }, { id: 'claude-code', name: 'Claude Code', kind: 'desktop', enabled: true }],
    defaultImageTool: 'image-api', defaultCodeTool: 'claude-code', confirmApply: { 5: true },
    keys: { ...DEFAULT_KEYS }, ui: {}, image: {}, audio: { deviceId: '', preferBoardMic: true },
    handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: true },
  };
  const asr = [];
  const api = {
    state: async () => ({ config: cfg, keys: { dashscope: { has: true } }, session: { id: 's1', currentId: null, versions: [], turns: [] } }),
    asr: async () => { asr.push(1); return { text: '让 Claude Code 写个脚本', ms: 300 }; },
    translate: async (b, h) => { h.onTag?.('编程'); h.onDelta?.('写脚本'); return { tag: '编程', text: '写脚本', ms: 50 }; },
    putConfig: async (p) => ({ config: { ...cfg, ...p } }),
  };
  let t0 = 0;
  const recorder = {
    running: false,
    async start() { this.running = true; t0 = Date.now(); return { label: 'x' }; },
    async stop() { this.running = false; const ms = Date.now() - t0; return ms < 350 ? null : { wavBase64: 'AAAA', peak: 0.3, durationMs: ms }; },
    async cancel() { this.running = false; },
  };
  const mics = [{ kind: 'audioinput', deviceId: 'default', label: '默认 - MacBook Pro麦克风' }, { kind: 'audioinput', deviceId: 'board', label: 'Held-key microphone (cafe:4031)' }];
  const flow = new Flow({ api, recorder, listMics: async () => mics, pickMic, clipboard: { writeText: async () => {} } });
  await flow.boot();
  const router = new InputRouter({
    getConfig: () => flow.state.config || {},
    actions: { talkDown: () => flow.talkDown(), talkUp: () => flow.talkUp(), cancel: () => flow.cancel(), execute: () => {} },
    hid: new FakeHid(dev), timers: fakeTimers(), getGamepads: () => [], requestFrame: () => null,
  });
  const doc = new EventTarget(); doc.hidden = false;
  const win = new EventTarget(); win.document = doc;
  router.attach(win);
  flow.d.router = router;
  router.onHandleState((h) => flow.setHandle(h));
  try {
    await router.connectHandle();
    assert.equal(await waitFor(() => router.handle.claimed), true);
    await dropClaim(router, dev);
    flow.setHandle(router.handle);

    dev.press(V);
    await sleep(600);
    assert.equal(flow.state.phase, 'listening', '按着 V 一直在听（没被假的松开掐断）');
    dev.release(V);
    assert.equal(await waitFor(() => asr.length === 1, 2000), true, '松手后照常识别一次');
    assert.notEqual(flow.state.notice && flow.state.notice.text, '太短了：按住说完再松手');
    assert.equal(await waitFor(() => router.handle.claimed), true, '收音后接管接回来了，给下一句用');
  } finally {
    await router.disconnectHandle();
    dev.stop();
  }
});

// ───────────────────────── 2. 手柄当鼠标用、页面没焦点 ─────────────────────────

// 只听模式下的假设备：不管 CLAIM，只发带按键的状态帧
function pointerDevice() {
  const dev = new FirmwareLikeDevice();
  return dev;
}

test('INT-2 只听模式、页面在后台：手柄 L / R（兼做鼠标键）不执行、不弹键帽；V 说话、S 取消照常；回前台后照常', async () => {
  const dev = pointerDevice();
  const env = setupRouter({ hid: new FakeHid(dev), claimMic: false });
  try {
    await env.router.connectHandle();
    await sleep(20);
    env.setHidden(true);
    dev.press(L); await sleep(20); dev.release(L); await sleep(20);
    env.timers.advance(1000);
    dev.press(R); await sleep(20); dev.release(R); await sleep(20);
    assert.deepEqual(env.calls, [], '后台：L / R（鼠标键）不触发');
    assert.deepEqual(env.keyLog, []);
    dev.press(V); await sleep(20); dev.release(V); await sleep(20);
    assert.deepEqual(env.calls.filter((c) => c.startsWith('talk')), ['talkDown', 'talkUp'], 'V 不是鼠标键：投递后终端在前台也能按住说下一句');
    dev.press(S); await sleep(20); dev.release(S); await sleep(20);
    assert.ok(env.calls.includes('cancel'), 'S（取消）照常：终端在前台也能取消投递');

    env.setHidden(false);
    const before = env.calls.length;
    dev.press(L); await sleep(20); dev.release(L); await sleep(20);
    assert.deepEqual(env.calls.slice(before), ['execute'], '回到前台：L 短按＝执行');
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-2 只听模式、页面可见但没焦点（hasFocus()=false）：同样不算；按下时没焦点、松开时有焦点也不补发', async () => {
  const dev = pointerDevice();
  let focused = false;
  const env = setupRouter({ hid: new FakeHid(dev), claimMic: false, hasFocus: () => focused });
  try {
    await env.router.connectHandle();
    await sleep(20);
    dev.press(L); await sleep(20);
    focused = true; // 这一下点回了工作台窗口
    dev.release(L); await sleep(20);
    env.timers.advance(1000);
    assert.deepEqual(env.calls, [], '按下时没焦点：整次按键都不算');
    dev.press(L); await sleep(20); dev.release(L); await sleep(20);
    assert.deepEqual(env.calls, ['execute'], '有焦点后照常');
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('INT-2 已接管（手柄不是鼠标）：页面在后台时按键照常发给工作台', async () => {
  const dev = new FirmwareLikeDevice();
  const env = setupRouter({ hid: new FakeHid(dev), claimMic: true });
  try {
    await connectAndClaim(env.router, dev);
    env.doc.hidden = true; // 只改可见性，不触发 visibilitychange（保持接管，单看按键规则）
    dev.press(L); await sleep(20); dev.release(L); await sleep(20);
    assert.deepEqual(env.calls, ['execute']);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('助手在线、只听模式、页面没焦点：四个键都归菜单栏助手，页面连 V / S 也不接；有焦点或助手下线后照常', async () => {
  const dev = pointerDevice();
  let focused = false;
  const env = setupRouter({ hid: new FakeHid(dev), claimMic: false, hasFocus: () => focused });
  try {
    await env.router.connectHandle();
    await sleep(20);
    env.router.helperOnline = true;
    for (const k of [V, S, L, R]) { dev.press(k); await sleep(20); dev.release(k); await sleep(20); }
    env.timers.advance(1000);
    assert.deepEqual(env.calls, [], '后台四个键都不归页面');
    assert.deepEqual(env.keyLog, [], '也不弹键帽');
    focused = true;
    dev.press(S); await sleep(20); dev.release(S); await sleep(20);
    assert.deepEqual(env.calls, ['cancel'], '页面有焦点：照常');
    focused = false;
    env.router.helperOnline = false;
    dev.press(S); await sleep(20); dev.release(S); await sleep(20);
    assert.deepEqual(env.calls, ['cancel', 'cancel'], '助手下线：V / S 在后台照旧归页面');
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

test('助手在线但页面已接管手柄：页面在后台时按键照常归页面（助手那边让路）', async () => {
  const dev = new FirmwareLikeDevice();
  const env = setupRouter({ hid: new FakeHid(dev), claimMic: true });
  try {
    await connectAndClaim(env.router, dev);
    env.router.helperOnline = true;
    env.doc.hidden = true;
    dev.press(L); await sleep(20); dev.release(L); await sleep(20);
    assert.deepEqual(env.calls, ['execute']);
  } finally {
    await env.router.disconnectHandle();
    dev.stop();
  }
});

// ───────────────────────── 3 / 5 / 6. 设置里录键 ─────────────────────────

class FakeWindow extends EventTarget {
  removeEventListener(type, fn, opts) {
    super.removeEventListener(type, fn, typeof opts === 'boolean' ? { capture: opts } : opts);
  }
}

function withFakeWindow(fn) {
  const had = Object.prototype.hasOwnProperty.call(globalThis, 'window');
  const old = globalThis.window;
  globalThis.window = new FakeWindow();
  const done = () => { if (had) globalThis.window = old; else delete globalThis.window; };
  try {
    const r = fn(globalThis.window);
    if (r && typeof r.then === 'function') return r.finally(done);
    done();
    return r;
  } catch (err) {
    done();
    throw err;
  }
}

function keyEvent(type, code, extra = {}) {
  const e = new Event(type, { cancelable: true });
  Object.assign(e, { code, repeat: false, metaKey: false, ctrlKey: false, altKey: false, shiftKey: false, isComposing: false, ...extra });
  return e;
}

const DEF_KEYS = { talk: ['Space', 'KeyV'], execute: ['Enter', 'NumpadEnter'], cancel: ['Escape', 'KeyS'], lasso: ['KeyL'], cycle: ['KeyR'], compare: ['KeyC'] };

// 真 Settings 方法 + 假 flow（updateConfig 记下来并照服务端规则截到 6 个）
function binder(keys = DEF_KEYS) {
  const st = Object.create(Settings.prototype);
  st.router = { suspended: false };
  st.binding = null;
  st.section = 'keys';
  st.msgs = [];
  st.updates = [];
  st.flow = {
    state: { config: { keys: JSON.parse(JSON.stringify(keys)) } },
    async updateConfig(p) {
      st.updates.push(p);
      const k = {};
      for (const [a, list] of Object.entries(p.keys || {})) k[a] = [...new Set(list)].slice(0, 6);
      this.state.config = { ...this.state.config, keys: { ...this.state.config.keys, ...k } };
    },
  };
  st.setMsg = (text, tone) => { st.msgs.push([text, tone]); };
  st.renderSection = () => {};
  st.renderNav = () => {};
  st.stopLogPoll = () => {};
  return st;
}

const navClick = (sec) => ({ target: { closest: (sel) => (sel === '[data-sec]' ? { dataset: { sec } } : null) } });

test('INT-3 录键中途点左侧别的分区：录键结束、监听摘掉、router 恢复；之后在别的分区打字不被吃、不绑', () => withFakeWindow(async (win) => {
  const st = binder();
  st.startBinding('talk');
  assert.equal(st.binding, 'talk');
  assert.equal(st.router.suspended, true);
  await st.onClick(navClick('models'), 'drawer');
  assert.equal(st.section, 'models');
  assert.equal(st.binding, null, '录键结束');
  assert.equal(st.bindHandler, null);
  assert.equal(st.bindUpHandler, null, 'keyup 监听也摘了');
  const e = keyEvent('keydown', 'KeyQ');
  win.dispatchEvent(e);
  assert.equal(e.defaultPrevented, false, '打的字没被吃');
  await sleep(5);
  assert.deepEqual(st.flow.state.config.keys.talk, ['Space', 'KeyV'], '没绑走');
  assert.deepEqual(st.updates, []);
  assert.equal(st.router.suspended, false, '手柄 / 键盘动作恢复');
}));

test('INT-3 onSectionShown 本身也会结束录键（open 到别的分区等路径）', () => withFakeWindow(async () => {
  const st = binder();
  st.startBinding('execute');
  st.section = 'mic';
  st.onSectionShown();
  assert.equal(st.binding, null);
  await sleep(5);
  assert.equal(st.router.suspended, false);
}));

test('INT-5 一个动作已有 6 个键：再绑（尤其从别的动作挪过来）不改任何配置，提示先删一个；没满时照常', () => withFakeWindow(async (win) => {
  const st = binder({ ...DEF_KEYS, talk: ['Space', 'KeyV', 'F13', 'F14', 'F15', 'F16'] });
  st.startBinding('talk');
  win.dispatchEvent(keyEvent('keydown', 'KeyS')); // S 原本是「取消」的
  await sleep(5);
  assert.deepEqual(st.updates, [], '没调 updateConfig');
  assert.deepEqual(st.flow.state.config.keys.cancel, ['Escape', 'KeyS'], 'S 还在「取消」上');
  assert.equal(st.flow.state.config.keys.talk.length, 6);
  assert.match(st.msgs.at(-1)[0], /一个动作最多绑 6 个键，先删掉一个/);
  assert.equal(st.msgs.at(-1)[1], 'warn');

  // 已经绑在这个动作上的键再按一次：不算新增，照常（不报满）
  await st.bind1('talk', 'F13');
  assert.doesNotMatch(st.msgs.at(-1)[0], /最多/);

  // 5 个键时还能绑第 6 个
  const st2 = binder({ ...DEF_KEYS, talk: ['Space', 'KeyV', 'F13', 'F14', 'F15'] });
  await st2.bind1('talk', 'KeyS');
  assert.deepEqual(st2.flow.state.config.keys.talk, ['Space', 'KeyV', 'F13', 'F14', 'F15', 'KeyS']);
  assert.deepEqual(st2.flow.state.config.keys.cancel, ['Escape']);
}));

test('INT-6 给「取消」录键时按 Esc 就绑 Esc（误删后能绑回来）；给别的动作录键时 Esc 仍是不绑了', () => withFakeWindow(async (win) => {
  const st = binder({ ...DEF_KEYS, cancel: ['KeyS'] });
  st.startBinding('cancel');
  const e = keyEvent('keydown', 'Escape');
  win.dispatchEvent(e);
  assert.equal(e.defaultPrevented, true);
  assert.equal(st.binding, null);
  await sleep(5);
  assert.deepEqual(st.flow.state.config.keys.cancel, ['KeyS', 'Escape'], 'Esc 绑回「取消」了');

  const st2 = binder();
  st2.startBinding('talk');
  win.dispatchEvent(keyEvent('keydown', 'Escape'));
  assert.equal(st2.binding, null, '录键结束');
  await sleep(5);
  assert.deepEqual(st2.updates, [], '什么都没绑');

  // 提示文案跟着变
  const tipCancel = Settings.prototype.sec_keys.call({ binding: 'cancel' }, { config: { keys: DEF_KEYS } });
  assert.match(tipCancel, /按 Esc 就绑 Esc/);
  const tipTalk = Settings.prototype.sec_keys.call({ binding: 'talk' }, { config: { keys: DEF_KEYS } });
  assert.match(tipTalk, /按下要绑定的键…（Esc 取消）/);
  assert.doesNotMatch(tipTalk, /按 Esc 就绑 Esc/);
}));

// ───────────────────────── 4. 焦点停在 <select> 上 ─────────────────────────

function fakeSelect() {
  return { tagName: 'SELECT', blurred: 0, blur() { this.blurred += 1; } };
}
function keyObj(code, target, extra = {}) {
  return {
    code, target, repeat: false, metaKey: false, ctrlKey: false, altKey: false, isComposing: false, keyCode: 0,
    defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, ...extra,
  };
}

test('INT-4 焦点停在「派给」下拉框上（选回原项 / 点别处收起，没有 change）：空格、回车、V、数字档位键先失焦再照常处理', () => {
  const { router, calls } = setupRouter({ claimMic: false });
  const sel = fakeSelect();
  const space = keyObj('Space', sel);
  router.onKeyDown(space);
  assert.equal(space.defaultPrevented, true, '空格不再交给下拉框（不会把它弹出来）');
  assert.equal(sel.blurred, 1, '下拉框失焦');
  router.onKeyUp(keyObj('Space', null));
  router.onKeyDown(keyObj('Enter', sel));
  router.onKeyDown(keyObj('KeyR', sel));      // 切目标；字母键也不会被下拉框拿去按首字母跳选
  router.onKeyDown(keyObj('Digit3', sel));
  router.onKeyDown(keyObj('Escape', sel));
  assert.deepEqual(calls, ['talkDown', 'talkUp', 'execute', 'cycle', 'setStage(3)', 'cancel']);
  assert.equal(sel.blurred, 5);
});

test('INT-4 下拉框自己要的键（方向键、Tab）和没绑动作的键照旧交给它；输入框仍然只认 Esc', () => {
  const { router, calls } = setupRouter({ claimMic: false });
  const sel = fakeSelect();
  for (const code of ['ArrowDown', 'ArrowUp', 'Tab', 'Home', 'End', 'KeyQ']) {
    const e = keyObj(code, sel);
    router.onKeyDown(e);
    assert.equal(e.defaultPrevented, false, code + ' 交给下拉框');
  }
  assert.equal(sel.blurred, 0);
  // 用户把方向键绑成动作键：焦点在下拉框上时方向键仍归下拉框
  const bound = setupRouter({ claimMic: false });
  bound.cfg.keys = { ...DEFAULT_KEYS, cycle: ['ArrowDown'] };
  const e2 = keyObj('ArrowDown', sel);
  bound.router.onKeyDown(e2);
  assert.equal(e2.defaultPrevented, false);
  assert.deepEqual(bound.calls, []);

  const input = { tagName: 'INPUT', blurred: 0, blur() { this.blurred += 1; } };
  const e3 = keyObj('Space', input);
  router.onKeyDown(e3);
  router.onKeyDown(keyObj('Enter', input));
  assert.equal(e3.defaultPrevented, false, '输入框里的空格照常打字');
  assert.deepEqual(calls, []);
  router.onKeyDown(keyObj('Escape', input));
  assert.equal(input.blurred, 1);
  assert.deepEqual(calls, ['cancel']);
});

// ───────────────────────── 7. 设置·麦克风「将使用」 ─────────────────────────

const MICS = [
  { kind: 'audioinput', deviceId: 'default', label: '默认 - MacBook Pro麦克风' },
  { kind: 'audioinput', deviceId: 'builtin', label: 'MacBook Pro麦克风' },
  { kind: 'audioinput', deviceId: 'board', label: 'Held-key microphone (cafe:4031)' },
];

function micState({ stage, claimed, claimMic = true, preferBoardMic = true }) {
  return {
    stage,
    handle: { connected: true, claimed },
    mic: { label: '' },
    session: { id: 's1', versions: [] },
    config: { audio: { deviceId: '', preferBoardMic }, handle: { claimMic } },
  };
}
const micHtml = (s, mics = MICS) => Settings.prototype.sec_mic.call({ mics, describeMics, micErr: '', router: null }, s);
const pickLineOf = (html) => (html.match(/<div class="msg[^"]*">将使用：.*?<\/div>/s) || [''])[0];

test('INT-7 第 1–4 档（即使开了接管）：「将使用」是系统默认麦，并说明只在第 5 档已接管、按住手柄 V 时才用手柄麦', () => {
  for (const stage of [1, 3, 4]) {
    const line = pickLineOf(micHtml(micState({ stage, claimed: true })));
    assert.match(line, /将使用：<b>默认 - MacBook Pro麦克风<\/b> ·/, `第 ${stage} 档`);
    assert.doesNotMatch(line.split('<br>')[0], /手柄麦）/, '主句不说用手柄麦');
    assert.match(line, /第 5 档已接管、按住手柄 V 说话时才用手柄麦/);
  }
  // 第 5 档但接管掉了：同样是系统默认
  const lost = pickLineOf(micHtml(micState({ stage: 5, claimed: false })));
  assert.match(lost, /将使用：<b>默认 - MacBook Pro麦克风<\/b>/);
});

test('INT-7 第 5 档已接管：两种情况都列出（按住手柄 V：手柄麦；键盘 / 屏幕按钮说话：系统默认）', () => {
  const line = pickLineOf(micHtml(micState({ stage: 5, claimed: true })));
  assert.match(line, /按住手柄 V：<b>Held-key microphone \(cafe:4031\)<\/b>（手柄麦）/);
  assert.match(line, /键盘 \/ 屏幕按钮说话：<b>默认 - MacBook Pro麦克风<\/b>/);
});

test('INT-7 没开接管 / 关了手柄麦优先 / 手动选了设备：两种情况一样，只显示一行', () => {
  const noClaim = pickLineOf(micHtml(micState({ stage: 5, claimed: false, claimMic: false })));
  assert.match(noClaim, /将使用：<b>默认 - MacBook Pro麦克风<\/b> · 找到了手柄麦克风<\/div>/);
  const chosen = micState({ stage: 5, claimed: true });
  chosen.config.audio.deviceId = 'builtin';
  assert.match(pickLineOf(micHtml(chosen)), /将使用：<b>MacBook Pro麦克风<\/b> ·/);
  // POC 麦不是闸门型：不分情况
  const poc = [...MICS.slice(0, 2), { kind: 'audioinput', deviceId: 'poc', label: 'AI KEY Mic POC' }];
  assert.match(pickLineOf(micHtml(micState({ stage: 3, claimed: false }), poc)), /将使用：<b>AI KEY Mic POC<\/b>（手柄麦）/);
});

test('INT-7 「自动」选项和「手柄麦优先」说明写成真实规则；切档 / 接管变化会重画麦克风分区', () => {
  const html = micHtml(micState({ stage: 3, claimed: false }));
  assert.match(html, /自动（只在第 5 档已接管、按住手柄 V 时用手柄麦/);
  assert.match(html, /<small>只在第 5 档已接管、按住手柄 V 时用手柄麦/);
  assert.doesNotMatch(html, /开了「接管手柄麦」才用手柄麦/);

  const ctx = { section: 'mic', busy: '', msg: null, binding: null };
  const sig = (s) => Settings.prototype.sectionSig.call(ctx, s);
  const a = micState({ stage: 3, claimed: false });
  assert.notEqual(sig(a), sig({ ...a, stage: 5 }), '切档要重画');
  assert.notEqual(sig({ ...a, stage: 5 }), sig({ ...a, stage: 5, handle: { connected: true, claimed: true } }), '接管变化要重画');
});

test('INT-7 / INT-1 设置里打开「接管手柄麦」时正按着手柄键：提示松开就接管，不报错；配置写好后补一次接管', async () => {
  const st = Object.create(Settings.prototype);
  const msgs = [];
  st.setMsg = (t, tone) => msgs.push([t, tone]);
  const updates = [];
  st.flow = { updateConfig: async (p) => { updates.push(p); }, setHandle() {} };
  // ① 推迟中：pendingReclaim 还在
  const r1 = { handle: { connected: true, claimed: false, text: '' }, pendingReclaim: true, reclaims: 0,
    async claimHandleMic() { return false; }, async maybeReclaim() { this.reclaims += 1; } };
  st.router = r1;
  await st.claimMic(true);
  assert.deepEqual(updates, [{ handle: { claimMic: true } }]);
  assert.equal(r1.reclaims, 0, '还在等松键：不重复发起');
  assert.match(msgs.at(-1)[0], /松开手柄上的键就接管/);
  // ② 键在配置写好之前就松开了（补发那次因为 claimMic 还没开被跳过）：配置写好后再接一次
  const r2 = { handle: { connected: true, claimed: false, text: '' }, pendingReclaim: false, reclaims: 0,
    async claimHandleMic() { return false; }, // 推迟过，但补发那次已经跑过（配置还没开，被跳过）
    async maybeReclaim() { this.reclaims += 1; this.handle.claimed = true; } };
  st.router = r2;
  await st.claimMic(true);
  assert.equal(r2.reclaims, 1);
  assert.match(msgs.at(-1)[0], /接管了手柄麦克风/);
});
