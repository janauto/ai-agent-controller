// AI 笔面板的逻辑：探测、轮询、试振动、设状态灯。不碰页面，虚拟笔、实物和全链路模拟器走同一份代码。
// 收发全部经 ConfigClient 的请求队列：一次一帧，轮询等上一帧有了结果才排下一帧，不会在队列里越积越多。
import { LED_STATE_TEXT, LED_FORCE_TEXT } from './devcfg.js';

export const PEN_POLL_MS = 2500;          // 平时多久读一次
export const PEN_FAST_MS = 300;           // 振动播放 / 冷却期间读得勤一点，好看到状态回落
export const PEN_PROBE_TIMEOUT_MS = 400;  // E24 固件对 0x1A 不回复：探测最多占队列这么久，而且每次连接只占一次
export const PEN_LOST_AFTER = 3;          // 连续几次读不到就停止轮询
export const NOT_PEN = '当前设备不是 AI 笔，或固件不支持';

export class PenPanel {
  // phase：off 未开始 / probing 探测中 / ready 是 AI 笔 / unsupported 不是或不支持 / lost 读着读着读不到了
  constructor({ client, onChange, isHidden = () => false, pollMs = PEN_POLL_MS, fastMs = PEN_FAST_MS, probeTimeoutMs = PEN_PROBE_TIMEOUT_MS }) {
    Object.assign(this, { client, onChange, isHidden, pollMs, fastMs, probeTimeoutMs });
    this.phase = 'off'; this.pen = null; this.reason = ''; this.error = ''; this.fails = 0;
    this.gen = 0; this.timer = null; this.reading = false; this.acting = false; this.paused = false; this.recheckAt = 0;
  }
  emit() { this.onChange?.(this); }
  // 连上并读到指向参数之后调用；“重新检测”也走这里
  async start() {
    const gen = ++this.gen;
    clearTimeout(this.timer);
    Object.assign(this, { phase: 'probing', pen: null, reason: '', error: '', fails: 0, paused: false, recheckAt: 0 });
    this.emit();
    try {
      const r = await this.client.pen({ timeoutMs: this.probeTimeoutMs });
      if (gen !== this.gen) return;
      this.pen = r.pen; this.phase = 'ready';
      this.schedule();
    } catch (err) {
      if (gen !== this.gen) return;
      this.phase = 'unsupported'; this.reason = err.message;
    }
    this.emit();
  }
  stop() { this.gen++; clearTimeout(this.timer); this.timer = null; this.phase = 'off'; this.pen = null; this.error = ''; this.emit(); }
  get busy() { return !!this.pen && (this.pen.vibActive || this.pen.vibCooldown); }
  schedule(ms) {
    clearTimeout(this.timer);
    if (this.phase !== 'ready') return;
    ms ??= this.busy ? this.fastMs : this.pollMs;
    if (this.recheckAt) { // 限时的灯：到期那一刻补读一次，看它回没回自动
      const left = this.recheckAt - Date.now();
      if (left <= 0) this.recheckAt = 0; else ms = Math.min(ms, left);
    }
    this.timer = setTimeout(() => this.poll(), ms);
  }
  async poll() {
    if (this.phase !== 'ready' || this.reading) return;
    if (this.isHidden()) { this.paused = true; return; } // 页面不可见：停，等 wake()
    const gen = this.gen;
    this.reading = true;
    try {
      const r = await this.client.pen();
      if (gen !== this.gen) return;
      this.pen = r.pen; this.fails = 0;
    } catch (err) {
      if (gen !== this.gen) return;
      if (++this.fails >= PEN_LOST_AFTER) { this.phase = 'lost'; this.reason = err.message; }
    } finally { this.reading = false; }
    this.schedule();
    this.emit();
  }
  // 页面回到前台
  wake() { if (this.phase === 'ready' && this.paused) { this.paused = false; this.poll(); } }
  refresh() { this.schedule(0); }
  async act(send) {
    if (this.phase !== 'ready' || this.acting) return false;
    const gen = this.gen;
    this.acting = true; this.emit();
    let ok = false;
    try {
      const r = await send();
      if (gen === this.gen) { this.pen = r.pen; this.error = ''; ok = true; }
    } catch (err) {
      if (gen === this.gen) {
        this.error = err.message;
        if (err.code === 5 && err.reply?.pen) this.pen = err.reply.pen; // “忙”的回复里带着有效的笔状态（比如冷却中）
      }
    } finally { this.acting = false; }
    if (gen === this.gen) this.emit();
    return ok;
  }
  async vib(pattern, strength, mode = 0) {
    const ok = await this.act(() => this.client.vib(pattern, strength, mode));
    this.schedule(this.fastMs);
    return ok;
  }
  async led(mode, state = 0, rgb = [0, 0, 0], holdMs = 0) {
    const ok = await this.act(() => this.client.led(mode, state, rgb, holdMs));
    // 这条回复里的 R/G/B 还是上一轮的（固件每 10 ms 刷一次灯），所以很快再读一次；限时保持的，到期后还要再读一次
    if (ok) this.recheckAt = holdMs ? Date.now() + holdMs + 150 : 0;
    this.schedule(this.fastMs);
    return ok;
  }
}

// ---------- 显示文案：纯函数 ----------
export function battView(p) {
  const usb = p.vbus ? '已插（VBUS 存在）' : '未检测到 USB 供电';
  const note = p.adcCalibrated ? '' : 'ADC 没有校准数据，电压是线性估算，仅供参考。';
  if (!p.valid) return { volts: '—', percent: '—', bar: 0, usb, note, warn: p.absent ? '读数过低：没接电池，或分压 / ADC 有问题。' : '电量读数无效。', cls: 'warn' };
  const warn = p.cutoff ? '电量已到关机门限，设备即将进入深睡保护，请插 USB 充电。' : p.low ? '电量低，请充电。' : '';
  return { volts: `${(p.mv / 1000).toFixed(2)} V`, percent: `约 ${p.percent}%`, bar: p.percent, usb, note, warn, cls: warn ? 'bad' : '' };
}
export function vibView(p) {
  if (!p.vibOk) return { text: '不可用（初始化失败，马达保持关）', cls: 'bad' };
  const drive = p.vibLra ? '线性马达（LRA 方波）' : '转子马达（ERM 直流）';
  const tail = p.vibLimitFired ? '；驱动层硬时限动作过' : '';
  if (p.vibCooldown) return { text: `冷却中：刚触发连续通电上限，稍后再试${tail}`, cls: 'warn' };
  if (p.vibActive) return { text: `播放中 · ${drive} · 当前强度 ${p.vibLevel}%${tail}`, cls: 'ok' };
  return { text: `空闲 · 最近一次按${drive}驱动${tail}`, cls: p.vibLimitFired ? 'warn' : '' };
}
export function ledView(p) {
  const [r, g, b] = p.rgb, force = LED_FORCE_TEXT[p.ledForce] ?? `方式 ${p.ledForce}`;
  const what = p.ledForce === 2 ? '自选颜色' : LED_STATE_TEXT[p.ledState] ?? `状态 ${p.ledState}`;
  return { text: `${what} · ${force} · R/G/B ${r}/${g}/${b}（已含亮度上限）`, css: `rgb(${r},${g},${b})` };
}
export const hexToRgb = (hex) => { const m = /^#?([0-9a-f]{6})$/i.exec(hex); if (!m) throw new Error('颜色格式不对'); const v = parseInt(m[1], 16); return [v >> 16, (v >> 8) & 0xff, v & 0xff]; };
