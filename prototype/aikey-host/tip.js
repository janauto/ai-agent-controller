// 「书写 / 笔尖压感」的逻辑：探测 0x1D、轮询状态、归零、设模式、设阈值与量程、保存；外加笔迹预览的数据。
// 不碰页面，虚拟笔、实物和全链路模拟器走同一份代码。收发全部经 ConfigClient 的请求队列，一次一帧。
// 实时压力有两个来源：CDC 遥测 imu 行里的 p / pd / pmv（100 Hz，有就优先用），和 0x1D 读状态的回复（没接串口时靠它）。
import { TIP_PRESSURE_MAX } from './devcfg.js';

export const TIP_LIVE_MS = 200;           // 霍尔上着电、又没有遥测时多久读一次
export const TIP_TEL_MS = 1000;           // 有遥测时只为标志位、基线、噪声读，慢一点
export const TIP_IDLE_MS = 2500;          // 书写模式关着时
export const TIP_TEL_FRESH_MS = 500;      // 遥测多久没来就不再信它
export const TIP_PROBE_TIMEOUT_MS = 400;  // 没有笔尖压感的旧 P1 固件对 0x1D 不回复：探测最多占队列这么久，每次连接一次
export const TIP_LOST_AFTER = 3;
export const NO_TIP = '这个固件没有笔尖压感';

const cfgKey = (t) => [t.mode, t.haptic, t.downThr, t.upThr, t.fullScaleMv].join('/');

export class TipPanel {
  // phase：off / probing / ready / unsupported（0x1D 没回复或不认）/ lost
  constructor({ client, onChange, isHidden = () => false, liveMs = TIP_LIVE_MS, telMs = TIP_TEL_MS, idleMs = TIP_IDLE_MS, probeTimeoutMs = TIP_PROBE_TIMEOUT_MS }) {
    Object.assign(this, { client, onChange, isHidden, liveMs, telMs, idleMs, probeTimeoutMs });
    this.phase = 'off'; this.tip = null; this.reason = ''; this.error = ''; this.fails = 0; this.savedKey = '';
    this.gen = 0; this.timer = null; this.reading = false; this.acting = false; this.paused = false; this.tel = null;
  }
  emit() { this.onChange?.(this); }
  async start() {
    const gen = ++this.gen;
    clearTimeout(this.timer);
    Object.assign(this, { phase: 'probing', tip: null, reason: '', error: '', fails: 0, paused: false, tel: null });
    this.emit();
    try {
      const r = await this.client.tip({ timeoutMs: this.probeTimeoutMs });
      if (gen !== this.gen) return;
      this.tip = r.tip; this.phase = 'ready';
      this.savedKey = cfgKey(r.tip); // 设备不告诉我们 NVS 里存的是什么：把连上时的配置当作“已保存”的基准
      this.schedule();
    } catch (err) {
      if (gen !== this.gen) return;
      this.phase = 'unsupported'; this.reason = err.message;
    }
    this.emit();
  }
  stop() { this.gen++; clearTimeout(this.timer); this.timer = null; Object.assign(this, { phase: 'off', tip: null, error: '', tel: null }); this.emit(); }
  get telFresh() { return !!this.tel && Date.now() - this.tel.at <= TIP_TEL_FRESH_MS; }
  // 这一刻的压力、落笔、读数：遥测新鲜就用遥测，否则用最近一次读状态
  get live() {
    if (!this.tip) return null;
    const s = this.telFresh && this.tip.powered ? this.tel : this.tip;
    return { pressure: s.pressure, down: s.down, rawMv: s.rawMv, source: s === this.tip ? 'poll' : 'tel' };
  }
  get unsaved() { return !!this.tip && cfgKey(this.tip) !== this.savedKey; }
  // 遥测 imu 行。没有 p 字段的（E24、旧固件）不理
  feed(d) {
    if (this.phase !== 'ready' || !Number.isFinite(d?.p)) return;
    this.tel = { pressure: d.p, down: !!d.pd, rawMv: d.pmv ?? 0, at: Date.now() };
  }
  schedule(ms) {
    clearTimeout(this.timer);
    if (this.phase !== 'ready') return;
    const t = this.tip;
    ms ??= !t.powered ? this.idleMs : !t.zeroed || !this.telFresh ? this.liveMs : this.telMs;
    this.timer = setTimeout(() => this.poll(), ms);
  }
  async poll() {
    if (this.phase !== 'ready' || this.reading) return;
    if (this.isHidden()) { this.paused = true; return; }
    const gen = this.gen;
    this.reading = true;
    try {
      const r = await this.client.tip();
      if (gen !== this.gen) return;
      this.tip = r.tip; this.fails = 0;
    } catch (err) {
      if (gen !== this.gen) return;
      if (++this.fails >= TIP_LOST_AFTER) { this.phase = 'lost'; this.reason = err.message; }
    } finally { this.reading = false; }
    this.schedule();
    this.emit();
  }
  wake() { if (this.phase === 'ready' && this.paused) { this.paused = false; this.poll(); } }
  async act(send) {
    if (this.phase !== 'ready' || this.acting) return false;
    const gen = this.gen;
    this.acting = true; this.emit();
    let ok = false;
    try {
      const r = await send();
      if (gen === this.gen) { this.tip = r.tip; this.error = ''; ok = true; }
    } catch (err) {
      if (gen === this.gen) {
        this.error = err.message;
        if ((err.code === 4 || err.code === 6) && err.reply?.tip) this.tip = err.reply.tip; // 这两种回复里带着有效的笔尖状态
      }
    } finally { this.acting = false; }
    if (gen === this.gen) { this.schedule(this.liveMs); this.emit(); }
    return ok;
  }
  // 归零：回复马上回来，但零点要再等约 0.3 秒，期间靠轮询看“已归零”
  zero() { return this.act(() => this.client.tipZero()); }
  setMode(mode, haptic) { return this.act(() => this.client.tipMode(mode, haptic)); }
  setLevels(down, up, fullScaleMv) { return this.act(() => this.client.tipLevels(down, up, fullScaleMv)); }
  async save() {
    const ok = await this.act(() => this.client.tipSave());
    if (ok) { this.savedKey = cfgKey(this.tip); this.emit(); }
    return ok;
  }
}

// ---------- 显示：纯函数 ----------
// t = 最近一次 0x1D 状态；live = 这一刻的压力 / 落笔 / 读数（默认就用 t）
export function tipView(t, live = t) {
  const flags = [];
  if (!t.driverOk) flags.push({ text: '驱动异常：压感 ADC 初始化失败', cls: 'bad' });
  if (!t.powered) flags.push({ text: t.mode === 0 ? '霍尔未上电（书写模式关）' : '霍尔未上电', cls: 'warn' });
  else {
    if (!t.zeroed) flags.push({ text: '未归零：让笔尖悬空别碰，约 0.3 秒', cls: 'warn' });
    if (t.saturated) flags.push({ text: '饱和：霍尔输出到头，查供电、焊接和磁铁位置', cls: 'bad' });
    flags.push(t.stable ? { text: '读数稳定', cls: 'ok' } : { text: '读数不稳定', cls: '' });
  }
  if (t.haptic) flags.push({ text: '落笔振动开', cls: '' });
  if (t.rezeroCount) flags.push({ text: `卡滞保护触发过 ${t.rezeroCount} 次`, cls: 'warn' });
  const ready = t.powered && t.zeroed, pressure = ready ? live.pressure : 0, pct = (v) => Math.min(100, (v / TIP_PRESSURE_MAX) * 100);
  const offset = live.rawMv - t.baselineMv;
  return {
    flags, ready, pressure,
    state: !t.powered ? '未上电' : !t.zeroed ? '归零中' : live.down ? '落笔' : '抬笔',
    stateCls: !ready ? 'warn' : live.down ? 'ok' : '',
    bar: pct(pressure), downMark: pct(t.downThr), upMark: pct(t.upThr),
    raw: t.powered ? `${live.rawMv} mV` : '—', baseline: t.zeroed ? `${t.baselineMv} mV` : '—',
    offset: ready ? `${offset > 0 ? '+' : ''}${offset} mV` : '—', noise: t.powered ? `${t.noiseMv} mV` : '—',
  };
}

// ---------- 笔迹预览：落笔期间按压力定线宽。坐标是画布的 0–1 归一化值，线宽是 CSS 像素 ----------
export const inkWidth = (pressure) => 0.6 + (Math.min(Math.max(pressure, 0), TIP_PRESSURE_MAX) / TIP_PRESSURE_MAX) * 7.4;
export class Ink {
  constructor(max = 4000) { this.max = max; this.segs = []; this.last = null; }
  // 每来一个位置或压力更新调一次；down 为假就断笔。返回新加的那一段（没有就是 null）
  point(x, y, pressure, down) {
    if (!down) { this.last = null; return null; }
    const from = this.last ?? { x, y };
    if (this.last && from.x === x && from.y === y) return null; // 原地不动不重复画
    const seg = { x0: from.x, y0: from.y, x1: x, y1: y, w: inkWidth(pressure) };
    this.segs.push(seg); if (this.segs.length > this.max) this.segs.shift();
    this.last = { x, y };
    return seg;
  }
  clear() { this.segs = []; this.last = null; }
}
