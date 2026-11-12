// 虚拟手柄：只用于没有实物时看界面、走流程，行为按联调预案模拟。
// 协议和参数的正确性由 host.test.js 对固件 C 代码验证，这里不算证据。
// pen: true 时是「虚拟 AI 笔」：多认 0x1A–0x1D，电量、振动、状态灯、笔尖压感按 engineering/pen-p1 固件的逻辑粗略重演。
// 再加 tip: false 是“还没加笔尖压感的 P1 固件”：0x1D 不回复。
import { CMD, EVT, KEY, crc16 } from '../island-poc/protocol.js';
import { OP, DEFAULT_CFG, encodeCfg, decodeCfg, parseReply, cfgProblems, tipLevelProblems } from './devcfg.js';

const put32 = (b, o, v) => { for (let i = 0; i < 4; i++) b[o + i] = (v >>> (8 * i)) & 0xff; };
const get32 = (b, o) => (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0;

// ---------- AI 笔形态 ----------
// 常量和时序抄自固件 board_config.h、haptic.c、ledfx.c、battery.c、pen_svc.c；这里只为让界面有东西可点，数值不代表实物。
const HAP_SEGS = [null, [[60, 100]], [[50, 100], [80, 0], [50, 100]], [[180, 100], [120, 0], [180, 100], [120, 0], [180, 100]], [[600, 70]], [[25, 100]]];
const P1 = { maxOn: 1900, cooldown: 500, kick: 15, ledMax: 40, lowMv: 3300, lowClearMv: 3400, cutoffMv: 3100, absentMv: 2500, confirm: 3, battPeriod: 2000, fullPct: 95 };
const BATT_CURVE = [[3300, 0], [3450, 5], [3680, 10], [3740, 20], [3770, 30], [3790, 40], [3820, 50], [3870, 60], [3920, 70], [3980, 80], [4060, 90], [4200, 100]];
const idiv = (a, b) => Math.trunc(a / b);
export function battPercent(mv) {
  if (mv <= BATT_CURVE[0][0]) return 0;
  for (let i = 1; i < BATT_CURVE.length; i++) {
    const [m1, p1] = BATT_CURVE[i], [m0, p0] = BATT_CURVE[i - 1];
    if (mv <= m1) return p0 + idiv((p1 - p0) * (mv - m0) + idiv(m1 - m0, 2), m1 - m0);
  }
  return 100;
}
const breathe = (t, period) => { const p = t % period, half = period / 2, tri = idiv((p < half ? p : period - p) * 255, half); return 20 + idiv(idiv(tri * tri, 255) * 235, 255); };
const LED_FX = [
  () => [0, 0, 0, 0], (t) => [0, 80, 255, breathe(t, 4000)], () => [0, 200, 255, 128], () => [0, 255, 0, 128], (t) => [255, 90, 0, breathe(t, 2000)],
  (t) => [255, 255, 255, t % 500 < 250 ? 255 : 0], (t) => [255, 0, 0, t % 2000 < 200 ? 255 : 0],
  (t) => { const p = t % 1000; return [255, 0, 160, p < 100 || (p >= 200 && p < 300) ? 255 : 0]; },
  (t) => [255, 0, 0, t % 200 < 100 ? 255 : 0], () => [255, 0, 0, 255],
];

// 笔尖压感：tip.c 的低通、饱和、取零点、压力、落笔回差照搬；慢漂移和卡住保护没搬（虚拟笔的基线不漂，也没人把零点取在按压状态）。
// 霍尔读数 = 静态 1650 mV − 按压力度 × 240 mV ± 噪声；press / forceMv / driverOk 由页面上“仅虚拟笔”的控件或测试来拨。
const TIPK = { sampleMs: 5, zeroSamples: 64, stableMv: 12, satLow: 150, satHigh: 2950, confirm: 2, restMv: 1650, travelMv: 240, block: 32 };
class SimTip {
  constructor() {
    this.cfg = { mode: 0, haptic: false, down: 40, up: 25, fullScaleMv: 200 };
    this.driverOk = true; this.press = 0; this.forceMv = null; this.noise = 2; this.last = null; this.saved = null;
    this.reset(false);
  }
  reset(powered) {
    Object.assign(this, { powered, zeroed: false, down: false, saturated: false, stable: false, pressure: 0, rawMv: 0, noiseMv: 0, base: 0, filt: null, confirm: 0, zn: 0, zsum: 0, zmin: 0, zmax: 0, bn: 0, bmin: 0, bmax: 0 });
  }
  // 模式不是“关”才给霍尔供电；断电回到未取零
  applyPower() { const on = this.driverOk && this.cfg.mode !== 0; if (on !== this.powered) this.reset(on); }
  zero() { if (!this.powered) return false; Object.assign(this, { zeroed: false, down: false, pressure: 0, confirm: 0, zn: 0, zsum: 0 }); return true; }
  // 喂一个样本，返回这一拍是不是刚落笔
  feed(mv) {
    this.filt = this.filt === null ? mv << 4 : idiv(this.filt + (mv << 4), 2);
    const raw = this.rawMv = (this.filt + 8) >> 4;
    this.saturated = raw <= TIPK.satLow || raw >= TIPK.satHigh;
    if (!this.bn) this.bmin = this.bmax = raw;
    this.bmin = Math.min(this.bmin, raw); this.bmax = Math.max(this.bmax, raw);
    if (++this.bn >= TIPK.block) { this.noiseMv = Math.min(255, this.bmax - this.bmin); this.stable = this.noiseMv <= TIPK.stableMv; this.bn = 0; }
    if (!this.zeroed) {
      if (this.saturated) { this.zn = this.zsum = 0; return false; }
      if (!this.zn) this.zmin = this.zmax = raw;
      this.zmin = Math.min(this.zmin, raw); this.zmax = Math.max(this.zmax, raw);
      if (this.zmax - this.zmin > TIPK.stableMv) { this.zn = this.zsum = 0; return false; }
      this.zsum += raw;
      if (++this.zn >= TIPK.zeroSamples) { this.base = Math.round(this.zsum / this.zn); this.zeroed = true; this.confirm = 0; }
      return false;
    }
    this.pressure = Math.min(1023, idiv(Math.abs(raw - this.base) * 1023 + idiv(this.cfg.fullScaleMv, 2), this.cfg.fullScaleMv));
    const cross = this.down ? this.pressure <= this.cfg.up : this.pressure >= this.cfg.down;
    if (!cross) this.confirm = 0;
    else if (++this.confirm >= TIPK.confirm) { this.confirm = 0; this.down = !this.down; return this.down; }
    return false;
  }
  // 按 200 Hz 补齐到 t；返回期间有没有落笔
  tick(t) {
    if (this.last === null || !this.powered) { this.last = t; return false; }
    let hit = false;
    for (let n = Math.min(400, idiv(t - this.last, TIPK.sampleMs)); n > 0; n--) {
      this.last += TIPK.sampleMs;
      const mv = this.forceMv ?? TIPK.restMv - this.press * TIPK.travelMv + (Math.random() * 2 - 1) * this.noise;
      hit = this.feed(Math.max(0, Math.round(mv))) || hit;
    }
    if (t - this.last > 400 * TIPK.sampleMs) this.last = t;
    return hit;
  }
  status() {
    const o = new Uint8Array(16), c = this.cfg, w = (i, v) => { o[i] = v & 0xff; o[i + 1] = v >> 8; };
    w(0, this.rawMv); w(2, this.zeroed ? this.base : 0); w(4, this.pressure);
    o[6] = (this.powered ? 1 : 0) | (this.zeroed ? 2 : 0) | (this.down ? 4 : 0) | (this.saturated ? 8 : 0) | (c.haptic ? 16 : 0) | (this.driverOk ? 32 : 0) | (this.stable ? 64 : 0);
    o[7] = c.mode; w(8, c.down); w(10, c.up); w(12, c.fullScaleMv); o[14] = this.noiseMv;
    return o;
  }
  // 子命令已按 devcfg.c 校验。结果码同 tip_svc.c：没供电取不了零点、驱动坏了开不了模式都回 6
  config(pl) {
    const c = this.cfg, u16 = (i) => pl[i] | (pl[i + 1] << 8);
    if (pl[0] === 1) return this.zero() ? 0 : 6;
    if (pl[0] === 2) Object.assign(c, { down: u16(2), up: u16(4), fullScaleMv: u16(6) }), this.confirm = 0;
    if (pl[0] === 3) { if (pl[1] !== 0 && !this.driverOk) return 6; c.mode = pl[1]; c.haptic = !!(pl[2] & 1); this.applyPower(); }
    if (pl[0] === 4) this.saved = { ...c };
    return 0;
  }
  setDriver(ok) { this.driverOk = !!ok; this.applyPower(); }
}

class SimPen {
  // inputs()：{ recording, micWait, calibrating, host }，来自虚拟手柄本体
  constructor(inputs) {
    this.inputs = inputs; this.last = null;
    this.cell = 3870; this.vbus = true; this.mv = 0; this.pinMv = 0; this.spread = 0; this.percent = 0; this.valid = false; this.low = false; this.cutoff = false; this.absent = false;
    this.cnt = { low: 0, clear: 0, cutoff: 0, absent: 0 }; this.lastBatt = null; this.wasLow = false;
    this.hap = { seg: null, index: 0, strength: 0, active: false, on: false, tripped: false, segStart: 0, onSince: 0, trippedAt: 0, kick: P1.kick, lra: false, level: 0 };
    this.led = { state: 0, since: 0, force: 0, forceState: 0, forceRgb: [0, 0, 0], timed: false, until: 0, rgb: [0, 0, 0] };
    this.tip = new SimTip();
  }
  // 同 ak_batt_update：平滑、低电回差、连续确认
  sample() {
    const now = Math.round(this.cell + (Math.random() - 0.5) * 4);
    this.pinMv = Math.round(now / 2); this.spread = 2 + Math.floor(Math.random() * 5);
    if (now < P1.absentMv) {
      if (++this.cnt.absent >= P1.confirm) { Object.assign(this, { valid: false, low: false, cutoff: false, absent: true, percent: 0, mv: now }); this.cnt.low = this.cnt.clear = this.cnt.cutoff = 0; }
      return;
    }
    this.cnt.absent = 0; this.absent = false;
    this.mv = this.valid ? idiv(3 * this.mv + now + 2, 4) : now; this.valid = true; this.percent = battPercent(this.mv);
    this.cnt.low = now < P1.lowMv ? this.cnt.low + 1 : 0; this.cnt.clear = now > P1.lowClearMv ? this.cnt.clear + 1 : 0;
    if (this.cnt.low >= P1.confirm) this.low = true; else if (this.low && this.cnt.clear >= P1.confirm) this.low = false;
    this.cnt.cutoff = now < P1.cutoffMv && !this.vbus ? this.cnt.cutoff + 1 : 0;
    this.cutoff = this.cnt.cutoff >= P1.confirm; // 实物到这里会进深睡；虚拟笔只亮标志，方便看界面
  }
  // 演示用：直接把电池放到某个电压，并让连续确认立刻走完
  setBattery(mv) { this.cell = mv; this.valid = false; for (let i = 0; i < P1.confirm; i++) this.sample(); }
  setVbus(on) { this.vbus = !!on; this.sample(); }
  // 同 ak_haptic_start / ak_haptic_poll：冷却期内拒绝；连着触发时连续通电时间接着算
  start(pattern, strength, lra, t) {
    const h = this.hap, s = this.inputs();
    if (s.recording || s.micWait) return false;
    if (h.tripped) { if (t - h.trippedAt < P1.cooldown) return false; h.tripped = false; }
    Object.assign(h, { seg: HAP_SEGS[pattern], index: 0, strength, segStart: t, active: true, kick: lra ? 0 : P1.kick, lra });
    return true;
  }
  poll(t) {
    const h = this.hap;
    if (h.tripped && t - h.trippedAt >= P1.cooldown) h.tripped = false;
    while (h.active && t - h.segStart >= h.seg[h.index][0]) { h.segStart += h.seg[h.index][0]; if (++h.index >= h.seg.length) h.active = false; }
    const base = h.active ? h.seg[h.index][1] : 0;
    if (!base) { h.on = false; return 0; }
    if (!h.on) { h.on = true; h.onSince = t; }
    const onMs = t - h.onSince;
    if (onMs >= P1.maxOn) { Object.assign(h, { active: false, on: false, tripped: true, trippedAt: t }); return 0; }
    return onMs < h.kick ? 100 : Math.max(1, idiv(base * h.strength + 50, 100));
  }
  tick(t) {
    t = Math.trunc(t);
    const dt = this.last === null ? 0 : t - this.last, s = this.inputs(), h = this.hap, l = this.led;
    this.last = t;
    this.cell = Math.min(4180, Math.max(3000, this.cell + (this.vbus ? 0.5 : -0.5) * dt / 1000)); // 插着 USB 慢慢涨，拔掉慢慢掉
    if ((s.recording || s.micWait) && h.active) { h.active = false; h.on = false; } // 录音时不振
    if (this.tip.tick(t) && this.tip.cfg.haptic) this.start(5, 100, false, t); // 落笔振动（默认关）：同固件，用“轻点”
    h.level = this.poll(t);
    if (this.lastBatt === null || (t - this.lastBatt >= P1.battPeriod && !h.active)) {
      this.lastBatt = t; this.sample();
      const low = this.valid && (this.low || this.cutoff);
      if (low && !this.wasLow && !this.vbus) this.start(3, 100, false, t); // 进入低电振一次“警告”
      this.wasLow = low;
    }
    if (l.force && l.timed && t - l.until >= 0) l.force = 0;
    let rgb = l.forceRgb;
    if (l.force !== 2) {
      const want = l.force === 1 ? l.forceState
        : s.recording ? 9 : s.micWait ? 8 : this.valid && this.low && !this.vbus ? 6 : s.calibrating ? 5 : this.vbus ? (this.valid && this.percent >= P1.fullPct ? 3 : 4) : s.host ? 2 : 1;
      if (want !== l.state) { l.state = want; l.since = t; }
      const [r, g, b, level] = LED_FX[l.state](t - l.since);
      rgb = [r, g, b].map((v) => idiv(v * level, 255));
    }
    l.rgb = rgb.map((v) => idiv(v * P1.ledMax, 100));
  }
  // 参数已按 devcfg.c 校验。返回结果码
  vib(pattern, strength, mode, t) { return this.start(pattern, strength, mode === 2, t) ? 0 : 5; }
  setLed(mode, state, rgb, holdMs, t) {
    const l = this.led;
    if (mode === 0) { l.force = 0; return 0; }
    if (mode === 1) l.forceState = state; else l.forceRgb = rgb;
    Object.assign(l, { force: mode, timed: holdMs !== 0, until: t + holdMs });
    return 0;
  }
  status() {
    const o = new Uint8Array(16), h = this.hap, l = this.led;
    o[0] = this.mv & 0xff; o[1] = this.mv >> 8; o[2] = this.percent;
    o[3] = (this.valid ? 1 : 0) | (this.vbus ? 2 : 0) | (this.low ? 4 : 0) | (this.cutoff ? 8 : 0) | 16 | (this.absent ? 32 : 0);
    o[4] = this.pinMv & 0xff; o[5] = this.pinMv >> 8; o[6] = this.spread;
    o[8] = (h.active ? 1 : 0) | (h.tripped ? 2 : 0) | (h.lra ? 4 : 0) | 16;
    o[9] = l.state; o[10] = l.force; o[11] = h.level; o.set(l.rgb, 12);
    return o;
  }
}
const zero = (b, from, to) => { for (let i = from; i < to; i++) if (b[i]) return false; return true; };

export class SimDevice {
  // mount：设备第 i 轴 = 传感器第 p[i] 轴 × s[i]。默认故意装歪，好让向导有事可做。
  constructor({ mount = { p: [1, 2, 0], s: [1, -1, -1] }, speed = 1, pen = false, tip = true } = {}) {
    this.mount = mount ?? { p: [0, 1, 2], s: [1, 1, 1] }; this.speed = speed;
    this.session = 0x5a17e24; this.owner = 0; this.buttons = 0; this.cmdSeq = 0; this.evSeq = 0; this.connected = false;
    this.cfg = { ...DEFAULT_CFG }; this.state = 2; this.calUntil = 0; this.tel = false; this.lease = 0;
    this.up = [0, 0, 1]; this.rate = [0, 0, 0]; this.rateUntil = 0; this.residual = [0, 0]; this.accum = [0, 0]; this.lastTel = 0;
    this.onReport = null; this.onLine = null; this.timers = [];
    this.pen = pen ? new SimPen(() => ({ recording: this.micReady, micWait: this.rec && !this.micReady, calibrating: this.state === 1, host: this.owner === 1 })) : null;
    this.maxOp = !this.pen ? OP.TONE : tip ? OP.TIP : OP.LED;
    this.rec = false; this.readyAt = 0; this.wasReady = false; this.streaming = false; this.testUntil = 0; this.testValid = false; this.testRms = -58; this.loud = false; this.toneUntil = 0; this.keysDead = '';
  }
  get micReady() { return this.rec && this.now() >= this.readyAt; }
  now() { return Math.round(performance.now()); }
  penNow() { return this.now() * this.speed; } // 笔的时序按“设备毫秒”走，speed 只用来把测试跑快
  toSensor(d) { const v = [0, 0, 0]; for (let i = 0; i < 3; i++) v[this.mount.p[i]] = this.mount.s[i] * d[i]; return v; }
  estimate(g) { return [0, 1, 2].map((i) => ((this.cfg.axisNeg >> i) & 1 ? -1 : 1) * g[this.cfg.axisSrc[i]]); }
  frame(type, value = 0, extra) {
    const b = new Uint8Array(32);
    b[0] = 1; b[1] = type; b[2] = this.owner; b[3] = this.buttons; put32(b, 4, this.session); put32(b, 8, ++this.evSeq); put32(b, 12, this.now());
    b[16] = (this.owner ? 1 : 0) | (this.rec ? 2 : 0) | (this.micReady ? 4 : 0) | (this.state === 2 ? 32 : 0); b[17] = value; b[19] = this.pen ? 0 : 4; put32(b, 24, this.cmdSeq);
    extra?.(b);
    const c = crc16(b, 30); b[30] = c & 0xff; b[31] = c >> 8;
    return b;
  }
  status() { this.onReport?.(2, this.frame(EVT.STATUS)); }
  press(k, down) {
    if (this.keysDead.includes(k)) return;
    this.buttons = down ? this.buttons | KEY[k] : this.buttons & ~KEY[k];
    if (k === 'V' && !down) this.rec = false; // 同固件：松键不等去抖
    this.onReport?.(2, this.frame(EVT.EDGE));
  }
  leaseActive() { return this.connected && this.owner === 1; }
  sendReport(id, bytes) {
    queueMicrotask(() => (id === 2 ? this.command(bytes) : id === 3 ? this.config(bytes) : null));
  }
  command(b) {
    const cmd = b[1], seq = get32(b, 8), value = b[16];
    let r = 0;
    if (get32(b, 4) !== this.session) r = 1;
    else if (cmd !== CMD.HELLO && !this.connected) r = 3;
    else {
      this.cmdSeq = seq; this.lease = this.now();
      if (cmd === CMD.HELLO) this.connected = true;
      else if (cmd === CMD.CLAIM) { if (this.buttons & 3) r = 4; else { this.owner = 1; this.onReport?.(2, this.frame(EVT.OWNER, 1)); } }
      else if (cmd === CMD.RELEASE) { this.owner = 0; this.rec = false; this.onReport?.(2, this.frame(EVT.OWNER, 0)); }
      else if (cmd === CMD.RECORD) {
        if (!value) this.rec = false;
        else if (this.owner !== 1) r = 5;
        else if (!(this.buttons & KEY.V)) r = 4;
        else if (!this.rec) { this.rec = true; this.readyAt = this.now() + 50 / this.speed; }
      } else if (cmd === CMD.FEEDBACK && value) r = !this.pen ? 6 : this.pen.vib(1, 100, 0, this.penNow()) ? 5 : 0; // 笔：振一下“确认”，录音或冷却时回 CONFLICT
    }
    this.onReport?.(2, this.frame(EVT.ACK, r));
  }
  config(b) {
    const op = b[1]; let code = 0, penReply = false;
    // 同 link_app.c：不归这一档管的操作码不回复，只在日志里说一声。E24 形态就是这样对待 0x1A–0x1D 的
    if (op < OP.GET || op > this.maxOp) { this.onLine?.(`W (${this.now()}) e24: 配置操作 0x${op.toString(16).toUpperCase().padStart(2, '0')} 本档不支持`); return; }
    if (get32(b, 4) !== this.session) code = 2;
    else if (op >= OP.PEN) { code = this.penOp(op, b.slice(12, 28)); penReply = code !== 3; }
    else if (op === OP.SET) {
      const next = decodeCfg(b.slice(12, 28));
      if (cfgProblems(next).length) code = 3;
      else {
        const moved = next.axisSrc.join() !== this.cfg.axisSrc.join() || next.axisNeg !== this.cfg.axisNeg;
        this.cfg = next; if (moved) this.calibrate();
      }
    } else if (op === OP.DEFAULTS) this.cfg = { ...DEFAULT_CFG };
    else if (op === OP.CAL) this.calibrate();
    else if (op === OP.TEL) { this.tel = b[12] === 1; this.onLine?.(`I (${this.now()}) e24: 遥测 ${this.tel ? '开' : '关'}`); }
    else if (op === OP.MIC_TEST || op === OP.TONE) code = this.audioOp(op, b);
    const o = new Uint8Array(32);
    o[0] = 1; o[1] = op | 0x80; o[2] = code; o[3] = this.state; put32(o, 4, this.session); o.set(b.slice(8, 12), 8); o.set(penReply ? (op === OP.TIP ? this.pen.tip.status() : this.pen.status()) : op >= OP.AUDIO && op <= OP.TONE ? this.audioStatus() : encodeCfg(this.cfg), 12); o[28] = this.tel ? 1 : 0;
    const c = crc16(o, 30); o[30] = c & 0xff; o[31] = c >> 8;
    this.onReport?.(3, o);
    if (parseReply(o) === null) throw new Error('sim 回复自检失败');
  }
  // 校验规则同 devcfg.c；不合格回 3，回复里放的是指向参数而不是笔状态（固件也是这样）
  penOp(op, pl) {
    const t = this.penNow();
    this.pen.tick(t);
    if (op === OP.PEN) return zero(pl, 0, 16) ? 0 : 3;
    if (op === OP.TIP) {
      let ok = pl[0] < 5 && zero(pl, 8, 16);
      if (ok && pl[0] === 2) ok = !pl[1] && tipLevelProblems(pl[2] | (pl[3] << 8), pl[4] | (pl[5] << 8), pl[6] | (pl[7] << 8)).length === 0;
      else if (ok && pl[0] === 3) ok = pl[1] < 3 && pl[2] <= 1 && zero(pl, 3, 8);
      else if (ok) ok = zero(pl, 1, 8);
      return ok ? this.pen.tip.config(pl) : 3;
    }
    if (op === OP.VIB) {
      if (String.fromCharCode(...pl.slice(0, 4)) !== 'VIB!' || !zero(pl, 7, 16) || pl[4] < 1 || pl[4] >= HAP_SEGS.length || pl[5] < 1 || pl[5] > 100 || pl[6] > 2) return 3;
      return this.pen.vib(pl[4], pl[5], pl[6], t);
    }
    const hold = pl[5] | (pl[6] << 8);
    let ok = pl[0] <= 2 && hold <= 60000 && zero(pl, 7, 16);
    if (ok && pl[0] === 0) ok = zero(pl, 1, 7);
    if (ok && pl[0] === 1) ok = pl[1] < LED_FX.length && zero(pl, 2, 5);
    if (ok && pl[0] === 2) ok = pl[1] === 0;
    return ok ? this.pen.setLed(pl[0], pl[1], [...pl.slice(2, 5)], hold, t) : 3;
  }
  audioOp(op, b) {
    const t = this.now();
    if (this.rec || t < this.testUntil || t < this.toneUntil) return 5;
    if (op === OP.MIC_TEST) { this.testRms = this.loud ? -32 : -58; this.loud = false; this.testValid = false; this.testUntil = t + 1100 / this.speed; return 0; }
    this.toneUntil = t + (b[18] | (b[19] << 8)) / this.speed;
    return 0;
  }
  audioStatus() {
    const t = this.now(), testing = t < this.testUntil, tone = t < this.toneUntil;
    if (!testing && this.testUntil) this.testValid = true;
    const o = new Uint8Array(16), rms = this.testRms, c = (v) => Math.round(v * 100) & 0xffff;
    o[0] = (testing || tone || this.rec ? 1 : 0) | (this.micReady ? 2 : 0) | (testing ? 4 : 0) | (this.testValid ? 8 : 0) | (tone ? 16 : 0) | (tone ? 32 : 0) | (this.streaming ? 64 : 0);
    if (this.testValid) { o[1] = 99; o[4] = c(rms) & 0xff; o[5] = c(rms) >> 8; o[6] = c(rms + 14) & 0xff; o[7] = c(rms + 14) >> 8; put32(o, 8, 32000); }
    return o;
  }
  clap() { this.loud = true; } // 下一次自检当作有人拍手
  // 替代浏览器取流：闸门关时全零，开时给一段信号。
  capture() {
    const cap = { onBlock: null, close: async () => { clearInterval(timer); this.streaming = false; } };
    this.streaming = true;
    let ph = 0;
    const timer = setInterval(() => {
      const b = new Float32Array(800);
      if (this.micReady) for (let i = 0; i < b.length; i++) b[i] = 0.1 * Math.sin((ph += 0.3));
      cap.onBlock?.(b);
    }, 50 / this.speed);
    return cap;
  }
  calibrate() { this.state = 1; this.calUntil = this.now() + 1200 / this.speed; }
  // 向导每一步对应的手上动作
  act(id) {
    const hold = 2000 / this.speed;
    if (id === 'flat' || id === 'rest') { this.up = [0, 0, 1]; this.rate = [0, 0, 0]; }
    if (id === 'noseUp') { this.up = [0, 1, 0]; this.rate = [0, 0, 0]; }
    if (id === 'right') { this.up = [0, 0, 1]; this.spin([0, 0, -30 * this.speed], hold / 2); }
    if (id === 'up') { this.up = [0, 0, 1]; this.spin([30 * this.speed, 0, 0], hold / 2); }
  }
  spin(rate, ms) { this.rate = rate; this.rateUntil = this.now() + ms; }
  // 把屏幕上的拖动当作手腕转动：右拖 = 向右转，下拖 = 向下压。
  drag(dx, dy) { this.spin([-dy * 6, 0, -dx * 6], 60); }
  tick() {
    const t = this.now(), dt = 0.01;
    if (this.state === 1 && t >= this.calUntil) { this.state = 2; this.onLine?.(`I (${t}) e24: 陀螺仪已校准`); }
    if (this.rateUntil && t >= this.rateUntil) { this.rate = [0, 0, 0]; this.rateUntil = 0; }
    if (this.owner === 1 && t - this.lease > 750) { this.owner = 0; this.connected = false; this.rec = false; this.onReport?.(2, this.frame(EVT.OWNER, 0)); }
    this.pen?.tick(this.penNow());
    if (this.micReady !== this.wasReady) { this.wasReady = this.micReady; this.onReport?.(2, this.frame(EVT.MIC, this.wasReady ? 2 : 0)); }
    const g = this.toSensor(this.rate).map((v, i) => v + [0.4, -0.3, 0.2][i] + (Math.random() - 0.5) * 0.3);
    const a = this.toSensor(this.up).map((v) => v + (Math.random() - 0.5) * 0.01);
    const w = this.estimate(this.toSensor(this.rate));
    const active = this.state === 2, h = active ? -w[2] : 0, vv = active ? -w[0] : 0;
    const dead = Math.hypot(h, vv) < this.cfg.deadzone;
    const k = dead ? 0 : this.cfg.sens * dt;
    this.residual[0] += h * k * (this.cfg.invertX ? -1 : 1); this.residual[1] += vv * k * (this.cfg.invertY ? -1 : 1);
    const dx = Math.trunc(this.residual[0]), dy = Math.trunc(this.residual[1]);
    this.residual[0] -= dx; this.residual[1] -= dy;
    if ((dx || dy) && this.owner === 1) this.onReport?.(2, this.frame(EVT.MOTION, 0, (b) => { b[20] = dx & 0xff; b[21] = (dx >> 8) & 0xff; b[22] = dy & 0xff; b[23] = (dy >> 8) & 0xff; }));
    if (this.tel) {
      const f = (v) => v.map((x) => x.toFixed(2)).join(','), fa = (v) => v.map((x) => x.toFixed(3)).join(',');
      const tp = this.maxOp === OP.TIP ? this.pen.tip : null, tipTel = tp ? `,"p":${tp.pressure},"pd":${tp.down ? 1 : 0},"pmv":${tp.rawMv}` : ''; // 同固件 imu 行的 p / pd / pmv
      this.onLine?.(`{"v":1,"type":"imu","t":${Math.round(this.simT = (this.simT ?? 0) + 10)},"dt":0.0050,"g":[${f(g)}],"a":[${fa(a)}],"h":${h.toFixed(2)},"vv":${vv.toFixed(2)},"dx":${dx},"dy":${dy},"bias":[0.40,-0.30,0.20],"cal":${this.state},"still":${this.rate.some(Boolean) ? 0 : 1}${tipTel}}`);
    }
  }
  start() {
    this.timers = [setInterval(() => this.status(), 100), setInterval(() => this.tick(), 10 / this.speed)];
  }
  stop() { this.timers.forEach(clearInterval); this.timers = []; }
}
