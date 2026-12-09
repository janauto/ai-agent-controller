// 输入映射单测：键位匹配、按住计数、手柄 L 长短按（450 ms）、键盘 / 手柄 / 游戏手柄 → 动作。
// Node 下跑：键盘事件用 EventTarget 模拟，手柄用假的 WebHID 设备，计时器用手动拨的假时钟。
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  InputRouter, HoldTracker, createTapOrHold, matchKeyAction, resolveKeyboard, handleAction,
  keyDisplayName, isEditableTarget, DEFAULT_KEYS, LONG_PRESS_MS, ACTION_LABELS,
} from '../public/js/input.js';
import { encodeDeviceFrame, EVT, KEY_BITS } from '../public/js/aikey-frames.js';
import { AIKEY_FILTER } from '../public/js/controller.js';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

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

// 记录 flow 动作调用
function recorderActions() {
  const calls = [];
  const names = ['talkDown', 'talkUp', 'execute', 'cancel', 'lassoDown', 'lassoUp', 'cycle', 'compareDown', 'compareUp',
    'setStage', 'toggleFullscreen', 'toggleCues', 'openSettings'];
  const actions = {};
  for (const n of names) actions[n] = (...args) => { calls.push(args.length ? `${n}(${args.join(',')})` : n); };
  return { calls, actions };
}

function keyEvent(type, code, { repeat = false, target, ...extra } = {}) {
  const e = new Event(type, { cancelable: true });
  Object.assign(e, { code, repeat, metaKey: false, ctrlKey: false, altKey: false, isComposing: false, ...extra });
  if (target) Object.defineProperty(e, 'target', { value: target });
  return e;
}

function setup({ config = {}, hid = null, getGamepads, timers = fakeTimers() } = {}) {
  const { calls, actions } = recorderActions();
  const keys = [];
  let cfg = { keys: { ...DEFAULT_KEYS }, handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: false }, ...config };
  const router = new InputRouter({
    getConfig: () => cfg,
    actions,
    onKey: (k) => keys.push(k),
    hid,
    timers,
    getGamepads: getGamepads || (() => []),
    requestFrame: () => null,
  });
  const win = new EventTarget();
  router.attach(win);
  const press = (code, opts) => { const e = keyEvent('keydown', code, opts); win.dispatchEvent(e); return e; };
  const release = (code, opts) => { const e = keyEvent('keyup', code, opts); win.dispatchEvent(e); return e; };
  return { router, win, calls, keys, timers, press, release, setConfig: (c) => { cfg = { ...cfg, ...c }; } };
}

// ───────────────────────── 纯函数 ─────────────────────────

test('input：键位匹配与固定键', () => {
  assert.equal(matchKeyAction('Space', DEFAULT_KEYS), 'talk');
  assert.equal(matchKeyAction('KeyV'), 'talk');
  assert.equal(matchKeyAction('NumpadEnter'), 'execute');
  assert.equal(matchKeyAction('Escape'), 'cancel');
  assert.equal(matchKeyAction('KeyL'), 'lasso');
  assert.equal(matchKeyAction('KeyR'), 'cycle');
  assert.equal(matchKeyAction('KeyC'), 'compare');
  assert.equal(matchKeyAction('KeyZ'), null);
  assert.equal(matchKeyAction('KeyQ', { talk: ['KeyQ'] }), 'talk');
  assert.equal(matchKeyAction('Space', { talk: ['KeyQ'] }), null, '改绑后旧键失效');
  assert.equal(matchKeyAction('KeyQ', { talk: 'KeyQ' }), 'talk', '单个字符串也认');
  assert.deepEqual(resolveKeyboard('Space'), { kind: 'action', action: 'talk', hold: true, label: '输入键' });
  assert.deepEqual(resolveKeyboard('Enter'), { kind: 'action', action: 'execute', hold: false, label: '执行键' });
  assert.deepEqual(resolveKeyboard('Digit4'), { kind: 'fixed', name: 'stage', stage: 4, label: '第 4 档' });
  assert.equal(resolveKeyboard('KeyF').name, 'fullscreen');
  assert.equal(resolveKeyboard('KeyT').name, 'cues');
  assert.equal(resolveKeyboard('Comma').name, 'settings');
  assert.equal(resolveKeyboard('KeyF', { talk: ['KeyF'] }).action, 'talk', 'config 绑了固定键时以 config 为准');
  assert.equal(resolveKeyboard('KeyZ'), null);
});

test('input：键名、可编辑元素、手柄映射', () => {
  assert.equal(keyDisplayName('Space'), '空格');
  assert.equal(keyDisplayName('KeyV'), 'V');
  assert.equal(keyDisplayName('Digit3'), '3');
  assert.equal(keyDisplayName('Enter'), '回车');
  assert.equal(keyDisplayName('F5'), 'F5');
  assert.equal(isEditableTarget({ tagName: 'INPUT' }), true);
  assert.equal(isEditableTarget({ tagName: 'textarea' }), true);
  assert.equal(isEditableTarget({ tagName: 'SELECT' }), true);
  assert.equal(isEditableTarget({ tagName: 'DIV', isContentEditable: true }), true);
  assert.equal(isEditableTarget({ tagName: 'BUTTON' }), false);
  assert.equal(isEditableTarget(null), false);
  assert.equal(handleAction('L', {}), 'execute-or-lasso');
  assert.equal(handleAction('v', { V: 'compare' }), 'compare');
  assert.equal(handleAction('S', { S: 'none' }), null);
  assert.equal(handleAction('S', { S: 'rm -rf' }), null);
  assert.equal(handleAction('X', {}), null);
});

test('input：HoldTracker 多个来源按住同一个动作只开始一次、最后一个松开才结束', () => {
  const t = new HoldTracker();
  assert.equal(t.press('talk', 'kb:Space'), true);
  assert.equal(t.press('talk', 'hid:V'), false);
  assert.equal(t.press('talk', 'hid:V'), false, '同一个来源重复按不算');
  assert.equal(t.release('talk', 'kb:Space'), false);
  assert.equal(t.isHeld('talk'), true);
  assert.equal(t.release('talk', 'hid:V'), true);
  assert.equal(t.release('talk', 'hid:V'), false, '没按着的松开不算');
  t.press('talk', 'kb:Space');
  t.press('lasso', 'hid-hold:L');
  t.press('compare', 'kb:KeyC');
  t.press('compare', 'hid:V');
  assert.deepEqual(t.releaseWhere((h) => h.startsWith('hid')).sort(), ['lasso']);
  assert.deepEqual(t.releaseWhere(() => true).sort(), ['compare', 'talk']);
});

test('input：长短按判定——450 ms 内松开＝执行，按满＝圈选，reset 收尾', () => {
  const timers = fakeTimers();
  const log = [];
  const m = createTapOrHold({ timers, onTap: () => log.push('tap'), onHoldStart: () => log.push('holdStart'), onHoldEnd: () => log.push('holdEnd') });
  assert.equal(LONG_PRESS_MS, 450);
  m.down();
  timers.advance(449);
  assert.equal(m.state, 'pressed');
  assert.equal(m.up(), 'tap');
  assert.equal(timers.pending, 0, '短按后计时器清掉');
  m.down();
  timers.advance(450);
  assert.equal(m.state, 'holding');
  m.down(); // 按着时重复 down 不重置
  assert.equal(m.up(), 'hold');
  assert.equal(m.up(), null, '多余的 up 不做事');
  m.down();
  m.reset();
  timers.advance(1000);
  m.down();
  timers.advance(500);
  m.reset();
  assert.deepEqual(log, ['tap', 'holdStart', 'holdEnd', 'holdStart', 'holdEnd']);
});

// ───────────────────────── 键盘 ─────────────────────────

test('键盘：按住型——两个说话键一起按只开始一次，忽略自动重复，空格不滚页面', () => {
  const { calls, press, release, keys } = setup();
  const e = press('Space');
  assert.equal(e.defaultPrevented, true);
  press('Space', { repeat: true });
  press('KeyV');
  release('Space');
  assert.deepEqual(calls, ['talkDown']);
  release('KeyV');
  assert.deepEqual(calls, ['talkDown', 'talkUp']);
  assert.deepEqual(keys[0], { source: 'keyboard', key: '空格', label: '输入键', down: true });
  assert.deepEqual(keys.at(-1), { source: 'keyboard', key: 'V', label: '输入键', down: false });
});

test('键盘：执行 / 取消 / 切换 / 圈选 / 对比 / 固定键', () => {
  const { calls, press, release } = setup();
  for (const code of ['Enter', 'NumpadEnter', 'Escape', 'KeyR']) { press(code); release(code); }
  press('KeyL'); release('KeyL');
  press('KeyC'); release('KeyC');
  for (const code of ['Digit1', 'Digit5', 'KeyF', 'KeyT', 'Comma']) { press(code); release(code); }
  press('Digit9');
  assert.deepEqual(calls, ['execute', 'execute', 'cancel', 'cycle', 'lassoDown', 'lassoUp', 'compareDown', 'compareUp',
    'setStage(1)', 'setStage(5)', 'toggleFullscreen', 'toggleCues', 'openSettings']);
});

test('键盘：执行键自动重复不连发；带 ⌘/Ctrl/Option 的组合键留给浏览器', () => {
  const { calls, press } = setup();
  press('Enter');
  press('Enter', { repeat: true });
  const e = press('KeyR', { metaKey: true });
  press('KeyZ', { ctrlKey: true }); // 没绑的键带 ⌃ 照旧不管（绑了的动作键带 ⌃/⌥ 也认，见 fix-devices.test.mjs）
  assert.equal(e.defaultPrevented, false);
  assert.deepEqual(calls, ['execute']);
});

test('键盘：焦点在输入框里只认 Escape（并让输入框失焦）', () => {
  const { calls, press, release } = setup();
  let blurred = 0;
  const input = { tagName: 'INPUT', blur: () => { blurred += 1; } };
  const e = press('Space', { target: input });
  assert.equal(e.defaultPrevented, false, '空格照常打字');
  press('Enter', { target: input });
  press('Digit2', { target: input });
  release('Space', { target: input });
  assert.deepEqual(calls, []);
  const esc = press('Escape', { target: input });
  assert.equal(esc.defaultPrevented, true);
  assert.equal(blurred, 1);
  assert.deepEqual(calls, ['cancel']);
  const editor = { tagName: 'DIV', isContentEditable: true, blur() {} };
  press('KeyV', { target: editor });
  assert.deepEqual(calls, ['cancel']);
});

test('键盘：窗口失焦时自动松开所有按住型动作，之后的 keyup 不重复触发', () => {
  const { calls, press, release, win } = setup();
  press('Space');
  press('KeyL');
  win.dispatchEvent(new Event('blur'));
  assert.deepEqual(calls.slice().sort(), ['lassoDown', 'lassoUp', 'talkDown', 'talkUp']);
  release('Space');
  release('KeyL');
  assert.equal(calls.length, 4);
  press('Space');
  assert.equal(calls.at(-1), 'talkDown', '回来后可以再按');
});

test('键盘：改键位立即生效；按住途中改键位，松开仍收尾原来的动作', () => {
  const { calls, press, release, setConfig } = setup();
  press('Space');
  setConfig({ keys: { ...DEFAULT_KEYS, talk: ['KeyQ'] } });
  release('Space');
  assert.deepEqual(calls, ['talkDown', 'talkUp']);
  press('Space');
  press('KeyQ');
  release('KeyQ');
  assert.deepEqual(calls, ['talkDown', 'talkUp', 'talkDown', 'talkUp']);
});

test('键盘：suspended / 已被别处 preventDefault / data-keys="ignore" 时不触发', () => {
  const { router, calls, press, release, win } = setup();
  router.suspended = true;
  press('Enter');
  router.suspended = false;
  const pre = keyEvent('keydown', 'Enter');
  pre.preventDefault();
  win.dispatchEvent(pre);
  press('Enter', { target: { tagName: 'BUTTON', closest: (sel) => (sel === '[data-keys="ignore"]' ? {} : null) } });
  assert.deepEqual(calls, []);
  // 按下后被挂起，松开照常收尾
  press('Space');
  router.suspended = true;
  release('Space');
  assert.deepEqual(calls, ['talkDown', 'talkUp']);
});

test('键盘：detach 后不再响应，并松开按着的键', () => {
  const { router, calls, press } = setup();
  press('Space');
  router.detach();
  assert.deepEqual(calls, ['talkDown', 'talkUp']);
  press('Enter');
  assert.deepEqual(calls, ['talkDown', 'talkUp']);
});

// ───────────────────────── 手柄（模拟按键） ─────────────────────────

test('手柄：L 短按＝执行，长按 450 ms＝圈选，键帽标签', () => {
  const { router, calls, keys, timers } = setup();
  router.simulateHandleKey('L', true);
  timers.advance(200);
  router.simulateHandleKey('L', false);
  assert.deepEqual(calls, ['execute']);
  router.simulateHandleKey('L', true);
  timers.advance(450);
  assert.deepEqual(calls, ['execute', 'lassoDown']);
  router.simulateHandleKey('L', false);
  assert.deepEqual(calls, ['execute', 'lassoDown', 'lassoUp']);
  assert.deepEqual(keys.map((k) => `${k.source}:${k.key}:${k.label}:${k.down ? '按' : '松'}`), [
    'handle:L:执行键:按', 'handle:L:执行键:松',
    'handle:L:执行键:按', 'handle:L:L 长按·圈选:按', 'handle:L:L 长按·圈选:松',
  ]);
});

test('手柄：V/R/S 按 config.handle 映射；V 与键盘空格一起按只开始一次', () => {
  const { router, calls, press, release, setConfig } = setup();
  router.simulateHandleKey('V', true);
  press('Space');
  router.simulateHandleKey('V', false);
  release('Space');
  router.simulateHandleKey('R', true);
  router.simulateHandleKey('R', false);
  router.simulateHandleKey('S', true);
  router.simulateHandleKey('S', false);
  assert.deepEqual(calls, ['talkDown', 'talkUp', 'cycle', 'cancel']);
  setConfig({ handle: { V: 'compare', L: 'execute', R: 'none', S: 'lasso' } });
  router.simulateHandleKey('V', true);
  router.simulateHandleKey('V', false);
  router.simulateHandleKey('L', true);
  router.simulateHandleKey('R', true);
  router.simulateHandleKey('S', true);
  router.simulateHandleKey('S', false);
  assert.deepEqual(calls.slice(4), ['compareDown', 'compareUp', 'execute', 'lassoDown', 'lassoUp']);
});

test('手柄：长按圈选途中窗口失焦 → 补一个 lassoUp；短按途中失焦 → 不执行', () => {
  const { router, calls, timers, win } = setup();
  router.simulateHandleKey('L', true);
  timers.advance(500);
  win.dispatchEvent(new Event('blur'));
  router.simulateHandleKey('L', false);
  assert.deepEqual(calls, ['lassoDown', 'lassoUp']);
  router.simulateHandleKey('L', true);
  timers.advance(100);
  win.dispatchEvent(new Event('blur'));
  timers.advance(1000);
  router.simulateHandleKey('L', false);
  assert.deepEqual(calls, ['lassoDown', 'lassoUp']);
});

// ───────────────────────── 手柄（假 WebHID） ─────────────────────────

class FakeHidDevice extends EventTarget {
  constructor() {
    super();
    this.vendorId = AIKEY_FILTER.vendorId;
    this.productId = AIKEY_FILTER.productId;
    this.productName = 'AI KEY 测试手柄';
    this.collections = [{ usagePage: 0xff00, usage: 1 }];
    this.opened = false;
    this.sent = [];
  }
  async open() { this.opened = true; }
  async close() { this.opened = false; }
  async sendReport(id, bytes) {
    const seq = bytes[8] | (bytes[9] << 8) | (bytes[10] << 16) | (bytes[11] << 24);
    this.sent.push(bytes[1]);
    setTimeout(() => this.emit({ type: EVT.ACK, commandSequence: seq, value: 0 }), 1);
  }
  emit(fields) {
    const bytes = encodeDeviceFrame({ session: 5, ...fields });
    const ev = new Event('inputreport');
    ev.reportId = 2;
    ev.data = new DataView(bytes.buffer);
    this.dispatchEvent(ev);
  }
  buttons(mask) { this.emit({ type: EVT.STATUS, buttons: mask }); }
}

class FakeHid extends EventTarget {
  constructor({ pick = null, authorized = [] } = {}) { super(); this.pick = pick; this.authorized = authorized; this.requests = 0; }
  async requestDevice() { this.requests += 1; return this.pick ? [this.pick] : []; }
  async getDevices() { return this.authorized; }
  unplug(device) { const ev = new Event('disconnect'); ev.device = device; this.dispatchEvent(ev); }
}

test('WebHID：连接后 V/L 真按键帧驱动动作，拔掉时松开按着的键并通知状态', async () => {
  const device = new FakeHidDevice();
  const hid = new FakeHid({ pick: device });
  const timers = fakeTimers();
  const { router, calls } = setup({ hid, timers });
  const states = [];
  router.onHandleState((s) => states.push(s.phase));
  assert.deepEqual(router.handle, { supported: true, connected: false, claimed: false, name: '', phase: 'idle', text: router.handle.text });
  assert.equal(await router.connectHandle(), true);
  assert.equal(hid.requests, 1);
  assert.equal(router.handle.connected, true);
  assert.equal(router.handle.name, 'AI KEY 测试手柄');
  device.buttons(KEY_BITS.V);
  device.buttons(0);
  device.buttons(KEY_BITS.L);
  timers.advance(100);
  device.buttons(0);
  assert.deepEqual(calls, ['talkDown', 'talkUp', 'execute']);
  device.buttons(KEY_BITS.V);
  hid.unplug(device);
  assert.deepEqual(calls, ['talkDown', 'talkUp', 'execute', 'talkDown', 'talkUp']);
  assert.equal(router.handle.connected, false);
  assert.deepEqual(states, ['connecting', 'listening', 'lost']);
});

test('WebHID：授权过的手柄 attach 时自动重连，不弹选择框；claimMic 开着就自动接管', async () => {
  const device = new FakeHidDevice();
  const hid = new FakeHid({ authorized: [device] });
  const { router } = setup({ hid, config: { handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: true } } });
  // attach 里已经发起了自动重连；接管要等第一帧拿到会话号
  await sleep(5);
  device.buttons(0);
  for (let i = 0; i < 50 && !router.handle.claimed; i += 1) await sleep(10);
  assert.equal(hid.requests, 0, '不弹选择框');
  assert.equal(router.handle.connected, true);
  assert.equal(router.handle.claimed, true);
  assert.equal(router.handle.phase, 'host');
  assert.equal(await router.handleRecord(true), true);
  assert.equal(device.sent.at(-1), 5, '发了 RECORD');
  assert.equal(await router.claimHandleMic(false), false);
  assert.equal(await router.handleRecord(true), false, '交还后不再发 RECORD');
  await router.disconnectHandle();
  assert.equal(router.handle.connected, false);
  assert.equal(device.opened, false);
});

test('WebHID：选择框点取消返回 false；没有 WebHID 时说清楚', async () => {
  const { router } = setup({ hid: new FakeHid() });
  assert.equal(await router.connectHandle(), false);
  assert.equal(router.handle.connected, false);
  const none = setup({ hid: null });
  assert.equal(none.router.handle.supported, false);
  assert.equal(none.router.handle.phase, 'unsupported');
  await assert.rejects(none.router.connectHandle(), /WebHID/);
  await assert.rejects(none.router.claimHandleMic(true), /还没连上/);
  assert.equal(await none.router.claimHandleMic(false), false);
  assert.equal(await none.router.handleRecord(true), false);
});

// ───────────────────────── 标准游戏手柄 ─────────────────────────

test('游戏手柄：A 按住说话、B 取消、X 按住圈选、Y 执行、RB 切换；拔掉时收尾', () => {
  const pad = { index: 0, connected: true, buttons: Array.from({ length: 16 }, () => ({ pressed: false, value: 0 })) };
  const { router, calls, keys, win } = setup({ getGamepads: () => [pad, null] });
  const set = (i, on) => { pad.buttons[i] = { pressed: on, value: on ? 1 : 0 }; router.pollGamepads(); };
  set(0, true);
  router.pollGamepads(); // 持续按着不重复
  set(0, false);
  set(1, true); set(1, false);
  set(2, true); set(2, false);
  set(3, true); set(3, false);
  set(5, true); set(5, false);
  assert.deepEqual(calls, ['talkDown', 'talkUp', 'cancel', 'lassoDown', 'lassoUp', 'execute', 'cycle']);
  assert.deepEqual(keys[0], { source: 'gamepad', key: 'A', label: ACTION_LABELS.talk, down: true });
  set(0, true);
  const gone = new Event('gamepaddisconnected');
  gone.gamepad = { index: 0 };
  win.dispatchEvent(gone);
  assert.equal(calls.at(-1), 'talkUp');
  assert.equal(router.pollGamepads(), true);
});
