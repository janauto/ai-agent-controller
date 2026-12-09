// 前端设备侧纯逻辑单测：麦克风选择、录音编码（WAV / 重采样 / base64）、Recorder 状态、手柄线协议与连接。
// 全部在 Node 下跑，不碰真实麦克风 / 真实 HID / 任何网络。
import test from 'node:test';
import assert from 'node:assert/strict';

import { DEFAULT_BOARD_MIC_NAMES, isBoardMic, pickMic, describeMics } from '../public/js/mic.js';
import {
  Recorder, resample, encodeWav, floatToPcm16, bytesToBase64, buildRecording, levelFromRms,
  concatFloat32, micErrorMessage, MIN_RECORD_MS, TARGET_SAMPLE_RATE,
} from '../public/js/recorder.js';
import {
  crc16, encodeCommand, encodeDeviceFrame, parseFrame, buttonEdges, maskOf, CMD, EVT, KEY_BITS, WIRE_SIZE,
} from '../public/js/aikey-frames.js';
import { ControllerSession, AIKEY_FILTER, normalizeReport, pickAikeyDevice, isAikeyDevice } from '../public/js/controller.js';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ───────────────────────── mic.js ─────────────────────────

const dev = (deviceId, label, kind = 'audioinput') => ({ deviceId, label, kind });
const DEVICES = [
  dev('default', '默认 - MacBook Pro麦克风'),
  dev('builtin', 'MacBook Pro麦克风'),
  dev('board', 'Held-key microphone (cafe:4031)'),
  dev('spk', 'MacBook Pro扬声器', 'audiooutput'),
];

test('mic：isBoardMic 按名字包含匹配、大小写不敏感、空 label 不猜', () => {
  assert.deepEqual(DEFAULT_BOARD_MIC_NAMES, ['Held-key microphone', 'AI KEY Mic POC']);
  assert.equal(isBoardMic('Held-key microphone (cafe:4031)'), true);
  assert.equal(isBoardMic('ai key mic poc'), true);
  assert.equal(isBoardMic('MacBook Pro麦克风'), false);
  assert.equal(isBoardMic(''), false);
  assert.equal(isBoardMic(undefined), false);
  assert.equal(isBoardMic('我的自制麦', ['自制麦']), true);
  assert.equal(isBoardMic('Held-key microphone', []), true, '空名单退回默认名单');
});

test('mic：pickMic 规则 1——设置里选的设备还在就用它', () => {
  assert.deepEqual(pickMic(DEVICES, { deviceId: 'builtin' }), { deviceId: 'builtin', label: 'MacBook Pro麦克风', isBoard: false });
  assert.deepEqual(pickMic(DEVICES, { deviceId: 'board', preferBoardMic: false }), { deviceId: 'board', label: 'Held-key microphone (cafe:4031)', isBoard: true });
});

test('mic：pickMic 规则 2——选的设备不在了且优先手柄麦 → 手柄麦', () => {
  assert.deepEqual(pickMic(DEVICES, { deviceId: 'gone', preferBoardMic: true }), { deviceId: 'board', label: 'Held-key microphone (cafe:4031)', isBoard: true });
  assert.equal(pickMic(DEVICES, {}).deviceId, 'board', '默认就优先手柄麦');
  // default 条目本身也是手柄麦时，优先真实设备条目
  const list = [dev('default', '默认 - Held-key microphone'), dev('board2', 'Held-key microphone')];
  assert.equal(pickMic(list, {}).deviceId, 'board2');
  // 只有 default 条目对得上时也认
  assert.equal(pickMic([dev('default', '默认 - Held-key microphone')], {}).deviceId, 'default');
});

test('mic：pickMic 规则 3——没有手柄麦或不优先 → 系统默认（deviceId 为空）', () => {
  const noBoard = DEVICES.filter((d) => d.deviceId !== 'board');
  assert.deepEqual(pickMic(noBoard, {}), { deviceId: '', label: '默认 - MacBook Pro麦克风', isBoard: false });
  assert.equal(pickMic(DEVICES, { preferBoardMic: false }).deviceId, '');
  assert.deepEqual(pickMic([], {}), { deviceId: '', label: '系统默认麦克风', isBoard: false });
  assert.deepEqual(pickMic(undefined), { deviceId: '', label: '系统默认麦克风', isBoard: false });
  // 自定义名单
  assert.equal(pickMic(noBoard, { boardMicNames: ['MacBook'] }).deviceId, 'builtin');
});

test('mic：describeMics 区分状态', () => {
  assert.equal(describeMics(DEVICES).state, 'board');
  assert.equal(describeMics(DEVICES.filter((d) => d.deviceId !== 'board')).state, 'default');
  assert.equal(describeMics([dev('a', ''), dev('b', '')]).state, 'unauthorized');
  assert.equal(describeMics([]).state, 'none');
  const d = describeMics(DEVICES);
  assert.deepEqual(d.board.map((x) => x.deviceId), ['board']);
  assert.deepEqual(d.others.map((x) => x.deviceId), ['builtin']);
});

// ───────────────────────── recorder.js 纯函数 ─────────────────────────

const sine = (n, rate, hz = 440, amp = 0.5) => Float32Array.from({ length: n }, (_, i) => amp * Math.sin((2 * Math.PI * hz * i) / rate));

function parseWavHeader(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const ascii = (o, n) => String.fromCharCode(...bytes.subarray(o, o + n));
  return {
    riff: ascii(0, 4), wave: ascii(8, 4), fmt: ascii(12, 4), data: ascii(36, 4),
    riffSize: v.getUint32(4, true), format: v.getUint16(20, true), channels: v.getUint16(22, true),
    sampleRate: v.getUint32(24, true), byteRate: v.getUint32(28, true), blockAlign: v.getUint16(32, true),
    bits: v.getUint16(34, true), dataSize: v.getUint32(40, true),
    sample: (i) => v.getInt16(44 + i * 2, true),
  };
}

test('recorder：floatToPcm16 削顶与取整', () => {
  const pcm = floatToPcm16(Float32Array.from([0, 1, -1, 2, -2, 0.5, -0.5]));
  assert.deepEqual(Array.from(pcm), [0, 32767, -32768, 32767, -32768, 16384, -16384]);
});

test('recorder：encodeWav 生成 16 kHz 单声道 PCM16 的标准 44 字节头', () => {
  const samples = Float32Array.from([0, 0.5, -0.5, 1]);
  const wav = encodeWav(samples, 16000);
  assert.equal(wav.length, 44 + 8);
  const h = parseWavHeader(wav);
  assert.equal(h.riff, 'RIFF');
  assert.equal(h.wave, 'WAVE');
  assert.equal(h.fmt, 'fmt ');
  assert.equal(h.data, 'data');
  assert.equal(h.riffSize, 36 + 8);
  assert.equal(h.format, 1);
  assert.equal(h.channels, 1);
  assert.equal(h.sampleRate, 16000);
  assert.equal(h.byteRate, 32000);
  assert.equal(h.blockAlign, 2);
  assert.equal(h.bits, 16);
  assert.equal(h.dataSize, 8);
  assert.deepEqual([0, 1, 2, 3].map(h.sample), [0, 16384, -16384, 32767]);
  assert.throws(() => encodeWav(samples, 0));
});

test('recorder：resample 48k → 16k 长度、频率、幅度都对', () => {
  const input = sine(48000, 48000, 440, 0.5);
  const out = resample(input, 48000, 16000);
  assert.equal(out.length, 16000);
  // 过零次数 ≈ 2 × 440
  let crossings = 0;
  for (let i = 1; i < out.length; i += 1) if ((out[i - 1] < 0) !== (out[i] < 0)) crossings += 1;
  assert.ok(Math.abs(crossings - 880) <= 2, '过零次数 ' + crossings);
  const peak = Math.max(...Array.from(out, Math.abs));
  assert.ok(peak > 0.48 && peak <= 0.5, '幅度 ' + peak);
});

test('recorder：resample 44.1k → 16k、直流不变、同采样率原样复制、升采样线性插值', () => {
  const dc = new Float32Array(44100).fill(0.25);
  const out = resample(dc, 44100, 16000);
  assert.equal(out.length, 16000);
  assert.ok(out.every((v) => Math.abs(v - 0.25) < 1e-6));
  const same = Float32Array.from([1, 2, 3]);
  const copy = resample(same, 16000, 16000);
  assert.deepEqual(Array.from(copy), [1, 2, 3]);
  assert.notEqual(copy, same, '要复制一份，不能共用');
  const up = resample(Float32Array.from([0, 1, 0, -1]), 8000, 16000);
  assert.equal(up.length, 8);
  assert.deepEqual(Array.from(up).slice(0, 4), [0, 0.5, 1, 0.5]);
  assert.throws(() => resample(same, 0, 16000));
});

test('recorder：bytesToBase64 与 Node Buffer 一致，大数组不爆栈', () => {
  const small = Uint8Array.from([0, 1, 2, 250, 255]);
  assert.equal(bytesToBase64(small), Buffer.from(small).toString('base64'));
  const big = new Uint8Array(3 * 1024 * 1024 + 7).map((_, i) => (i * 31) & 0xff);
  assert.equal(bytesToBase64(big), Buffer.from(big).toString('base64'));
});

test('recorder：buildRecording 不足 350 ms 返回 null，够长出 16k WAV', () => {
  const block = sine(1024, 16000);
  assert.equal(MIN_RECORD_MS, 350);
  assert.equal(buildRecording([block, block, block, block, block], 16000), null, '5×1024/16000 = 320 ms');
  assert.equal(buildRecording([], 16000), null);
  const rec = buildRecording(Array(6).fill(block), 16000);
  assert.equal(rec.durationMs, 384);
  assert.equal(rec.sampleRate, TARGET_SAMPLE_RATE);
  const wav = Uint8Array.from(Buffer.from(rec.wavBase64, 'base64'));
  const h = parseWavHeader(wav);
  assert.equal(h.sampleRate, 16000);
  assert.equal(h.dataSize, 6 * 1024 * 2);
  assert.ok(rec.peak > 0.49 && rec.peak <= 0.5);
  // 48k 采集 → 自动重采样成 16k
  const rec48 = buildRecording([sine(48000, 48000)], 48000);
  assert.equal(rec48.durationMs, 1000);
  assert.equal(parseWavHeader(Uint8Array.from(Buffer.from(rec48.wavBase64, 'base64'))).dataSize, 16000 * 2);
});

test('recorder：levelFromRms 按分贝映射到 0..1', () => {
  assert.equal(levelFromRms(0), 0);
  assert.equal(levelFromRms(1e-6), 0);
  assert.equal(levelFromRms(0.001), 0);
  assert.equal(levelFromRms(1), 1);
  assert.ok(Math.abs(levelFromRms(0.0316) - 0.5) < 0.01);
  assert.equal(levelFromRms(5), 1);
  assert.deepEqual(Array.from(concatFloat32([Float32Array.from([1]), Float32Array.from([2, 3])])), [1, 2, 3]);
});

test('recorder：micErrorMessage 给中文大白话', () => {
  assert.match(micErrorMessage({ name: 'NotAllowedError' }), /权限/);
  assert.match(micErrorMessage({ name: 'NotFoundError' }), /没找到/);
  assert.match(micErrorMessage({ name: 'NotReadableError' }), /占着/);
  assert.match(micErrorMessage({ name: 'Weird', message: 'boom' }), /boom/);
});

// ───────────────────────── Recorder（假麦克风 + 假 AudioContext） ─────────────────────────

class FakeTrack {
  constructor(label) { this.label = label; this.stopped = false; }
  stop() { this.stopped = true; }
}
class FakeStream {
  constructor(label) { this.track = new FakeTrack(label); }
  getAudioTracks() { return [this.track]; }
  getTracks() { return [this.track]; }
}

function fakeMediaDevices({ label = 'MacBook Pro麦克风', delayMs = 0, failNames = [] } = {}) {
  const md = {
    calls: [],
    streams: [],
    async getUserMedia(constraints) {
      md.calls.push(constraints);
      if (delayMs) await sleep(delayMs);
      const fail = failNames.shift();
      if (fail) { const e = new Error(fail); e.name = fail; throw e; }
      const s = new FakeStream(label);
      md.streams.push(s);
      return s;
    },
  };
  return md;
}

// nativeRate：设备原生采样率；rejectCustomRate：模拟「16k 上下文不能接 48k 麦」的浏览器
function fakeAudioContextClass({ nativeRate = 16000, rejectCustomRate = false, neverRuns = false } = {}) {
  const made = [];
  class FakeAC {
    constructor(opts = {}) {
      this.sampleRate = opts.sampleRate || nativeRate;
      this.custom = !!opts.sampleRate;
      this.state = 'suspended';
      this.destination = {};
      made.push(this);
    }
    createMediaStreamSource() {
      if (rejectCustomRate && this.custom && this.sampleRate !== nativeRate) throw new Error('NotSupportedError');
      return { connect() {}, disconnect() {} };
    }
    createScriptProcessor() {
      this.proc = { onaudioprocess: null, connect() {}, disconnect() {} };
      return this.proc;
    }
    createGain() { return { gain: { value: 1 }, connect() {}, disconnect() {} }; }
    async resume() { if (!neverRuns) this.state = 'running'; }
    async close() { this.state = 'closed'; }
    feed(block) { this.proc.onaudioprocess({ inputBuffer: { getChannelData: () => block } }); }
  }
  FakeAC.made = made;
  return FakeAC;
}

test('Recorder：16k 上下文，录 640 ms → WAV；电平回调；松开后关麦', async () => {
  const md = fakeMediaDevices({ label: 'Held-key microphone' });
  const AC = fakeAudioContextClass();
  const levels = [];
  const r = new Recorder({ onLevel: (v) => levels.push(v), tailMs: 0, mediaDevices: md, AudioContextClass: AC });
  assert.equal(r.running, false);
  const info = await r.start({ deviceId: 'board' });
  assert.deepEqual(info, { label: 'Held-key microphone', sampleRate: 16000 });
  assert.equal(r.running, true);
  assert.deepEqual(md.calls[0].audio.deviceId, { exact: 'board' });
  assert.equal(md.calls[0].audio.echoCancellation, false);
  assert.equal(md.calls[0].audio.noiseSuppression, false);
  assert.equal(md.calls[0].audio.autoGainControl, false);
  assert.equal(md.calls[0].audio.channelCount, 1);
  const ctx = AC.made[0];
  for (let i = 0; i < 10; i += 1) ctx.feed(sine(1024, 16000));
  assert.ok(levels.length === 10 && levels.every((v) => v > 0.5 && v <= 1));
  const rec = await r.stop();
  assert.equal(rec.durationMs, 640);
  assert.equal(rec.sampleRate, 16000);
  const h = parseWavHeader(Uint8Array.from(Buffer.from(rec.wavBase64, 'base64')));
  assert.equal(h.sampleRate, 16000);
  assert.equal(h.channels, 1);
  assert.equal(h.dataSize, 10 * 1024 * 2);
  assert.equal(r.running, false);
  assert.equal(md.streams[0].track.stopped, true);
  assert.equal(ctx.state, 'closed');
  assert.equal(levels.at(-1), 0, '停了以后电平归零');
});

test('Recorder：按住不足 350 ms 返回 null 并关麦', async () => {
  const md = fakeMediaDevices();
  const AC = fakeAudioContextClass();
  const r = new Recorder({ tailMs: 0, mediaDevices: md, AudioContextClass: AC });
  await r.start();
  assert.equal(md.calls[0].audio.deviceId, undefined, '没给 deviceId 就用系统默认');
  for (let i = 0; i < 3; i += 1) AC.made[0].feed(sine(1024, 16000));
  assert.equal(await r.stop(), null);
  assert.equal(md.streams[0].track.stopped, true);
  assert.equal(r.running, false);
  assert.equal(await r.stop(), null, '重复 stop 不出错');
});

test('Recorder：浏览器不许 16k 上下文时退回 48k 原生采样率，停的时候重采样成 16k', async () => {
  const md = fakeMediaDevices();
  const AC = fakeAudioContextClass({ nativeRate: 48000, rejectCustomRate: true });
  const r = new Recorder({ tailMs: 0, mediaDevices: md, AudioContextClass: AC });
  const info = await r.start();
  assert.equal(info.sampleRate, 48000);
  assert.equal(AC.made.length, 2);
  assert.equal(AC.made[0].state, 'closed', '失败的 16k 上下文要关掉');
  const ctx = AC.made[1];
  const all = sine(48000, 48000);
  for (let i = 0; i < 48000; i += 4800) ctx.feed(all.subarray(i, i + 4800));
  const rec = await r.stop();
  assert.equal(rec.durationMs, 1000);
  assert.equal(rec.sampleRate, 16000);
  const h = parseWavHeader(Uint8Array.from(Buffer.from(rec.wavBase64, 'base64')));
  assert.equal(h.sampleRate, 16000);
  assert.equal(h.dataSize, 16000 * 2);
});

test('Recorder：开麦途中就松开 → stop 返回 null，开好的麦立刻关掉', async () => {
  const md = fakeMediaDevices({ delayMs: 30 });
  const AC = fakeAudioContextClass();
  const r = new Recorder({ tailMs: 0, mediaDevices: md, AudioContextClass: AC });
  const starting = r.start();
  assert.equal(r.running, true, '开麦途中也算 running');
  assert.equal(await r.stop(), null);
  const info = await starting;
  assert.equal(info.cancelled, true);
  assert.equal(r.running, false);
  assert.equal(md.streams[0].track.stopped, true);
  assert.equal(AC.made.length, 0, '没来得及建音频上下文');
});

test('Recorder：cancel 丢弃录音；尾巴期间取消 stop 也返回 null', async () => {
  const md = fakeMediaDevices();
  const AC = fakeAudioContextClass();
  const r = new Recorder({ tailMs: 40, mediaDevices: md, AudioContextClass: AC });
  await r.start();
  for (let i = 0; i < 10; i += 1) AC.made[0].feed(sine(1024, 16000));
  const stopping = r.stop();
  await r.cancel();
  assert.equal(await stopping, null);
  assert.equal(r.running, false);
  // 再录一次正常
  await r.start();
  for (let i = 0; i < 10; i += 1) AC.made[1].feed(sine(1024, 16000));
  const rec = await r.stop();
  assert.ok(rec && rec.durationMs >= 640);
});

test('Recorder：权限被拒抛中文错误；选的麦拔掉了退回系统默认', async () => {
  const denied = new Recorder({ mediaDevices: fakeMediaDevices({ failNames: ['NotAllowedError'] }), AudioContextClass: fakeAudioContextClass() });
  await assert.rejects(denied.start(), /权限/);
  assert.equal(denied.running, false);

  const md = fakeMediaDevices({ failNames: ['OverconstrainedError'] });
  const r = new Recorder({ tailMs: 0, mediaDevices: md, AudioContextClass: fakeAudioContextClass() });
  const info = await r.start({ deviceId: 'unplugged' });
  assert.equal(md.calls.length, 2);
  assert.deepEqual(md.calls[0].audio.deviceId, { exact: 'unplugged' });
  assert.equal(md.calls[1].audio.deviceId, undefined);
  assert.equal(info.label, 'MacBook Pro麦克风');
  await r.cancel();

  const noMic = new Recorder({ mediaDevices: {}, AudioContextClass: fakeAudioContextClass() });
  await assert.rejects(noMic.start(), /拿不到麦克风/);
});

test('Recorder：音频上下文起不来时报错并关麦', async () => {
  const md = fakeMediaDevices();
  const r = new Recorder({ mediaDevices: md, AudioContextClass: fakeAudioContextClass({ neverRuns: true }) });
  await assert.rejects(r.start(), /音频没启动/);
  assert.equal(md.streams[0].track.stopped, true);
  assert.equal(r.running, false);
});

// ───────────────────────── aikey-frames.js ─────────────────────────

test('frames：CRC16-CCITT 标准校验值', () => {
  const bytes = new TextEncoder().encode('123456789');
  assert.equal(crc16(bytes), 0x29b1);
});

test('frames：命令帧布局', () => {
  const b = encodeCommand(CMD.RECORD, 0x01020304, 0x0a0b0c0d, 1);
  assert.equal(b.length, WIRE_SIZE);
  assert.equal(b[0], 1);
  assert.equal(b[1], CMD.RECORD);
  assert.deepEqual(Array.from(b.subarray(4, 8)), [4, 3, 2, 1]);
  assert.deepEqual(Array.from(b.subarray(8, 12)), [0x0d, 0x0c, 0x0b, 0x0a]);
  assert.equal(b[16], 1);
  const crc = crc16(b, 30);
  assert.equal(b[30], crc & 0xff);
  assert.equal(b[31], crc >> 8);
});

test('frames：设备帧编解码对称，坏帧返回 null', () => {
  const bytes = encodeDeviceFrame({
    type: EVT.STATUS, owner: 'HOST', buttons: KEY_BITS.V | KEY_BITS.L, session: 77, sequence: 9,
    value: 3, hidButtons: 1, faults: 0, commandSequence: 41, flags: { micPermit: true, micReady: true, calibrated: false },
  });
  const f = parseFrame(bytes);
  assert.equal(f.type, EVT.STATUS);
  assert.equal(f.owner, 'HOST');
  assert.equal(f.buttons, 5);
  assert.equal(f.session, 77);
  assert.equal(f.sequence, 9);
  assert.equal(f.value, 3);
  assert.equal(f.commandSequence, 41);
  assert.deepEqual(f.flags, { micPermit: true, micReady: true, calibrated: false });
  const bad = bytes.slice();
  bad[3] ^= 0xff;
  assert.equal(parseFrame(bad), null, 'CRC 不对');
  assert.equal(parseFrame(bytes.subarray(0, 20)), null, '太短');
  const v2 = bytes.slice();
  v2[0] = 2;
  assert.equal(parseFrame(v2), null, '版本不对');
});

test('frames：buttonEdges / maskOf', () => {
  assert.deepEqual(buttonEdges(0, KEY_BITS.V), [{ name: 'V', down: true }]);
  assert.deepEqual(buttonEdges(KEY_BITS.V | KEY_BITS.L, KEY_BITS.L | KEY_BITS.S), [{ name: 'V', down: false }, { name: 'S', down: true }]);
  assert.deepEqual(buttonEdges(3, 3), []);
  assert.equal(maskOf(['v', 'L']), 5);
  assert.equal(maskOf(['x']), 0);
});

// ───────────────────────── controller.js（假 HID 设备） ─────────────────────────

class FakeHidDevice extends EventTarget {
  constructor({ autoAck = true, ackValue = 0, session = 7 } = {}) {
    super();
    this.vendorId = AIKEY_FILTER.vendorId;
    this.productId = AIKEY_FILTER.productId;
    this.productName = 'AI KEY 测试手柄';
    this.collections = [{ usagePage: 0xff00, usage: 1 }];
    this.opened = false;
    this.sent = [];
    this.autoAck = autoAck;
    this.ackValue = ackValue;
    this.session = session;
  }
  async open() { this.opened = true; }
  async close() { this.opened = false; }
  async sendReport(id, bytes) {
    this.sent.push({ id, command: bytes[1], value: bytes[16], seq: bytes[8] | (bytes[9] << 8) | (bytes[10] << 16) | (bytes[11] << 24) });
    const seq = this.sent.at(-1).seq;
    const value = typeof this.ackValue === 'function' ? this.ackValue(bytes[1]) : this.ackValue;
    if (this.autoAck) setTimeout(() => this.emit({ type: EVT.ACK, session: this.session, commandSequence: seq, value }), 1);
  }
  emit(fields, reportId = 2) {
    const bytes = encodeDeviceFrame({ session: this.session, ...fields });
    const ev = new Event('inputreport');
    ev.reportId = reportId;
    ev.data = new DataView(bytes.buffer);
    this.dispatchEvent(ev);
  }
  press(buttons) { this.emit({ type: EVT.STATUS, buttons }); }
}

class FakeHid extends EventTarget {
  constructor(device, { authorized = [] } = {}) {
    super();
    this.device = device;
    this.authorized = authorized;
    this.requests = 0;
  }
  async requestDevice({ filters }) {
    this.requests += 1;
    this.lastFilters = filters;
    return this.device ? [this.device] : [];
  }
  async getDevices() { return this.authorized; }
  unplug(device) {
    const ev = new Event('disconnect');
    ev.device = device;
    this.dispatchEvent(ev);
  }
}

test('controller：设备挑选与报告号归一', () => {
  const mouse = { vendorId: 0xcafe, productId: 0x4031, collections: [{ usagePage: 1, usage: 2 }] };
  const vendor = { vendorId: 0xcafe, productId: 0x4031, collections: [{ usagePage: 0xff00, usage: 1 }] };
  const other = { vendorId: 1, productId: 2, collections: [] };
  assert.equal(pickAikeyDevice([other, mouse, vendor]), vendor);
  assert.equal(pickAikeyDevice([other, mouse]), mouse);
  assert.equal(pickAikeyDevice([other]), null);
  assert.equal(isAikeyDevice(other), false);
  const frame = encodeDeviceFrame({ buttons: 4 });
  assert.equal(normalizeReport(2, frame), frame);
  assert.equal(normalizeReport(0, frame), frame);
  assert.equal(normalizeReport(undefined, frame), frame);
  const prefixed = new Uint8Array([2, ...frame]);
  assert.deepEqual(Array.from(normalizeReport(0, prefixed)), Array.from(frame));
  assert.equal(normalizeReport(1, frame), null, '别的报告号（比如鼠标）不处理');
});

test('controller：只听模式——连上就能收到 V/L/R/S 的按下与松开，坏帧不猜', async () => {
  const device = new FakeHidDevice();
  const hid = new FakeHid(device);
  const keys = [];
  const states = [];
  const s = new ControllerSession({ hid, onKey: (n, d) => keys.push([n, d]), onState: (st) => states.push(st.phase) });
  const got = await s.connect();
  assert.equal(got, device);
  assert.deepEqual(hid.lastFilters, [AIKEY_FILTER]);
  assert.equal(device.opened, true);
  assert.equal(s.connected, true);
  assert.equal(s.name, 'AI KEY 测试手柄');
  device.press(KEY_BITS.V);
  device.press(KEY_BITS.V);           // 状态没变，不重复
  device.press(KEY_BITS.V | KEY_BITS.L);
  device.press(0);
  const bad = new Event('inputreport');
  bad.reportId = 2;
  bad.data = new DataView(new Uint8Array(32).buffer);
  device.dispatchEvent(bad);
  // 同一帧里多个键变化时按 L、R、V、S 的位序给出
  assert.deepEqual(keys, [['V', true], ['L', true], ['L', false], ['V', false]]);
  assert.deepEqual(states, ['listening']);
  assert.equal(s.session, 7);
  hid.unplug(device);
  assert.equal(s.connected, false);
  assert.deepEqual(states, ['listening', 'lost']);
});

test('controller：选择框点取消 → connect 返回 null', async () => {
  const s = new ControllerSession({ hid: new FakeHid(null) });
  assert.equal(await s.connect(), null);
  assert.equal(s.connected, false);
  await assert.rejects(new ControllerSession({ hid: null }).connect(), /WebHID/);
});

test('controller：claim → HELLO/CLAIM/KEEPALIVE，record 开关闸门，release 交还', async () => {
  const device = new FakeHidDevice();
  const hid = new FakeHid(device);
  let intervalFn = null;
  const timers = { setInterval: (fn) => { intervalFn = fn; return 99; }, clearInterval: (id) => { if (id === 99) intervalFn = null; } };
  const states = [];
  const s = new ControllerSession({ hid, timers, onState: (st) => states.push(st.phase) });
  await s.connect();
  device.press(0); // 先来一帧，拿到会话号
  assert.equal(await s.claim(), true);
  assert.equal(s.claimed, true);
  assert.deepEqual(device.sent.map((x) => x.command), [CMD.HELLO, CMD.CLAIM]);
  assert.ok(device.sent.every((x) => x.id === 2));
  assert.equal(typeof intervalFn, 'function', '开始发 KEEPALIVE');
  intervalFn();
  await sleep(5);
  assert.equal(device.sent.at(-1).command, CMD.KEEPALIVE);
  assert.equal(await s.record(true), true);
  assert.deepEqual([device.sent.at(-1).command, device.sent.at(-1).value], [CMD.RECORD, 1]);
  assert.equal(await s.record(false), true);
  assert.deepEqual([device.sent.at(-1).command, device.sent.at(-1).value], [CMD.RECORD, 0]);
  assert.equal(await s.release(), true);
  assert.equal(s.claimed, false);
  assert.equal(intervalFn, null, 'KEEPALIVE 停了');
  assert.equal(device.sent.at(-1).command, CMD.RELEASE);
  assert.equal(await s.record(true), false, '交还后 record 不发命令');
  assert.deepEqual(states, ['listening', 'host', 'pointer']);
  await s.close();
  assert.equal(device.opened, false);
});

test('controller：固件拒绝接管时给中文原因', async () => {
  const device = new FakeHidDevice({ ackValue: (cmd) => (cmd === CMD.CLAIM ? 4 : 0) }); // CLAIM 回 HELD
  const s = new ControllerSession({ hid: new FakeHid(device) });
  await s.connect();
  device.press(0);
  await assert.rejects(s.claim(), /拒绝接管（HELD）：先松开 L\/R 再试/);
  assert.equal(s.claimed, false);
  await s.close();
});
