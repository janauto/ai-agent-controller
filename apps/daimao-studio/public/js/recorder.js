// 按住说话的录音器（改编自 11-18 版网页上位机 recorder.js）。
// 和旧版的区别：
//   - 不再只认板载麦：用哪个麦由 mic.js 的 pickMic 决定，这里只管按给定 deviceId 开麦；
//   - 去掉自动切句（VAD），只做按住说话；
//   - stop() 直接交出 16 kHz 单声道 PCM16 WAV 的 base64，前端编码，服务端拿去就能识别；
//   - 按住不足 350 ms 视为误触，返回 null。
// 语音处理全关：降噪和自动增益会把手柄闸门关着时的全零搞乱，也会吃掉轻声。
// 浏览器相关的东西只在函数里用，模块顶层不碰 window/navigator，所以 Node 能直接 import 来测纯函数。

export const TARGET_SAMPLE_RATE = 16000;
export const MIN_RECORD_MS = 350;
// 键卡住、忘了松开时的保险：超过 3 分钟的部分不再收（识别接口也吃不下太长的）
export const MAX_RECORD_MS = 180000;

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// 最多等 ms 毫秒；到点就不等了（计时器会清掉，不拖住页面）
function settleWithin(promise, ms) {
  let id = null;
  const timeout = new Promise((resolve) => { id = setTimeout(resolve, ms); });
  return Promise.race([Promise.resolve(promise).catch(() => {}), timeout]).finally(() => clearTimeout(id));
}

// ───────────────────────── 纯函数（Node 下可测） ─────────────────────────

export function concatFloat32(blocks) {
  const total = (blocks || []).reduce((n, b) => n + b.length, 0);
  const out = new Float32Array(total);
  let offset = 0;
  for (const b of blocks || []) { out.set(b, offset); offset += b.length; }
  return out;
}

// 重采样。降采样时每个输出点取对应输入区间的加权平均（简单低通，防止高频折叠成杂音）；
// 升采样用线性插值。采样率相同就原样复制一份。
export function resample(samples, fromRate, toRate) {
  const input = samples instanceof Float32Array ? samples : Float32Array.from(samples || []);
  if (!(fromRate > 0) || !(toRate > 0)) throw new Error('采样率无效');
  if (fromRate === toRate) return input.slice();
  const ratio = fromRate / toRate;
  const outLength = Math.floor(input.length / ratio);
  const out = new Float32Array(outLength);
  if (ratio > 1) {
    for (let i = 0; i < outLength; i += 1) {
      const start = i * ratio;
      const end = start + ratio;
      const first = Math.floor(start);
      const last = Math.min(input.length, Math.ceil(end));
      let sum = 0;
      let weight = 0;
      for (let j = first; j < last; j += 1) {
        const overlap = Math.min(j + 1, end) - Math.max(j, start);
        if (overlap > 0) { sum += input[j] * overlap; weight += overlap; }
      }
      out[i] = weight ? sum / weight : 0;
    }
  } else {
    for (let i = 0; i < outLength; i += 1) {
      const pos = i * ratio;
      const j = Math.floor(pos);
      const frac = pos - j;
      const a = input[j] ?? 0;
      const b = j + 1 < input.length ? input[j + 1] : a;
      out[i] = a + (b - a) * frac;
    }
  }
  return out;
}

// Float32（-1..1）→ 16 bit 整数，越界的削顶
export function floatToPcm16(samples) {
  const out = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i += 1) {
    const v = Math.max(-1, Math.min(1, samples[i] || 0));
    out[i] = Math.round(v < 0 ? v * 0x8000 : v * 0x7fff);
  }
  return out;
}

function writeAscii(view, offset, text) {
  for (let i = 0; i < text.length; i += 1) view.setUint8(offset + i, text.charCodeAt(i));
}

// 单声道 Float32 → 完整 WAV 文件字节（44 字节头 + 小端 PCM16）
export function encodeWav(samples, sampleRate = TARGET_SAMPLE_RATE) {
  if (!Number.isInteger(sampleRate) || sampleRate <= 0) throw new Error('采样率无效');
  const pcm = samples instanceof Int16Array ? samples : floatToPcm16(samples);
  const dataBytes = pcm.length * 2;
  const view = new DataView(new ArrayBuffer(44 + dataBytes));
  writeAscii(view, 0, 'RIFF');
  view.setUint32(4, 36 + dataBytes, true);
  writeAscii(view, 8, 'WAVE');
  writeAscii(view, 12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // 单声道
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeAscii(view, 36, 'data');
  view.setUint32(40, dataBytes, true);
  for (let i = 0; i < pcm.length; i += 1) view.setInt16(44 + i * 2, pcm[i], true);
  return new Uint8Array(view.buffer);
}

// 分块转 base64：一口气 String.fromCharCode(...bytes) 几秒的录音就会爆栈
export function bytesToBase64(bytes) {
  const u8 = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const CHUNK = 0x8000;
  let binary = '';
  for (let i = 0; i < u8.length; i += CHUNK) {
    binary += String.fromCharCode.apply(null, u8.subarray(i, i + CHUNK));
  }
  return btoa(binary);
}

export function rms(block) {
  let sum = 0;
  for (let i = 0; i < block.length; i += 1) sum += block[i] * block[i];
  return Math.sqrt(sum / Math.max(1, block.length));
}

// 电平给界面画波形：按分贝映射到 0..1（-60 dB 以下算 0，0 dB 算 1），轻声也看得见在动
export function levelFromRms(value) {
  if (!(value > 1e-5)) return 0;
  const db = 20 * Math.log10(value);
  return Math.max(0, Math.min(1, (db + 60) / 60));
}

// 一次录音的全部采样块 → 交给识别接口的东西。不足 minMs 返回 null（误触）。
export function buildRecording(blocks, captureRate, { minMs = MIN_RECORD_MS, targetRate = TARGET_SAMPLE_RATE } = {}) {
  const merged = concatFloat32(blocks);
  if (!(captureRate > 0)) return null;
  const durationMs = Math.round((merged.length / captureRate) * 1000);
  if (durationMs < minMs) return null;
  const samples = captureRate === targetRate ? merged : resample(merged, captureRate, targetRate);
  let peak = 0;
  for (let i = 0; i < samples.length; i += 1) {
    const a = Math.abs(samples[i]);
    if (a > peak) peak = a;
  }
  return {
    wavBase64: bytesToBase64(encodeWav(samples, targetRate)),
    durationMs,
    sampleRate: targetRate,
    // 额外给的：整段最大振幅（0..1）。接近 0 说明录到的是静音，多半是手柄麦闸门没开
    peak: Math.round(Math.min(1, peak) * 10000) / 10000, // 浏览器内部重采样可能略微过冲，封顶 1
  };
}

// 浏览器抛的英文错误 → 中文大白话
export function micErrorMessage(err) {
  const name = err?.name || '';
  if (name === 'NotAllowedError' || name === 'SecurityError' || name === 'PermissionDeniedError') {
    // 启动器用 --app 全屏窗口打开工作台，没有地址栏，所以要写菜单栏里能照着点的路径
    return '麦克风权限被拒绝：把鼠标移到屏幕顶部，点菜单栏「Chrome → 设置 → 隐私和安全 → 网站设置 → 麦克风」，在「不允许使用」里找到 127.0.0.1，改成允许后按 ⌘R 刷新；如果是系统拦的，去「系统设置 → 隐私与安全性 → 麦克风」给 Chrome 打开';
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError' || name === 'OverconstrainedError') {
    return '没找到可用的麦克风：插上手柄或耳机麦再试';
  }
  if (name === 'NotReadableError' || name === 'TrackStartError' || name === 'AbortError') {
    return '麦克风打不开：可能正被别的程序占着，关掉它再试';
  }
  return '麦克风打不开：' + (err?.message || '原因不明');
}

// ───────────────────────── 浏览器部分 ─────────────────────────

const AUDIO_CONSTRAINTS = {
  echoCancellation: false,
  noiseSuppression: false,
  autoGainControl: false,
  channelCount: 1,
};

// 默认不弹权限框：页面一打开就要麦克风会吓人。需要设备名时再传 requestPermission: true。
export async function listMics({ requestPermission = false } = {}) {
  const md = globalThis.navigator?.mediaDevices;
  if (!md?.enumerateDevices) return [];
  let list = await md.enumerateDevices();
  const unnamed = !list.some((d) => d.kind === 'audioinput' && d.label);
  if (unnamed && requestPermission) {
    let stream;
    try {
      stream = await md.getUserMedia({ audio: true });
    } catch (err) {
      throw new Error(micErrorMessage(err));
    }
    stream.getTracks().forEach((t) => t.stop());
    list = await md.enumerateDevices();
  }
  return list.filter((d) => d.kind === 'audioinput');
}

// 插拔麦克风时通知（返回取消订阅的函数）
export function watchMics(fn) {
  const md = globalThis.navigator?.mediaDevices;
  if (!md?.addEventListener) return () => {};
  const handler = () => { listMics().then(fn, () => {}); };
  md.addEventListener('devicechange', handler);
  return () => md.removeEventListener('devicechange', handler);
}

function stopStream(stream) {
  try { stream?.getTracks().forEach((t) => t.stop()); } catch { /* 已经停了 */ }
}

async function closeContext(ctx) {
  try { await ctx?.close(); } catch { /* 已经关了 */ }
}

const CANCELLED = Object.freeze({ label: '', sampleRate: 0, cancelled: true });

export class Recorder {
  // 额外可选项：tailMs（松开后多录一小截，免得最后一个字被切掉）；mediaDevices / AudioContextClass 给测试注入
  constructor({ onLevel, tailMs = 120, mediaDevices, AudioContextClass } = {}) {
    this.onLevel = onLevel;
    this.tailMs = tailMs;
    this.mediaDevices = mediaDevices;
    this.AudioContextClass = AudioContextClass;
    this.ctx = null;
    this.stream = null;
    this.src = null;
    this.proc = null;
    this.sink = null;
    this.blocks = [];
    this.samples = 0;
    this.info = null;
    this.starting = null;
    this.stopping = null;
    this.abortStart = false;
    this.generation = 0;
  }

  // 开麦途中（还在等权限 / 等设备）也算 running：此时松键或取消都会把它收掉
  get running() { return !!(this.starting || this.ctx); }

  async start({ deviceId = '' } = {}) {
    if (this.ctx) return this.info;
    if (this.starting) return this.starting;
    this.abortStart = false;
    this.starting = this.open(deviceId).finally(() => { this.starting = null; });
    return this.starting;
  }

  async open(deviceId) {
    const md = this.mediaDevices ?? globalThis.navigator?.mediaDevices;
    if (!md?.getUserMedia) {
      throw new Error('这个页面拿不到麦克风：请用桌面版 Chrome 打开 http://127.0.0.1 开头的地址');
    }
    let stream;
    try {
      stream = await md.getUserMedia({ audio: deviceId ? { ...AUDIO_CONSTRAINTS, deviceId: { exact: deviceId } } : { ...AUDIO_CONSTRAINTS } });
    } catch (err) {
      if (!deviceId || !['OverconstrainedError', 'NotFoundError'].includes(err?.name)) throw new Error(micErrorMessage(err));
      // 设置里选的麦拔掉了：退回系统默认麦。返回的 label 会告诉上层实际用的是哪个
      try {
        stream = await md.getUserMedia({ audio: { ...AUDIO_CONSTRAINTS } });
      } catch (err2) {
        throw new Error(micErrorMessage(err2));
      }
    }
    if (this.abortStart) { stopStream(stream); return CANCELLED; }
    const track = stream.getAudioTracks()[0];
    const label = track?.label || '';

    const AC = this.AudioContextClass ?? globalThis.AudioContext ?? globalThis.webkitAudioContext;
    if (!AC) { stopStream(stream); throw new Error('这个浏览器不支持录音（没有 AudioContext）'); }
    let ctx = null;
    let src = null;
    try {
      ctx = new AC({ sampleRate: TARGET_SAMPLE_RATE });
      src = ctx.createMediaStreamSource(stream);
    } catch {
      // 有的浏览器不许「16k 的上下文」接「48k 的麦克风」：改用设备原生采样率，停的时候再重采样
      await closeContext(ctx);
      try {
        ctx = new AC();
        src = ctx.createMediaStreamSource(stream);
      } catch (err) {
        stopStream(stream);
        await closeContext(ctx);
        throw new Error('音频没启动：' + (err?.message || '原因不明'));
      }
    }
    // resume() 在没有用户手势 / 没有音频输出设备时可能一直不返回：别把界面卡在「正在开麦」
    await settleWithin(ctx.resume?.(), 1500);
    if (ctx.state !== 'running') {
      const state = ctx.state;
      stopStream(stream);
      await closeContext(ctx);
      throw new Error('音频没启动（' + state + '）：在页面上点一下再按说话');
    }
    if (this.abortStart) { stopStream(stream); await closeContext(ctx); return CANCELLED; }

    const proc = ctx.createScriptProcessor(1024, 1, 1);
    const sink = ctx.createGain();
    sink.gain.value = 0; // 不外放，免得啸叫；但必须接到 destination，处理节点才会跑
    const rate = ctx.sampleRate;
    const maxSamples = Math.round((MAX_RECORD_MS / 1000) * rate);
    this.blocks = [];
    this.samples = 0;
    proc.onaudioprocess = (e) => {
      const block = new Float32Array(e.inputBuffer.getChannelData(0));
      if (this.samples < maxSamples) {
        this.blocks.push(block);
        this.samples += block.length;
      }
      this.onLevel?.(levelFromRms(rms(block)));
    };
    src.connect(proc);
    proc.connect(sink);
    sink.connect(ctx.destination);
    Object.assign(this, { ctx, stream, src, proc, sink });
    this.generation += 1;
    this.info = { label, sampleRate: rate };
    return this.info;
  }

  // 松开按键：交出 WAV。不足 350 ms、或开麦途中就松开 → null
  async stop() {
    if (this.starting) {
      this.abortStart = true;
      await this.starting.catch(() => {});
      return null;
    }
    if (this.stopping) return this.stopping;
    if (!this.ctx) return null;
    this.stopping = this.finish().finally(() => { this.stopping = null; });
    return this.stopping;
  }

  async finish() {
    const rate = this.ctx.sampleRate;
    const heldMs = (this.samples / rate) * 1000;
    if (heldMs < MIN_RECORD_MS) {
      await this.teardown();
      return null;
    }
    const generation = this.generation;
    if (this.tailMs > 0) await delay(this.tailMs);
    if (generation !== this.generation || !this.ctx) return null; // 等尾巴期间被取消了
    const blocks = this.blocks;
    await this.teardown();
    return buildRecording(blocks, rate);
  }

  // 丢弃这次录音
  async cancel() {
    if (this.starting) {
      this.abortStart = true;
      await this.starting.catch(() => {});
      return;
    }
    this.generation += 1;
    await this.teardown();
  }

  async teardown() {
    const { ctx, proc, src, sink, stream } = this;
    this.ctx = null;
    this.stream = null;
    this.proc = null;
    this.src = null;
    this.sink = null;
    this.blocks = [];
    this.samples = 0;
    if (!ctx) return;
    try { proc.onaudioprocess = null; } catch { /* 已经断开了 */ }
    try { src.disconnect(); } catch { /* 同上 */ }
    try { proc.disconnect(); } catch { /* 同上 */ }
    try { sink.disconnect(); } catch { /* 同上 */ }
    stopStream(stream);
    await closeContext(ctx);
    this.onLevel?.(0);
  }
}
