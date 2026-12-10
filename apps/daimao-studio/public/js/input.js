// 输入映射：键盘 / 手柄（WebHID）/ 标准游戏手柄（Gamepad API）→ 同一组动作（flow.js 提供）。
// 规则见 DESIGN.md §4.6：
//   - 键盘按 config.keys 的 KeyboardEvent.code 匹配；焦点在输入框里只认 Escape；
//     焦点在下拉框（<select>）上：方向键、Tab 等下拉框自己要用的键放过，命中动作键 / 固定键就先失焦再照常处理；
//     talk / lasso / compare 是按住型（按下开始、松开结束，忽略自动重复）；窗口失焦时自动松开，避免卡住。
//   - Digit1–5 切档、KeyF 全屏、KeyT 提词、Comma 设置，是写死的附加键（config.keys 里绑了同一个键时以 config 为准）。
//   - 手柄 V/L/R/S 按 config.handle 映射；execute-or-lasso：按下 450 ms 内松开＝执行，按满 450 ms＝开始圈选，松开收圈。
//     手柄正当鼠标用（没接管）而页面在后台 / 没焦点时，按下不算数（那是在别的应用里点鼠标），只有「取消」例外。
//   - 有手柄键按着时不发 CLAIM（固件会把按着的键屏蔽掉，主机收到假的松开），记成「待接管」，手柄键全松开后再补发。
//   - 标准游戏手柄备用：A＝说话（按住）、B＝取消、X＝圈选（按住）、Y＝执行、RB＝切目标。
// 纯逻辑（键位匹配、按住计数、长短按判定）单独导出，Node 下可测。
import { ControllerSession, isAikeyDevice } from './controller.js';
import { KEY_BITS } from './aikey-frames.js';

const HANDLE_KEY_MASK = Object.values(KEY_BITS).reduce((m, b) => m | b, 0); // V/L/R/S 四个键位

export const DEFAULT_KEYS = {
  talk: ['Space', 'KeyV'], execute: ['Enter', 'NumpadEnter'], cancel: ['Escape', 'KeyS'],
  lasso: ['KeyL'], cycle: ['KeyR'], compare: ['KeyC'],
};
export const DEFAULT_HANDLE = { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: false };
export const ACTION_NAMES = ['talk', 'execute', 'cancel', 'lasso', 'cycle', 'compare'];
export const HANDLE_ACTIONS = [...ACTION_NAMES, 'execute-or-lasso'];
export const HOLD_ACTIONS = new Set(['talk', 'lasso', 'compare']);
export const LONG_PRESS_MS = 450;

// HUD 键帽上的字
export const ACTION_LABELS = {
  talk: '输入键', execute: '执行键', cancel: '取消', lasso: '圈选', cycle: '切换', compare: '对比原图',
  'execute-or-lasso': '执行键',
};

export const FIXED_KEYS = {
  Digit1: { name: 'stage', stage: 1, label: '第 1 档' },
  Digit2: { name: 'stage', stage: 2, label: '第 2 档' },
  Digit3: { name: 'stage', stage: 3, label: '第 3 档' },
  Digit4: { name: 'stage', stage: 4, label: '第 4 档' },
  Digit5: { name: 'stage', stage: 5, label: '第 5 档' },
  KeyF: { name: 'fullscreen', label: '全屏' },
  KeyT: { name: 'cues', label: '提词' },
  Comma: { name: 'settings', label: '设置' },
};

// 标准映射（mapping === 'standard'）下的按钮序号
export const GAMEPAD_BUTTONS = [
  { index: 0, key: 'A', action: 'talk' },
  { index: 1, key: 'B', action: 'cancel' },
  { index: 2, key: 'X', action: 'lasso' },
  { index: 3, key: 'Y', action: 'execute' },
  { index: 5, key: 'RB', action: 'cycle' },
];

const KEY_NAMES = {
  Space: '空格', Enter: '回车', NumpadEnter: '小键盘回车', Escape: 'Esc', Tab: 'Tab', Backspace: '退格',
  Comma: ',', Period: '.', Slash: '/', Semicolon: ';', Quote: "'", BracketLeft: '[', BracketRight: ']',
  Backslash: '\\', Minus: '-', Equal: '=', Backquote: '`',
  ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→',
  ShiftLeft: '左 Shift', ShiftRight: '右 Shift', ControlLeft: '左 Control', ControlRight: '右 Control',
  AltLeft: '左 Option', AltRight: '右 Option', MetaLeft: '左 ⌘', MetaRight: '右 ⌘', CapsLock: '大写锁定',
};

// KeyboardEvent.code → 给人看的键名（设置里显示绑定、HUD 键帽都用它）
export function keyDisplayName(code) {
  const c = String(code || '');
  if (/^Key[A-Z]$/.test(c)) return c.slice(3);
  if (/^Digit\d$/.test(c)) return c.slice(5);
  if (/^Numpad\d$/.test(c)) return '小键盘 ' + c.slice(6);
  return KEY_NAMES[c] || c;
}

// 焦点在可编辑元素里：input / textarea / select / contenteditable
export function isEditableTarget(el) {
  if (!el || typeof el !== 'object') return false;
  if (el.isContentEditable) return true;
  const tag = String(el.tagName || '').toUpperCase();
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
}

const asList = (v) => (Array.isArray(v) ? v : typeof v === 'string' && v ? [v] : []);

// code → 动作名（talk / execute / ...），没绑就是 null
export function matchKeyAction(code, keys) {
  if (!code) return null;
  const merged = { ...DEFAULT_KEYS, ...(keys || {}) };
  for (const name of ACTION_NAMES) {
    if (asList(merged[name]).includes(code)) return name;
  }
  return null;
}

// 一个键按下去要做什么：{kind:'action', action, hold, label} / {kind:'fixed', name, stage?, label} / null
export function resolveKeyboard(code, keys) {
  const action = matchKeyAction(code, keys);
  if (action) return { kind: 'action', action, hold: HOLD_ACTIONS.has(action), label: ACTION_LABELS[action] };
  const fixed = FIXED_KEYS[code];
  return fixed ? { kind: 'fixed', ...fixed } : null;
}

// 手柄某个键（V/L/R/S）绑的动作；没绑或绑了不认识的就是 null
export function handleAction(key, handleConfig) {
  const merged = { ...DEFAULT_HANDLE, ...(handleConfig || {}) };
  const v = merged[String(key || '').toUpperCase()];
  return HANDLE_ACTIONS.includes(v) ? v : null;
}

// 按住型动作的「谁按着」计数：键盘 Space 和 V、手柄 V、游戏手柄 A 都能按住说话，
// 第一个按下才算开始，最后一个松开才算结束，不会重复触发。
export class HoldTracker {
  constructor() { this.map = new Map(); }

  press(action, holder) {
    let set = this.map.get(action);
    if (!set) { set = new Set(); this.map.set(action, set); }
    const first = set.size === 0;
    set.add(holder);
    return first;
  }

  release(action, holder) {
    const set = this.map.get(action);
    if (!set || !set.delete(holder)) return false;
    return set.size === 0;
  }

  isHeld(action) { return (this.map.get(action)?.size || 0) > 0; }

  // 按条件松开一批；返回因此「全部松开」的动作
  releaseWhere(predicate) {
    const ended = [];
    for (const [action, set] of this.map) {
      let removed = false;
      for (const holder of [...set]) {
        if (predicate(holder)) { set.delete(holder); removed = true; }
      }
      if (removed && set.size === 0) ended.push(action);
    }
    return ended;
  }
}

// 长短按判定（手柄 L 的 execute-or-lasso）：
//   down → 计时；holdMs 内 up → onTap()；到点仍按着 → onHoldStart()，之后 up → onHoldEnd()。
//   reset()：放弃这次按键（失焦 / 断开时用）；已进入长按的会补一个 onHoldEnd()，短按不触发 onTap。
export function createTapOrHold({ holdMs = LONG_PRESS_MS, onTap, onHoldStart, onHoldEnd, timers } = {}) {
  const t = timers || { setTimeout: (fn, ms) => setTimeout(fn, ms), clearTimeout: (id) => clearTimeout(id) };
  let state = 'idle';
  let timer = null;
  const stop = () => { if (timer !== null) { t.clearTimeout(timer); timer = null; } };
  return {
    get state() { return state; },
    down() {
      if (state !== 'idle') return;
      state = 'pressed';
      timer = t.setTimeout(() => {
        timer = null;
        if (state !== 'pressed') return;
        state = 'holding';
        onHoldStart?.();
      }, holdMs);
    },
    up() {
      stop();
      if (state === 'pressed') { state = 'idle'; onTap?.(); return 'tap'; }
      if (state === 'holding') { state = 'idle'; onHoldEnd?.(); return 'hold'; }
      return null;
    },
    reset() {
      stop();
      const was = state;
      state = 'idle';
      if (was === 'holding') onHoldEnd?.();
    },
  };
}

// 动作名 → flow 提供的函数名
const DOWN_FN = { talk: 'talkDown', lasso: 'lassoDown', compare: 'compareDown', execute: 'execute', cancel: 'cancel', cycle: 'cycle' };
const UP_FN = { talk: 'talkUp', lasso: 'lassoUp', compare: 'compareUp' };

const HANDLE_IDLE_TEXT = '手柄没连接：在设置里点「连接手柄」';
// 接管被固件收回后，等一两帧状态帧再重新接管：收回那一帧还带着旧会话号，马上发 HELLO 会被当成 BAD_SESSION
export const RECLAIM_DELAY_MS = 300;

// 焦点在下拉框上时，这些键归下拉框自己（换选项、离开）；其余命中动作键 / 固定键的，先失焦再照常处理
const SELECT_OWN_KEYS = new Set(['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Tab', 'Home', 'End', 'PageUp', 'PageDown']);
const isSelectTarget = (el) => !!el && typeof el === 'object' && String(el.tagName || '').toUpperCase() === 'SELECT';

// 手柄上兼做鼠标键的键（没接管时 L＝左键、R＝右键）
const MOUSE_KEYS = new Set(['L', 'R']);

export class InputRouter {
  // 额外可选项（测试 / 特殊环境用）：hid、timers、getGamepads、requestFrame、cancelFrame
  constructor({ getConfig, actions, onKey, hid, timers, getGamepads, requestFrame, cancelFrame } = {}) {
    this.getConfig = getConfig || (() => ({}));
    this.actions = actions || {};
    this.onKey = onKey;
    this.hid = hid !== undefined ? hid : globalThis.navigator?.hid;
    this.timers = timers || { setTimeout: (fn, ms) => setTimeout(fn, ms), clearTimeout: (id) => clearTimeout(id) };
    this.getGamepads = getGamepads || (() => Array.from(globalThis.navigator?.getGamepads?.() || []));
    this.requestFrame = requestFrame || ((cb) => (globalThis.requestAnimationFrame ? globalThis.requestAnimationFrame(cb) : null));
    this.cancelFrame = cancelFrame || ((id) => globalThis.cancelAnimationFrame?.(id));
    this.holds = new HoldTracker();
    this.pressedCodes = new Map();   // 键盘：code → 按下时匹配到的动作（松开时用它，不怕中途改键位）
    this.handleActive = new Map();   // 手柄：V/L/R/S → 按下时的动作
    this.tapMachines = new Map();    // 手柄：键 → 长短按判定
    this.gamepadPrev = new Map();    // 游戏手柄：index → 上一帧按钮位
    this.subscribers = new Set();
    this.target = null;
    this.doc = null;
    this.gpFrame = null;
    this.reconnecting = false;
    this.suspended = false;          // 额外：设置抽屉打开 / 录键时可以临时设成 true，按下不再触发动作（松开照常处理）
    this.helperOnline = false;       // 菜单栏助手在线（main.js 按 /api/presence 的回复更新）：页面在后台且没接管时，手柄键归助手
    this.selfReleased = false;       // 是不是自己交还 / 断开的接管（这种不自动抢回来）
    this.pendingReclaim = false;     // 待接管：想接管时正有手柄键按着，先不发 CLAIM，等手柄键全松开再补发（见 holdClaimIfKeysDown）
    this.handleInfo = this.hid
      ? { phase: 'idle', text: HANDLE_IDLE_TEXT }
      : { phase: 'unsupported', text: '这个浏览器没有 WebHID，手柄要用桌面版 Chrome / Edge' };
    this.session = new ControllerSession({
      hid: this.hid || undefined,
      onKey: (name, down) => this.onHandleKey(name, down),
      onState: (s) => this.setHandleState(s),
      onLog: (text) => this.log(text),
      holdClaim: () => this.holdClaimIfKeysDown(),
    });
    this.h = {
      keydown: (e) => this.onKeyDown(e),
      keyup: (e) => this.onKeyUp(e),
      blur: () => this.releaseAll(),
      visibility: () => { if (this.doc?.hidden) this.releaseAll(); else this.maybeReclaim(); },
      gpConnected: () => this.startGamepadLoop(),
      gpDisconnected: (e) => this.onGamepadGone(e?.gamepad?.index),
      hidConnect: (e) => this.onHidConnect(e),
    };
  }

  config() {
    try { return this.getConfig() || {}; } catch { return {}; }
  }

  // ── 装配 ──
  attach(target = globalThis.window) {
    if (!target) return;
    if (this.target) this.detach();
    this.target = target;
    target.addEventListener('keydown', this.h.keydown);
    target.addEventListener('keyup', this.h.keyup);
    target.addEventListener('blur', this.h.blur);
    target.addEventListener('gamepadconnected', this.h.gpConnected);
    target.addEventListener('gamepaddisconnected', this.h.gpDisconnected);
    this.doc = target.document ?? (target === globalThis.window ? globalThis.document : null) ?? null;
    this.doc?.addEventListener?.('visibilitychange', this.h.visibility);
    this.hid?.addEventListener?.('connect', this.h.hidConnect);
    this.startGamepadLoop();
    this.autoReconnect(); // 授权过的手柄：刷新页面后自动连上，不用再点
  }

  detach() {
    const t = this.target;
    if (!t) return;
    t.removeEventListener('keydown', this.h.keydown);
    t.removeEventListener('keyup', this.h.keyup);
    t.removeEventListener('blur', this.h.blur);
    t.removeEventListener('gamepadconnected', this.h.gpConnected);
    t.removeEventListener('gamepaddisconnected', this.h.gpDisconnected);
    this.doc?.removeEventListener?.('visibilitychange', this.h.visibility);
    this.hid?.removeEventListener?.('connect', this.h.hidConnect);
    if (this.gpFrame !== null) this.cancelFrame(this.gpFrame);
    this.gpFrame = null;
    this.releaseAll();
    this.pendingReclaim = false; // 卸下了：待接管作废（releaseAll 不管它，见那里的说明）
    this.target = null;
    this.doc = null;
  }

  // ── 动作调用 ──
  call(name, ...args) {
    const fn = this.actions?.[name];
    if (typeof fn !== 'function') return;
    try {
      const r = fn(...args);
      if (r && typeof r.catch === 'function') r.catch((err) => console.error('[input] ' + name + ' 出错', err));
    } catch (err) {
      console.error('[input] ' + name + ' 出错', err);
    }
  }

  emitKey(source, key, label, down) {
    try { this.onKey?.({ source, key, label, down }); } catch (err) { console.error('[input] onKey 出错', err); }
  }

  pressAction(action, holder) {
    if (HOLD_ACTIONS.has(action)) {
      if (this.holds.press(action, holder)) this.call(DOWN_FN[action]);
      return;
    }
    if (DOWN_FN[action]) this.call(DOWN_FN[action]);
  }

  releaseAction(action, holder) {
    if (!HOLD_ACTIONS.has(action)) return;
    if (this.holds.release(action, holder)) this.call(UP_FN[action]);
  }

  // 松开所有按住型动作（窗口失焦、页面隐藏、detach 时）。避免「说话键卡住一直在录」。
  // 待接管（pendingReclaim）故意不在这里作废：只是窗口失焦、页面没被隐藏时，回到焦点不会有 visibilitychange，
  // 这里清掉的话这次接管就丢了（第 5 档下一句手柄 V 说话用不上手柄麦）。留着是安全的：
  //   - 补发看的不只是 handleActive：任何手柄键松开都会走 flushPendingReclaim，handleKeysDown 还看 session.buttons
  //     （controller.js 先更新 buttons 再回调 onKey，所以松开那一下看到的已经是松开后的键位），handleActive 清空了也等得到「全松开」；
  //   - 真补发走 maybeReclaim，自己交还、页面 hidden、没连上、已接管、claimMic 关了都会再挡一遍。
  // 该作废的路径各管各的：断开 / 丢失走 releaseHandleKeys，自己交还走 claimHandleMic(false)，detach 自己清。
  releaseAll() {
    for (const m of this.tapMachines.values()) m.reset();
    this.pressedCodes.clear();
    this.handleActive.clear();
    for (const action of this.holds.releaseWhere(() => true)) this.call(UP_FN[action]);
  }

  // ── 键盘 ──
  onKeyDown(e) {
    if (this.suspended || e.defaultPrevented) return;
    if (e.isComposing || e.keyCode === 229) return; // 输入法正在拼字
    const target = e.target;
    if (e.code !== 'Escape' && target?.closest?.('[data-keys="ignore"]')) return; // 额外：设置里「按一下绑定键」的区域可以这样排除
    // 下拉框（「派给」）单独处理：点开后选回原项、点别处、按 Esc 收起都不触发 change，焦点会一直留在 <select> 上（DEV-4 补漏）。
    // 方向键、Tab 等下拉框自己要用的键照旧交给它；命中动作键 / 固定键（空格、回车、V、L、C、R、1–5…）先失焦再照常处理，
    // 也顺带挡住字母键「按首字母跳选」悄悄换掉派活目标。没绑任何动作的键不管，照旧交给下拉框。
    // 输入框 / 文本框 / contenteditable 仍然只认 Esc。
    const select = isSelectTarget(target);
    const editable = !select && isEditableTarget(target);
    if (editable && e.code !== 'Escape') return;
    if (select && SELECT_OWN_KEYS.has(e.code)) return;
    if (e.metaKey) return; // ⌘R 刷新、⌘C 复制之类留给浏览器
    const hit = resolveKeyboard(e.code, this.config().keys);
    if (!hit) return;
    // 按着 ⌃ / ⌥ 时只认「按键设置里的动作键」，和设置里录键的规则一致：
    //   - 修饰键自己绑成动作键（右 Option 按住说话）：它的 keydown 本身就带 altKey / ctrlKey；
    //   - 双键道具发组合键（⌃⌥Y）：录键时存成 KeyY，这里带着 ⌃⌥ 也要认。
    // 固定键（1–5、F、T、,）带修饰时照旧不管，留给浏览器 / 系统。
    if ((e.ctrlKey || e.altKey) && hit.kind !== 'action') return;
    e.preventDefault(); // 空格不滚页面、回车不点到正好有焦点的按钮
    if (e.repeat) return;
    if (editable || select) target.blur?.();
    const key = keyDisplayName(e.code);
    if (hit.kind === 'fixed') {
      this.emitKey('keyboard', key, hit.label, true);
      if (hit.name === 'stage') this.call('setStage', hit.stage);
      else if (hit.name === 'fullscreen') this.call('toggleFullscreen');
      else if (hit.name === 'cues') this.call('toggleCues');
      else if (hit.name === 'settings') this.call('openSettings');
      return;
    }
    if (this.pressedCodes.has(e.code)) return;
    this.pressedCodes.set(e.code, hit.action);
    this.emitKey('keyboard', key, hit.label, true);
    this.pressAction(hit.action, 'kb:' + e.code);
  }

  onKeyUp(e) {
    // 松开不看 suspended / 焦点：按下时登记过的一律收尾，免得卡住
    const action = this.pressedCodes.get(e.code);
    if (!action) return;
    this.pressedCodes.delete(e.code);
    e.preventDefault?.();
    this.emitKey('keyboard', keyDisplayName(e.code), ACTION_LABELS[action], false);
    this.releaseAction(action, 'kb:' + e.code);
  }

  // ── 手柄（WebHID） ──
  get handle() {
    return {
      supported: !!this.hid,
      connected: this.session.connected,
      claimed: this.session.claimed,
      name: this.session.name,
      phase: this.handleInfo.phase,
      text: this.handleInfo.text,
    };
  }

  onHandleState(fn) {
    if (typeof fn !== 'function') return () => {};
    this.subscribers.add(fn);
    return () => this.subscribers.delete(fn);
  }

  setHandleState(s) {
    this.handleInfo = { phase: s?.phase || this.handleInfo.phase, text: s?.text ?? this.handleInfo.text };
    if (s?.phase === 'lost' || s?.phase === 'idle') this.releaseHandleKeys();
    const snapshot = this.handle;
    for (const fn of this.subscribers) {
      try { fn(snapshot); } catch (err) { console.error('[input] 手柄状态订阅出错', err); }
    }
    // 接管被固件收回（典型：页面进后台，KEEPALIVE 被浏览器节流，750 ms 租约过期）→ 稍等再自动接回来。
    // 自己交还 / 断开引起的不算；到点时 maybeReclaim 会再核一遍条件。
    if (s?.phase === 'pointer' && !this.selfReleased && this.config().handle?.claimMic) {
      this.timers.setTimeout(() => this.maybeReclaim(), RECLAIM_DELAY_MS);
    }
  }

  // 配置要接管、手柄连着、接管却没了、也不是自己交还的 → 重新接管（复用 autoClaim）。
  // 页面在后台时先不抢：后台定时器被节流，接了也撑不过租约，反而让手柄在终端里当不了鼠标；回到前台（visibilitychange）再接。
  // 有手柄键按着时 autoClaim → claimHandleMic 会推迟到松开后（见 holdClaimIfKeysDown）。返回 autoClaim 的 Promise（不抛错）。
  maybeReclaim() {
    if (this.selfReleased || this.doc?.hidden) return undefined;
    if (!this.session.connected || this.session.claimed) return undefined;
    if (!this.config().handle?.claimMic) return undefined;
    return this.autoClaim();
  }

  // 想接管（发 CLAIM）的那一刻有没有手柄键按着。有就记成「待接管」并返回 true，这次先不发。
  // 原因：固件收到 CLAIM 时执行 blocked |= buttons|raw，正按着的键（典型是按住说话的 V）在之后每一帧里都变成 0，
  // 主机收到一个假的「松开」（这一句被当成太短丢掉），用户真松手时又没有边沿。主机分不清「被屏蔽」和「真松开」，只能别在按着时接。
  // 待接管在 onHandleKey 的松开分支里、手柄键全部松开后补发（flushPendingReclaim → maybeReclaim，条件照旧再核一遍）。
  holdClaimIfKeysDown() {
    if (!this.handleKeysDown()) return false;
    this.pendingReclaim = true;
    return true;
  }

  // 有没有手柄键按着：登记过动作的（handleActive），加上最近一帧里还按着、但没登记的（页面没焦点时按下的、没绑动作的）。
  // 后者 CLAIM 时同样会被屏蔽；L/R 按着时固件还会回 HELD 让这次接管直接失败，所以一并等松开。
  handleKeysDown() {
    return this.handleActive.size > 0 || ((this.session.buttons || 0) & HANDLE_KEY_MASK) !== 0;
  }

  flushPendingReclaim() {
    if (!this.pendingReclaim || this.handleKeysDown()) return;
    this.pendingReclaim = false;
    this.maybeReclaim();
  }

  // 页面在前台并且有焦点。没有 document（Node 下测试）或 document 没有 hasFocus 时当作有焦点。
  pageFocused() {
    const d = this.doc;
    if (!d) return true;
    if (d.hidden) return false;
    if (typeof d.hasFocus !== 'function') return true;
    try { return d.hasFocus() !== false; } catch { return true; }
  }

  log(text) {
    this.logLines = (this.logLines || []).slice(-49);
    this.logLines.push(text);
  }

  // 手柄断开时：按着的键全部收尾（待接管也作废）
  releaseHandleKeys() {
    this.pendingReclaim = false;
    for (const m of this.tapMachines.values()) m.reset();
    this.handleActive.clear();
    for (const action of this.holds.releaseWhere((h) => h.startsWith('hid'))) this.call(UP_FN[action]);
  }

  tapMachine(key) {
    let m = this.tapMachines.get(key);
    if (!m) {
      m = createTapOrHold({
        holdMs: LONG_PRESS_MS,
        timers: this.timers,
        onTap: () => this.call('execute'),
        onHoldStart: () => {
          this.emitKey('handle', key, key + ' 长按·圈选', true);
          this.pressAction('lasso', 'hid-hold:' + key);
        },
        onHoldEnd: () => this.releaseAction('lasso', 'hid-hold:' + key),
      });
      this.tapMachines.set(key, m);
    }
    return m;
  }

  onHandleKey(name, down) {
    const key = String(name || '').toUpperCase();
    if (down) {
      if (this.suspended || this.handleActive.has(key)) return;
      const action = handleAction(key, this.config().handle);
      if (!action) return;
      // 手柄正当鼠标用（没接管：只听模式，或接管被收回）而页面在后台 / 没焦点（document.hidden 或 hasFocus()===false）：
      // 这一下多半是在终端、Finder、微信里点鼠标（L 同时是鼠标左键、R 是右键），不归工作台——不触发动作、不弹键帽，
      // handleActive 也不登记，松开时就不会补发「执行」（否则可能付费派活，或往终端再粘贴并回车）。
      // 只拦 L / R：固件里只有这两个键兼做鼠标键。V、S 不是鼠标键，按了就是冲着工作台来的——第 5 档投递后
      // 终端在前台，照样能按住手柄 V 说下一句、按 S 取消。
      // 已接管时手柄不是鼠标，按键是有意发给工作台的，照常处理。
      if (MOUSE_KEYS.has(key) && !this.session.claimed && !this.pageFocused()) return;
      // 菜单栏助手在线时，页面在后台且没接管：四个键都归助手（它在任何软件里处理说话 / 圈选 / 跳转），页面不再接 V、S，
      // 免得同一下按键页面和助手各做一遍。助手那边的让路条件正好相反（页面在前台或接管着 → 助手不动）。
      if (this.helperOnline && !this.session.claimed && !this.pageFocused()) return;
      this.handleActive.set(key, action);
      if (action === 'execute-or-lasso') {
        this.emitKey('handle', key, ACTION_LABELS[action], true);
        this.tapMachine(key).down();
        return;
      }
      this.emitKey('handle', key, ACTION_LABELS[action], true);
      this.pressAction(action, 'hid:' + key);
      return;
    }
    const action = this.handleActive.get(key);
    if (action) {
      this.handleActive.delete(key);
      if (action === 'execute-or-lasso') {
        const m = this.tapMachine(key);
        const was = m.state;
        this.emitKey('handle', key, was === 'holding' ? key + ' 长按·圈选' : ACTION_LABELS[action], false);
        m.up();
      } else {
        this.emitKey('handle', key, ACTION_LABELS[action], false);
        this.releaseAction(action, 'hid:' + key);
      }
    }
    // 手柄键全松开了：补发之前因为有键按着而推迟的接管（先收尾这次松开，再发 CLAIM）
    this.flushPendingReclaim();
  }

  // 额外：没有实物时模拟手柄按键（控制台里 input.simulateHandleKey('L', true) 试长短按）
  simulateHandleKey(name, down) {
    this.onHandleKey(name, !!down);
  }

  // 必须在用户点击里调用（会弹 Chrome 的设备选择框）；授权过的手柄直接连，不弹框。
  // 返回 true＝已连上；false＝用户在选择框里点了取消。出错抛 Error（中文）。
  async connectHandle() {
    if (!this.hid) throw new Error('这个浏览器没有 WebHID，手柄要用桌面版 Chrome / Edge');
    if (this.session.connected) return true;
    this.setHandleState({ phase: 'connecting', text: '正在连接手柄…' });
    let dev = null;
    try {
      const known = await this.session.findAuthorized();
      dev = await this.session.connect(known ? { device: known } : {});
    } catch (err) {
      this.setHandleState({ phase: 'error', text: err?.message || '手柄连接失败' });
      throw err;
    }
    if (!dev) {
      this.setHandleState({ phase: 'idle', text: '没有选择手柄' });
      return false;
    }
    await this.autoClaim();
    return true;
  }

  // 不弹框的自动重连：只连已经授权过、并且插着的手柄
  async autoReconnect() {
    if (!this.hid || this.session.connected || this.reconnecting) return false;
    this.reconnecting = true;
    try {
      const dev = await this.session.findAuthorized();
      if (!dev || this.session.connected) return false;
      await this.session.connect({ device: dev });
      await this.autoClaim();
      return true;
    } catch (err) {
      this.setHandleState({ phase: 'error', text: err?.message || '手柄自动重连失败' });
      return false;
    } finally {
      this.reconnecting = false;
    }
  }

  onHidConnect(e) {
    if (!isAikeyDevice(e?.device) || this.session.connected) return;
    // 同一个手柄的几个接口会陆续冒出来，稍等一下再挑
    this.timers.setTimeout(() => { this.autoReconnect(); }, 300);
  }

  async autoClaim() {
    if (!this.config().handle?.claimMic) return;
    try {
      await this.claimHandleMic(true);
    } catch {
      /* claimHandleMic 已经把原因写进状态了 */
    }
  }

  async disconnectHandle() {
    this.selfReleased = true; // close() 里会先交还接管，那次「交还指针」别当成被收回
    await this.session.close();
    this.releaseHandleKeys();
    this.setHandleState({ phase: 'idle', text: HANDLE_IDLE_TEXT });
  }

  // 接管 / 交还手柄麦克风。接管期间手柄当不了鼠标。返回现在是否处于接管状态。
  // 接管时正有手柄键按着（比如按住 V 说话时发起的重新接管）：不发 CLAIM，记成「待接管」（this.pendingReclaim=true），
  // 返回的 Promise 立即 resolve false（不抛错、不等）。手柄键全松开后由 onHandleKey 补发一次（走 maybeReclaim，
  // 条件照旧：没自己交还、页面不 hidden、已连接、未接管、配置 claimMic 开着），补发的结果经 onHandleState 通知（host / error）。
  // 调用方要的是「这一刻有没有接上」就看返回值；要等接上，订阅 onHandleState。键都松开时调用（比如说完一句、V 已松开）照常马上发。
  async claimHandleMic(on) {
    // 记下是谁的意思：自己交还的接管不自动抢回来；再要接管（开关打开 / 连上时自动接管）就清掉这个记号
    this.selfReleased = !on;
    if (!on) this.pendingReclaim = false;
    if (!this.session.connected) {
      if (!on) return false;
      throw new Error('手柄还没连上');
    }
    if (on && !this.session.claimed && this.holdClaimIfKeysDown()) {
      this.log('有手柄键按着，接管等松开再发');
      return false;
    }
    try {
      if (on) await this.session.claim();
      else await this.session.release();
    } catch (err) {
      this.setHandleState({ phase: 'error', text: '接管失败：' + (err?.message || '原因不明') });
      throw err;
    }
    return this.session.claimed;
  }

  // 说话时开 / 关固件麦克风闸门；没接管时什么都不做，返回 false
  async handleRecord(on) {
    if (!this.session.connected || !this.session.claimed) return false;
    try {
      return await this.session.record(!!on);
    } catch {
      return false;
    }
  }

  // ── 标准游戏手柄（Gamepad API） ──
  startGamepadLoop() {
    if (this.gpFrame !== null || !this.target) return;
    const tick = () => {
      this.gpFrame = null;
      if (!this.target) return;
      if (this.pollGamepads()) this.gpFrame = this.requestFrame(tick);
    };
    if (this.pollGamepads()) this.gpFrame = this.requestFrame(tick);
  }

  // 读一帧所有手柄的按钮，按边沿触发动作。返回是否还有手柄连着（没有就停止轮询，等 gamepadconnected）
  pollGamepads() {
    let pads = [];
    try { pads = this.getGamepads() || []; } catch { pads = []; }
    let any = false;
    for (const pad of pads) {
      if (!pad || pad.connected === false) continue;
      any = true;
      const prev = this.gamepadPrev.get(pad.index) || 0;
      let mask = 0;
      GAMEPAD_BUTTONS.forEach((b, bit) => {
        const btn = pad.buttons?.[b.index];
        if (btn && (btn.pressed || btn.value > 0.5)) mask |= 1 << bit;
      });
      if (mask !== prev) {
        GAMEPAD_BUTTONS.forEach((b, bit) => {
          const was = !!(prev & (1 << bit));
          const now = !!(mask & (1 << bit));
          if (was !== now) this.onGamepadButton(pad.index, b, now);
        });
      }
      this.gamepadPrev.set(pad.index, mask);
    }
    return any;
  }

  onGamepadButton(index, button, down) {
    const holder = `pad:${index}:${button.key}`;
    if (down) {
      if (this.suspended) return;
      this.emitKey('gamepad', button.key, ACTION_LABELS[button.action], true);
      this.pressAction(button.action, holder);
      return;
    }
    this.emitKey('gamepad', button.key, ACTION_LABELS[button.action], false);
    this.releaseAction(button.action, holder);
  }

  onGamepadGone(index) {
    if (index === undefined || index === null) return;
    this.gamepadPrev.delete(index);
    for (const action of this.holds.releaseWhere((h) => h.startsWith(`pad:${index}:`))) this.call(UP_FN[action]);
  }
}
