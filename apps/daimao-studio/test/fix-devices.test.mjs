// 设备组修复的回归测试（DEV-2 / DEV-3 / F8 / DEV-6 / DEV-7 / SEC-5 / SEC-6 / F7）。
// 全部 Node 下跑、全部假设备：假 WebHID、假时钟、假 canvas、假 window（只在设置相关的测试里临时挂上）。不联网、不花钱。
import test from 'node:test';
import assert from 'node:assert/strict';

import { InputRouter, DEFAULT_KEYS, RECLAIM_DELAY_MS } from '../public/js/input.js';
import { ControllerSession, AIKEY_FILTER } from '../public/js/controller.js';
import { encodeDeviceFrame, EVT, CMD } from '../public/js/aikey-frames.js';
import { micErrorMessage } from '../public/js/recorder.js';
import { Lasso, BEGIN_MIN_EXTENT, MIN_AREA } from '../public/js/lasso.js';
import { Settings, maskKeyTail } from '../public/js/settings.js';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ───────────────────────── 共用假件 ─────────────────────────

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

class FakeHidDevice extends EventTarget {
  constructor({ session = 5 } = {}) {
    super();
    this.vendorId = AIKEY_FILTER.vendorId;
    this.productId = AIKEY_FILTER.productId;
    this.productName = 'AI KEY 测试手柄';
    this.collections = [{ usagePage: 0xff00, usage: 1 }];
    this.opened = false;
    this.sent = [];
    this.session = session;
  }
  async open() { this.opened = true; }
  async close() { this.opened = false; }
  async sendReport(id, bytes) {
    const seq = bytes[8] | (bytes[9] << 8) | (bytes[10] << 16) | (bytes[11] << 24);
    this.sent.push(bytes[1]);
    setTimeout(() => this.emit({ type: EVT.ACK, commandSequence: seq, value: 0 }), 1);
  }
  emit(fields) {
    const bytes = encodeDeviceFrame({ session: this.session, ...fields });
    const ev = new Event('inputreport');
    ev.reportId = 2;
    ev.data = new DataView(bytes.buffer);
    this.dispatchEvent(ev);
  }
  status() { this.emit({ type: EVT.STATUS, buttons: 0 }); }
  // 固件发「归属」事件：租约过期 / 交还时是 POINTER
  owner(who) { this.emit({ type: EVT.OWNER, owner: who }); }
  count(cmd) { return this.sent.filter((c) => c === cmd).length; }
}

class FakeHid extends EventTarget {
  constructor({ pick = null } = {}) { super(); this.pick = pick; }
  async requestDevice() { return this.pick ? [this.pick] : []; }
  async getDevices() { return []; }
}

function keyEvent(type, code, extra = {}) {
  const e = new Event(type, { cancelable: true });
  Object.assign(e, { code, repeat: false, metaKey: false, ctrlKey: false, altKey: false, shiftKey: false, isComposing: false, ...extra });
  return e;
}

function recorderActions() {
  const calls = [];
  const names = ['talkDown', 'talkUp', 'execute', 'cancel', 'lassoDown', 'lassoUp', 'cycle', 'compareDown', 'compareUp',
    'setStage', 'toggleFullscreen', 'toggleCues', 'openSettings'];
  const actions = {};
  for (const n of names) actions[n] = (...args) => { calls.push(args.length ? `${n}(${args.join(',')})` : n); };
  return { calls, actions };
}

// 路由器 + 带 document（可切 hidden）的假窗口
function setupRouter({ config = {}, hid = null } = {}) {
  const timers = fakeTimers();
  const { calls, actions } = recorderActions();
  let cfg = { keys: { ...DEFAULT_KEYS }, handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: false }, ...config };
  const router = new InputRouter({
    getConfig: () => cfg, actions, hid, timers, getGamepads: () => [], requestFrame: () => null,
  });
  const doc = new EventTarget();
  doc.hidden = false;
  const win = new EventTarget();
  win.document = doc;
  router.attach(win);
  const setHidden = (hidden) => { doc.hidden = hidden; doc.dispatchEvent(new Event('visibilitychange')); };
  const press = (code, extra) => { const e = keyEvent('keydown', code, extra); win.dispatchEvent(e); return e; };
  const release = (code, extra) => { const e = keyEvent('keyup', code, extra); win.dispatchEvent(e); return e; };
  return { router, timers, calls, doc, win, setHidden, press, release, setConfig: (c) => { cfg = { ...cfg, ...c }; } };
}

const CLAIM_ON = { handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: true } };

async function waitFor(pred, ms = 800) {
  for (let i = 0; i < ms / 10 && !pred(); i += 1) await sleep(10);
  return pred();
}

// 连上并（按配置）自动接管。接管要先收到一帧状态拿会话号
async function connectClaimed(router, device) {
  const p = router.connectHandle();
  await sleep(5);
  device.status();
  await p;
  assert.equal(await waitFor(() => router.handle.claimed), true, '连上后自动接管');
}

// ───────────────────────── DEV-2：接管被收回后停 keepalive、回到前台自动接回 ─────────────────────────

test('DEV-2 controller：固件发 OWNER=POINTER（租约过期）→ 不再是接管状态，KEEPALIVE 定时器停掉', async () => {
  const device = new FakeHidDevice({ session: 7 });
  const hid = new FakeHid({ pick: device });
  let intervalFn = null;
  const timers = { setInterval: (fn) => { intervalFn = fn; return 42; }, clearInterval: (id) => { if (id === 42) intervalFn = null; } };
  const states = [];
  const s = new ControllerSession({ hid, timers, onState: (st) => states.push(st.phase) });
  await s.connect();
  device.status();
  assert.equal(await s.claim(), true);
  assert.equal(typeof intervalFn, 'function', '接管后开始 KEEPALIVE');
  device.owner('HOST');
  assert.equal(typeof intervalFn, 'function', 'OWNER=HOST 不停 KEEPALIVE');
  device.owner('POINTER');
  assert.equal(s.claimed, false);
  assert.equal(s.owner, 'POINTER');
  assert.equal(intervalFn, null, 'OWNER=POINTER 后 KEEPALIVE 停了');
  assert.deepEqual(states.slice(-1), ['pointer']);
  await s.close();
});

test('DEV-2 router：页面在前台时接管被收回 → 稍等一下自动重新接管（HELLO/CLAIM 重发）', async () => {
  const device = new FakeHidDevice();
  const { router, timers } = setupRouter({ hid: new FakeHid({ pick: device }), config: CLAIM_ON });
  await connectClaimed(router, device);
  const hellos = device.count(CMD.HELLO);
  device.owner('POINTER'); // 租约过期
  assert.equal(router.handle.claimed, false);
  assert.equal(router.handle.phase, 'pointer');
  assert.equal(timers.pending, 1, '排了一次延迟重接');
  timers.advance(RECLAIM_DELAY_MS - 1);
  await sleep(5);
  assert.equal(device.count(CMD.HELLO), hellos, '还没到点不发');
  timers.advance(1);
  assert.equal(await waitFor(() => router.handle.claimed), true, '自动接回来了');
  assert.equal(device.count(CMD.HELLO), hellos + 1);
  assert.equal(router.handle.phase, 'host');
  await router.disconnectHandle();
});

test('DEV-2 router：页面在后台时被收回先不抢，回到前台（visibilitychange）再接管', async () => {
  const device = new FakeHidDevice();
  const { router, timers, setHidden } = setupRouter({ hid: new FakeHid({ pick: device }), config: CLAIM_ON });
  await connectClaimed(router, device);
  const hellos = device.count(CMD.HELLO);
  setHidden(true);          // 切到终端，工作台被盖住
  device.owner('POINTER');  // 后台定时器被节流，租约过期
  timers.advance(RECLAIM_DELAY_MS);
  await sleep(20);
  assert.equal(router.handle.claimed, false, '后台不抢');
  assert.equal(device.count(CMD.HELLO), hellos);
  setHidden(false);         // 回到工作台
  assert.equal(await waitFor(() => router.handle.claimed), true, '回到前台自动接管');
  assert.equal(device.count(CMD.HELLO), hellos + 1);
  await router.disconnectHandle();
});

test('DEV-2 router：自己交还（关掉接管开关）不会被自动抢回；重新打开后被收回又会自动接', async () => {
  const device = new FakeHidDevice();
  const { router, timers, setHidden } = setupRouter({ hid: new FakeHid({ pick: device }), config: CLAIM_ON });
  await connectClaimed(router, device);
  const hellos = device.count(CMD.HELLO);
  // settings.claimMic(false) 先交还、后改配置：交还那一刻配置里 claimMic 还是 true
  assert.equal(await router.claimHandleMic(false), false);
  device.owner('POINTER'); // 固件对 RELEASE 也会发 OWNER=POINTER
  assert.equal(timers.pending, 0, '自己交还的不排重接');
  setHidden(true);
  setHidden(false);
  timers.advance(5000);
  await sleep(20);
  assert.equal(router.handle.claimed, false);
  assert.equal(device.count(CMD.HELLO), hellos, '没有再发 HELLO');
  // 用户又打开开关（settings.claimMic(true) 会调 claimHandleMic(true)）
  assert.equal(await router.claimHandleMic(true), true);
  device.owner('POINTER');
  assert.equal(timers.pending, 1, '这次是被收回，排重接');
  timers.advance(RECLAIM_DELAY_MS);
  assert.equal(await waitFor(() => router.handle.claimed), true);
  await router.disconnectHandle();
});

test('DEV-2 router：断开手柄不触发重接、不报「接管失败」；配置没开接管时被收回也不接', async () => {
  const device = new FakeHidDevice();
  const { router, timers } = setupRouter({ hid: new FakeHid({ pick: device }), config: CLAIM_ON });
  await connectClaimed(router, device);
  const phases = [];
  router.onHandleState((h) => phases.push(h.phase));
  await router.disconnectHandle();
  assert.equal(timers.pending, 0);
  await sleep(20);
  assert.equal(router.handle.connected, false);
  assert.equal(router.handle.phase, 'idle');
  assert.ok(!phases.includes('error'), '没有冒出接管失败');

  const device2 = new FakeHidDevice();
  const r2 = setupRouter({ hid: new FakeHid({ pick: device2 }) }); // claimMic 关着
  const p = r2.router.connectHandle();
  await sleep(5);
  device2.status();
  await p;
  assert.equal(await r2.router.claimHandleMic(true), true); // 手动接一下
  device2.owner('POINTER');
  assert.equal(r2.timers.pending, 0, '配置没开接管：不自动接');
  r2.setHidden(true);
  r2.setHidden(false);
  await sleep(20);
  assert.equal(r2.router.handle.claimed, false);
  await r2.router.disconnectHandle();
});

// ───────────────────────── DEV-3 / F8：修饰键与组合键 ─────────────────────────

test('DEV-3 键盘：⌥ / ⌃ 自己绑成动作键能触发（keydown 本身带 altKey / ctrlKey）', () => {
  const { calls, press, release } = setupRouter({ config: { keys: { ...DEFAULT_KEYS, talk: ['AltRight'], lasso: ['ControlLeft'] } } });
  const e = press('AltRight', { altKey: true });
  assert.equal(e.defaultPrevented, true);
  release('AltRight');
  press('ControlLeft', { ctrlKey: true });
  release('ControlLeft');
  assert.deepEqual(calls, ['talkDown', 'talkUp', 'lassoDown', 'lassoUp']);
});

test('F8 键盘：双键道具发 ⌃⌥Y、绑的是 KeyY → 带着 ⌃⌥ 也认，只开始一次', () => {
  const { calls, press, release } = setupRouter({ config: { keys: { ...DEFAULT_KEYS, talk: ['KeyY'] } } });
  press('ControlLeft', { ctrlKey: true });
  press('AltLeft', { ctrlKey: true, altKey: true });
  press('KeyY', { ctrlKey: true, altKey: true });
  press('KeyY', { ctrlKey: true, altKey: true, repeat: true });
  release('KeyY', { ctrlKey: true, altKey: true });
  release('AltLeft', { ctrlKey: true });
  release('ControlLeft');
  assert.deepEqual(calls, ['talkDown', 'talkUp']);
});

test('DEV-3 键盘：带 ⌘ 的一律留给浏览器；固定键（1–5、F、T、,）带 ⌃/⌥ 也不管', () => {
  const { calls, press } = setupRouter();
  const e = press('Space', { metaKey: true });
  assert.equal(e.defaultPrevented, false);
  press('Digit1', { altKey: true });
  press('KeyF', { ctrlKey: true });
  press('Comma', { altKey: true });
  assert.deepEqual(calls, []);
});

// Node 的 EventTarget 在 removeEventListener 里不认布尔型的 capture（浏览器认），
// 这里按浏览器的规矩补上，不然 settings.js 的 removeEventListener(..., true) 在测试里摘不掉监听
class FakeWindow extends EventTarget {
  removeEventListener(type, fn, opts) {
    super.removeEventListener(type, fn, typeof opts === 'boolean' ? { capture: opts } : opts);
  }
}

// 设置里录键：拿 Settings 原型上的方法跑，window 临时换成假的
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

function fakeBinder() {
  const st = Object.create(Settings.prototype);
  st.router = { suspended: false };
  st.binding = null;
  st.bound = [];
  st.msgs = [];
  st.renders = 0;
  st.bind1 = async (a, code) => { st.bound.push([a, code]); };
  st.setMsg = (text, tone) => { st.msgs.push([text, tone]); };
  st.renderSection = () => { st.renders += 1; };
  return st;
}

test('DEV-6 录键：按 Esc 是取消录键，不把 Esc 绑走；提示写明（Esc 取消）', () => withFakeWindow((win) => {
  const st = fakeBinder();
  st.startBinding('talk');
  assert.equal(st.binding, 'talk');
  assert.equal(st.router.suspended, true);
  const e = keyEvent('keydown', 'Escape');
  win.dispatchEvent(e);
  assert.equal(e.defaultPrevented, true, 'Esc 被录键吃掉，不会再去关抽屉');
  assert.equal(st.binding, null, '录键结束');
  assert.deepEqual(st.bound, [], '没有绑任何键');
  // 录键已经结束：再按键也不会绑
  win.dispatchEvent(keyEvent('keydown', 'KeyQ'));
  assert.deepEqual(st.bound, []);
  const html = Settings.prototype.sec_keys.call({ binding: 'talk' }, { config: { keys: {} } });
  assert.match(html, /按下要绑定的键…（Esc 取消）/);
}));

test('DEV-3 / F8 录键：修饰键单独按一下绑修饰键本身；组合键记成最后那个非修饰键；⌘ 不收', () => withFakeWindow((win) => {
  const st = fakeBinder();
  // 右 Option 单独按下再松开 → AltRight
  st.startBinding('talk');
  win.dispatchEvent(keyEvent('keydown', 'AltRight', { altKey: true }));
  assert.deepEqual(st.bound, [], '先等等，可能是组合键');
  win.dispatchEvent(keyEvent('keyup', 'AltRight'));
  assert.deepEqual(st.bound, [['talk', 'AltRight']]);
  assert.equal(st.binding, null);

  // ⌃⌥Y → KeyY；之后修饰键松开不会再绑一次
  st.startBinding('talk');
  win.dispatchEvent(keyEvent('keydown', 'ControlLeft', { ctrlKey: true }));
  win.dispatchEvent(keyEvent('keydown', 'AltLeft', { ctrlKey: true, altKey: true }));
  win.dispatchEvent(keyEvent('keydown', 'KeyY', { ctrlKey: true, altKey: true }));
  win.dispatchEvent(keyEvent('keyup', 'KeyY', { ctrlKey: true, altKey: true }));
  win.dispatchEvent(keyEvent('keyup', 'AltLeft', { ctrlKey: true }));
  win.dispatchEvent(keyEvent('keyup', 'ControlLeft'));
  assert.deepEqual(st.bound, [['talk', 'AltRight'], ['talk', 'KeyY']]);

  // ⌘ 和 ⌘R：不收，提示换键，仍在录
  st.startBinding('execute');
  win.dispatchEvent(keyEvent('keydown', 'MetaLeft', { metaKey: true }));
  win.dispatchEvent(keyEvent('keydown', 'KeyR', { metaKey: true }));
  assert.equal(st.bound.length, 2);
  assert.equal(st.binding, 'execute', '还在录');
  assert.match(st.msgs.at(-1)[0], /⌘/);
  win.dispatchEvent(keyEvent('keydown', 'Escape'));
  assert.equal(st.binding, null);
}));

test('DEV-3 / F8 一致性：设置能绑上的，输入层按同样的键就能触发', () => withFakeWindow((win) => {
  const cases = [
    { name: '右 Option 单按', down: [['AltRight', { altKey: true }]], up: [['AltRight', {}]] },
    { name: '左 Control 单按', down: [['ControlLeft', { ctrlKey: true }]], up: [['ControlLeft', {}]] },
    { name: '右 Shift 单按', down: [['ShiftRight', { shiftKey: true }]], up: [['ShiftRight', {}]] },
    {
      name: '⌃⌥Y',
      down: [['ControlLeft', { ctrlKey: true }], ['AltLeft', { ctrlKey: true, altKey: true }], ['KeyY', { ctrlKey: true, altKey: true }]],
      up: [['KeyY', { ctrlKey: true, altKey: true }], ['AltLeft', { ctrlKey: true }], ['ControlLeft', {}]],
    },
    { name: '⇧F13', down: [['ShiftLeft', { shiftKey: true }], ['F13', { shiftKey: true }]], up: [['F13', { shiftKey: true }], ['ShiftLeft', {}]] },
  ];
  for (const c of cases) {
    const st = fakeBinder();
    st.startBinding('talk');
    for (const [code, extra] of c.down) win.dispatchEvent(keyEvent('keydown', code, extra));
    for (const [code, extra] of c.up) win.dispatchEvent(keyEvent('keyup', code, extra));
    assert.equal(st.bound.length, 1, c.name + '：绑上了');
    const code = st.bound[0][1];
    const { calls, press, release } = setupRouter({ config: { keys: { ...DEFAULT_KEYS, talk: [code] } } });
    for (const [k, extra] of c.down) press(k, extra);
    for (const [k, extra] of c.up) release(k, extra);
    assert.deepEqual(calls, ['talkDown', 'talkUp'], `${c.name}：绑成 ${code}，输入层能触发`);
  }
}));

// ───────────────────────── DEV-7：麦克风被拒的提示 ─────────────────────────

test('DEV-7 recorder：权限被拒的提示走菜单栏（应用窗口没有地址栏），也说系统层面怎么开', () => {
  const t = micErrorMessage({ name: 'NotAllowedError' });
  assert.doesNotMatch(t, /地址栏/);
  for (const part of ['权限', '菜单栏', 'Chrome → 设置 → 隐私和安全 → 网站设置 → 麦克风', '127.0.0.1', '刷新', '系统设置 → 隐私与安全性 → 麦克风']) {
    assert.ok(t.includes(part), '提示里要有：' + part);
  }
  assert.equal(micErrorMessage({ name: 'SecurityError' }), t);
});

// ───────────────────────── SEC-5：录屏模式不露密钥尾号 ─────────────────────────

test('SEC-5 设置：录屏模式下自检表密钥一行不显示尾号，日志里的尾号打码；平时照常显示', () => {
  assert.equal(maskKeyTail('密钥已更新（尾号 ab12），试连成功 300 ms'), '密钥已更新（尾号 ****），试连成功 300 ms');
  assert.equal(maskKeyTail('钥匙串 · 尾号 Zz9_'), '钥匙串 · 尾号 ****');
  assert.equal(maskKeyTail('密钥已更新（尾号 ），试连失败'), '密钥已更新（尾号 ），试连失败', '尾号为空时不乱改');
  assert.equal(maskKeyTail('没有尾号的句子'), '没有尾号的句子');

  const check = { results: { key: { ok: true, ms: 0, model: '', detail: '钥匙串 · 尾号 ab12' }, translate: { ok: true, ms: 800, model: 'qwen', detail: '好' } } };
  const normal = Settings.prototype.checkTable.call(null, check);
  assert.match(normal, /尾号 ab12/);
  const rec = Settings.prototype.checkTable.call(null, check, true);
  assert.doesNotMatch(rec, /ab12/);
  assert.match(rec, /录屏模式下不显示/);
  assert.match(rec, /好/, '其他行照常');

  const el = { innerHTML: '', scrollTop: 0, scrollHeight: 10 };
  const st = Object.create(Settings.prototype);
  st.body = { querySelector: () => el };
  st.logs = [{ ts: '2026-12-10T10:00:00.000Z', level: 'info', text: '密钥已更新（尾号 ab12），试连成功' }];
  st.flow = { state: { config: { ui: { recordingMode: true } } } };
  st.paintLog();
  assert.doesNotMatch(el.innerHTML, /ab12/);
  assert.match(el.innerHTML, /尾号 \*\*\*\*/);
  st.flow.state.config.ui.recordingMode = false;
  st.paintLog();
  assert.match(el.innerHTML, /尾号 ab12/);
});

test('SEC-5 设置：尾号里带 . + = / 等可见 ASCII 也整段打码，只吞 4 个字符，不误吞后面的全角文案', () => {
  // 服务端 validateKey 接受任何可见 ASCII，last4 取原文最后 4 个字符
  for (const tail of ['ab.c', 'a+b=', 'x/y=', '!~#%']) {
    assert.equal(maskKeyTail(`密钥已更新（尾号 ${tail}），试连成功 300 ms`), '密钥已更新（尾号 ****），试连成功 300 ms', tail);
    assert.equal(maskKeyTail(`钥匙串 · 尾号 ${tail}`), '钥匙串 · 尾号 ****', tail);
  }
  assert.equal(maskKeyTail('尾号 abcd,后面'), '尾号 ****,后面', '最多吞 4 个字符');
});

test('SEC-5 欢迎页：录屏模式下没有密钥时也不列出环境变量 / .env 里那把密钥的尾号；平时照常列出', () => {
  const prevDoc = globalThis.document;
  globalThis.document = { body: { classList: { toggle() {} } } };
  try {
    const st = Object.create(Settings.prototype);
    st.welcome = { hidden: true, innerHTML: '' };
    st.sources = [{ id: 'env', label: '环境变量 DASHSCOPE_API_KEY', last4: 'q.9=' }];
    st.sourcesErr = '';
    st.busy = '';
    st.welcomeMsg = null;
    st.wsig = '';
    const state = (recordingMode) => ({ welcome: true, boot: 'ready', keys: { dashscope: { has: false } }, check: null, config: { ui: { recordingMode } } });

    st.renderWelcome(state(false));
    assert.equal(st.welcome.hidden, false);
    assert.match(st.welcome.innerHTML, /尾号 q\.9=/, '平时照常列出来源和尾号');

    st.renderWelcome(state(true));
    assert.doesNotMatch(st.welcome.innerHTML, /q\.9=/, '切到录屏模式要重画，且不露尾号');
    assert.match(st.welcome.innerHTML, /录屏模式下不列出密钥来源/);
    assert.match(st.welcome.innerHTML, /data-act="paste"/, '粘贴框照样在');
  } finally {
    globalThis.document = prevDoc;
  }
});

test('SEC-5 输入层：录屏模式下 , 照样能打开设置（这是关掉录屏模式的唯一入口）', () => {
  const { calls, press } = setupRouter({ config: { ui: { recordingMode: true } } });
  press('Comma');
  assert.deepEqual(calls, ['openSettings']);
});

// ───────────────────────── SEC-6：粘贴密钥不走密码表单 ─────────────────────────

test('SEC-6 设置：粘贴框不是 <form> + type=password，而是文本框 + 圆点遮挡；保存按钮不提交表单', () => {
  const st = Object.create(Settings.prototype);
  st.sources = [];
  st.sourcesErr = '';
  st.busy = '';
  for (const where of ['drawer', 'welcome']) {
    const html = st.importBlock(false, where);
    assert.doesNotMatch(html, /<form/);
    assert.doesNotMatch(html, /type="password"/);
    assert.match(html, /<input type="text" name="key"[^>]*autocomplete="off"/);
    assert.match(html, /spellcheck="false"/);
    assert.match(html, /-webkit-text-security:\s*disc/);
    assert.match(html, /<button type="button" class="btn" data-act="paste"/);
  }
  assert.match(st.importBlock(false, 'welcome'), /border-radius:\.7rem/, '欢迎页补上原来 password 框的样式');
});

function fakePasteBox(value) {
  const input = { value, closest: (sel) => (sel === 'input[name="key"]' ? input : sel === '.paste' ? box : null) };
  const box = { querySelector: (sel) => (sel === 'input[name="key"]' ? input : null) };
  return { input, box };
}

test('SEC-6 设置：在框里按回车 / 点保存都会提交；输入法拼字的回车、正在保存时不提交', async () => {
  const saved = [];
  const st = Object.create(Settings.prototype);
  st.busy = '';
  st.flow = { saveKey: async (k) => { saved.push(k); return { ok: true, ms: 5 }; } };
  st.report = () => {};
  st.renderAll = () => {};
  st.afterKeySaved = () => {};
  const { input, box } = fakePasteBox('  sk-test-not-a-real-key  ');
  const enter = (extra = {}) => ({ key: 'Enter', isComposing: false, keyCode: 13, target: input, prevented: false, preventDefault() { this.prevented = true; }, ...extra });

  st.onPasteKey(enter({ isComposing: true, keyCode: 229 }), 'drawer');
  st.onPasteKey({ ...enter(), key: 'a' }, 'drawer');
  assert.deepEqual(saved, []);
  st.busy = 'import';
  st.onPasteKey(enter(), 'drawer');
  assert.deepEqual(saved, [], '正在导入时不重复提交');
  st.busy = '';
  const e = enter();
  st.onPasteKey(e, 'welcome');
  await sleep(0);
  assert.equal(e.prevented, true);
  assert.deepEqual(saved, ['sk-test-not-a-real-key']);
  assert.equal(input.value, '', '提交后马上清空框');

  // 点「保存」
  input.value = 'sk-another-test';
  const btn = { dataset: { act: 'paste' }, closest: (sel) => (sel === '.paste' ? box : null) };
  const click = { target: { closest: (sel) => (sel === '[data-act]' ? btn : null) } };
  await st.onClick(click, 'drawer');
  assert.deepEqual(saved, ['sk-test-not-a-real-key', 'sk-another-test']);
});

// ───────────────────────── F7：手柄 L 短按时的光标抖动不算「圈太小」 ─────────────────────────

function recordingContext() {
  const log = [];
  const ctx = new Proxy({ filter: 'none' }, {
    get(t, k) { if (k in t) return t[k]; return (...args) => { log.push([k, ...args]); }; },
    set(t, k, v) { log.push(['set', k, v]); t[k] = v; return true; },
  });
  return { ctx, log };
}

function fakeCanvas({ width = 400, height = 300 } = {}) {
  const { ctx, log } = recordingContext();
  const listeners = {};
  return {
    style: {}, width: 0, height: 0, clientWidth: width, clientHeight: height, ownerDocument: null, log,
    getContext: () => ctx,
    addEventListener(type, fn) { listeners[type] = fn; },
    removeEventListener(type) { delete listeners[type]; },
    getBoundingClientRect: () => ({ left: 0, top: 0, width, height }),
    setPointerCapture() {},
    releasePointerCapture() {},
    fire(type, e) { listeners[type]?.({ button: 0, pointerId: 1, preventDefault() {}, ...e }); },
  };
}

// 图片占 canvas 的 (50,0)–(350,300)，即 300×300：3% ≈ 9 px
const IMAGE_RECT = { left: 50, top: 0, width: 300, height: 300 };

function setupLasso() {
  const events = [];
  const canvas = fakeCanvas();
  const lasso = new Lasso(canvas, {
    onChange: (v) => events.push(['change', v ? 'shape' : null]),
    onBegin: () => events.push(['begin']),
    onEnd: (ok) => events.push(['end', ok]),
  });
  lasso.setImageRect(IMAGE_RECT);
  return { canvas, lasso, events };
}

function drawCircle(lasso, cx = 0.5, cy = 0.5, r = 0.2, n = 40) {
  for (let i = 0; i < n; i += 1) {
    const a = (i / n) * Math.PI * 2;
    const x = cx + r * Math.cos(a);
    const y = cy + r * Math.sin(a);
    if (i === 0) lasso.begin(x, y); else lasso.extend(x, y);
  }
  return lasso.end();
}

test('F7 lasso：短按时光标抖几个像素（没超过外框 3%）→ 不报 onBegin / onEnd，旧圈保留、显示不闪', () => {
  const { lasso, canvas, events } = setupLasso();
  drawCircle(lasso);
  const before = lasso.toJSON();
  events.length = 0;
  canvas.fire('pointerdown', { clientX: 200, clientY: 150 });
  canvas.fire('pointermove', { clientX: 204, clientY: 151 });  // 4 px
  canvas.fire('pointermove', { clientX: 207, clientY: 147 });  // 外框 7×4 px
  canvas.log.length = 0;
  canvas.fire('pointermove', { clientX: 203, clientY: 144 });  // 外框 7×7 px，第 4 个点
  assert.equal(lasso.drawing, true);
  assert.equal(lasso.stroke.length, 4, '抖出了 4 个点，但外框只有 7×7 px（约 2.3%）');
  assert.ok(canvas.log.some((x) => x[0] === 'set' && x[1] === 'fillStyle' && x[2] === 'rgba(242,179,61,0.10)'), '抖动期间旧圈照常画着');
  canvas.fire('pointerup', {});
  assert.deepEqual(events, [], '不弹「圈太小了」');
  assert.deepEqual(lasso.toJSON(), before, '旧圈原样保留');
  assert.equal(lasso.drawing, false);

  // 没有旧圈时也一样：不报任何事
  lasso.clear();
  events.length = 0;
  canvas.fire('pointerdown', { clientX: 200, clientY: 150 });
  canvas.fire('pointermove', { clientX: 206, clientY: 150 });
  canvas.fire('pointerup', {});
  assert.deepEqual(events, []);
});

test('F7 lasso：真拖出一段（外框超过 3%）但圈太小 → 照常报 begin + end(false)，给「圈太小了」的反馈', () => {
  const { lasso, canvas, events } = setupLasso();
  canvas.fire('pointerdown', { clientX: 200, clientY: 150 });
  canvas.fire('pointermove', { clientX: 205, clientY: 150 });
  assert.deepEqual(events, []);
  canvas.fire('pointermove', { clientX: 212, clientY: 152 }); // 12 px = 4%
  assert.deepEqual(events, [['begin']]);
  canvas.fire('pointerup', {});
  assert.deepEqual(events, [['begin'], ['end', false]]);
});

test('F7 lasso：按住圈选键跟着指针走（手柄 L 长按）时的小抖动也不算', () => {
  const { lasso, events } = setupLasso();
  lasso.onWindowPointerMove({ clientX: 200, clientY: 150 });
  assert.equal(lasso.followPointer(true), true);
  lasso.onWindowPointerMove({ clientX: 204, clientY: 152 });
  lasso.onWindowPointerMove({ clientX: 201, clientY: 155 });
  assert.equal(lasso.followPointer(false), false);
  assert.deepEqual(events, []);
});

test('F7 lasso：门槛 3% 不会吞掉任何有效圈（有效圈外框长边至少 √0.3% ≈ 5.5%）', () => {
  assert.ok(BEGIN_MIN_EXTENT < Math.sqrt(MIN_AREA));
  const { lasso, events } = setupLasso();
  // 面积刚过 0.3% 的小圆：半径 0.035（面积约 0.38%，外框长边 7%）
  assert.equal(drawCircle(lasso, 0.5, 0.5, 0.035, 40), true);
  assert.deepEqual(events.map((e) => e[0]), ['begin', 'change', 'end']);
});
