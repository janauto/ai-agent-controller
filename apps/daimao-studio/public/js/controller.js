// 手柄连接（WebHID，改编自 11-18 版网页上位机 controller.js）。
// 默认只「听」：设备每 100 ms 发一帧报告 2（含四键状态），打开设备就能收到，
// 不需要 HELLO/CLAIM，所以只听按键时手柄照常当鼠标用。
// 只有要固件「按住 V 才放行麦克风」时才 claim()：HELLO → CLAIM，之后每 200 ms KEEPALIVE。
// 接管期间四键归上位机，手柄暂时当不了鼠标。
import { encodeCommand, parseFrame, buttonEdges, CMD, RESULT, EVT, REPORT_ID, WIRE_SIZE } from './aikey-frames.js';

export const AIKEY_FILTER = { vendorId: 0xcafe, productId: 0x4031, usagePage: 0xff00, usage: 1 };
const ACK_TIMEOUT_MS = 900;
const KEEPALIVE_MS = 200;

// 是不是我们的手柄（同一个物理设备可能暴露好几个 HID 接口：鼠标一个、厂商自定义一个）
export function isAikeyDevice(dev) {
  return !!dev && dev.vendorId === AIKEY_FILTER.vendorId && dev.productId === AIKEY_FILTER.productId;
}

// 从一堆 HIDDevice 里挑出带厂商协议接口（usagePage 0xff00）的那个；挑不出就退回第一个对得上 ID 的
export function pickAikeyDevice(devices) {
  const ours = (devices || []).filter(isAikeyDevice);
  const vendor = ours.find((d) => (d.collections || []).some((c) => c.usagePage === AIKEY_FILTER.usagePage && c.usage === AIKEY_FILTER.usage));
  return vendor || ours[0] || null;
}

// 报告号归一：正常是 reportId=2 + 32 字节；报告号是 0 / 缺失时按 2 处理（旧版实测这样）；
// 若数据第一个字节就是报告号 2 且多出一个字节，剥掉它。
export function normalizeReport(reportId, bytes) {
  if (reportId === REPORT_ID) return bytes;
  if (!reportId) {
    if (bytes.length >= WIRE_SIZE + 1 && bytes[0] === REPORT_ID && bytes[1] === 1) return bytes.subarray(1);
    return bytes;
  }
  return null;
}

export class ControllerSession {
  // holdClaim（可选）：() => boolean。发 CLAIM 前问一声，返回 true＝现在先别发（上层有手柄键按着），这一轮作罢、claim() 回 false。
  constructor({ onKey, onState, onStatus, onLog, hid, timers, holdClaim } = {}) {
    Object.assign(this, { onKey, onState, onStatus, onLog, hid, timers, holdClaim });
    this.device = null;
    this.owner = 'POINTER';
    this.session = 0;
    this.buttons = 0;
    this.seq = 0;
    this.claimed = false;
    this.pending = new Map();
    this.commandNames = new Map();
    this.keepalive = null;
    this.loggedFrame = false;
    this.ackCount = 0;
  }

  static supported(hid = globalThis.navigator?.hid) {
    return !!hid;
  }

  get hidApi() { return this.hid ?? globalThis.navigator?.hid; }
  get connected() { return !!this.device; }
  get name() { return this.device?.productName || (this.device ? 'AI KEY' : ''); }

  setTimeout(fn, ms) { return (this.timers?.setTimeout ?? setTimeout)(fn, ms); }
  clearTimeout(id) { return (this.timers?.clearTimeout ?? clearTimeout)(id); }
  sleep(ms) { return new Promise((resolve) => this.setTimeout(resolve, ms)); }

  // 已经授权过的手柄（不用弹选择框，刷新页面后自动重连用）
  async findAuthorized() {
    const hid = this.hidApi;
    if (!hid?.getDevices) return null;
    try {
      return pickAikeyDevice(await hid.getDevices());
    } catch {
      return null;
    }
  }

  // device 不传 = 弹出 Chrome 的设备选择框（必须在用户点击里调用）
  async connect({ device } = {}) {
    const hid = this.hidApi;
    if (!hid) throw new Error('这个浏览器没有 WebHID，请用桌面版 Chrome / Edge 打开');
    if (this.device) return this.device;
    let dev = device;
    if (!dev) {
      const picked = await hid.requestDevice({ filters: [AIKEY_FILTER] });
      dev = pickAikeyDevice(picked) || (picked && picked[0]);
    }
    if (!dev) return null; // 用户在选择框里点了取消
    if (!dev.opened) {
      try {
        await dev.open();
      } catch (err) {
        throw new Error('手柄打不开：可能另一个网页或程序正占着它（关掉旧的上位机页面再试）。' + (err?.message ? '（' + err.message + '）' : ''));
      }
    }
    this.device = dev;
    this.buttons = 0;
    this.session = 0;
    this.loggedFrame = false;
    this.onInput = (e) => {
      const data = e.data;
      this.handleReport(e.reportId, new Uint8Array(data.buffer, data.byteOffset, data.byteLength));
    };
    this.onDisconnect = (e) => { if (e.device === dev) this.lost('手柄断开了'); };
    dev.addEventListener('inputreport', this.onInput);
    hid.addEventListener?.('disconnect', this.onDisconnect);
    this.onState?.({ phase: 'listening', text: `已连接 ${dev.productName || 'AI KEY'}：四键可用，鼠标不受影响` });
    return dev;
  }

  handleReport(reportId, raw) {
    const bytes = normalizeReport(reportId, raw);
    if (!bytes) return;
    if (!this.loggedFrame) {
      this.loggedFrame = true;
      const hex = Array.from(bytes).slice(0, 12).map((b) => b.toString(16).padStart(2, '0')).join(' ');
      this.onLog?.('首帧 len=' + bytes.length + ' [' + hex + ']');
    }
    const frame = parseFrame(bytes);
    if (!frame) return; // 坏帧不猜
    this.session = frame.session || this.session;
    if (frame.type === EVT.ACK) return this.settleAck(frame);
    if (frame.type === EVT.OWNER) {
      this.owner = frame.owner;
      this.claimed = frame.owner === 'HOST';
      // 接管被收回（租约过期 / 固件自己交还）：KEEPALIVE 别再发了——固件这时对它回 NOT_CONNECTED 且不回执，
      // 每条都白等 900 ms 超时。要不要重新接管由上层（InputRouter）决定。
      if (!this.claimed) this.stopKeepalive();
      this.onState?.({ phase: this.claimed ? 'host' : 'pointer', text: this.claimed ? '已接管：四键和麦克风归工作台' : '交还指针：手柄恢复鼠标' });
      return;
    }
    this.onStatus?.(frame);
    // 按键状态每帧都带（不区分归属），所以只听也能拿到 V/L/R/S 的按下与松开
    const edges = buttonEdges(this.buttons, frame.buttons);
    this.buttons = frame.buttons;
    for (const { name, down } of edges) this.onKey?.(name, down);
  }

  settleAck(frame) {
    this.ackCount += 1;
    const result = RESULT[frame.value] ?? 'UNKNOWN';
    const waiter = this.pending.get(frame.commandSequence);
    if (waiter) {
      this.pending.delete(frame.commandSequence);
      waiter(result);
    }
    this.onLog?.(this.commandLabel(frame.commandSequence) + ' 回执 ' + result);
  }

  commandLabel(seq) {
    return this.commandNames.get(seq) || ('seq ' + seq);
  }

  async send(command, value = 0) {
    if (!this.device) throw new Error('手柄还没连上');
    this.seq = (this.seq + 1) >>> 0;
    const bytes = encodeCommand(command, this.session, this.seq, value);
    this.commandNames.set(this.seq, Object.keys(CMD).find((k) => CMD[k] === command) || String(command));
    if (this.commandNames.size > 64) this.commandNames.delete(this.commandNames.keys().next().value);
    // 序号要在闭包里定住：KEEPALIVE 每 200 ms 一条，读 this.seq 会串到别的命令上
    const seq = this.seq;
    const ack = new Promise((resolve) => {
      const timer = this.setTimeout(() => {
        if (this.pending.delete(seq)) resolve('TIMEOUT');
      }, ACK_TIMEOUT_MS);
      this.pending.set(seq, (result) => { this.clearTimeout(timer); resolve(result); });
    });
    try {
      await this.device.sendReport(REPORT_ID, bytes);
    } catch (err) {
      this.pending.get(seq)?.('SEND_FAILED');
      this.pending.delete(seq);
      throw new Error('发给手柄失败：' + (err?.message || '原因不明'));
    }
    return ack;
  }

  // 只有需要固件开麦克风闸门时才用：HELLO → CLAIM
  // 同一时间只跑一轮 HELLO/CLAIM：重复调用拿到的是同一个 Promise
  // 返回 true＝已接管；false＝holdClaim 让这次先别发 CLAIM（没出错，等上层松键后再调）；接不上抛 Error（中文）
  claim() {
    if (!this.device) return Promise.reject(new Error('手柄还没连上'));
    if (this.claimed) return Promise.resolve(true);
    if (!this.claiming) this.claiming = this.claimOnce().finally(() => { this.claiming = null; });
    return this.claiming;
  }

  async claimOnce() {
    // 会话号从状态帧里来；一帧都还没收到就发命令，固件会按 BAD_SESSION 静默丢掉
    await this.waitForSession(2000);
    this.onLog?.('claim 开始：session=' + this.session + ' seq=' + this.seq);
    // 刚打开设备后的第一包有可能丢（实测过），多给几次机会
    let hello = 'TIMEOUT';
    for (let attempt = 0; attempt < 4 && hello !== 'OK'; attempt += 1) {
      if (attempt) {
        await this.sleep(400);
        if (!this.session) await this.waitForSession(800); // 会话可能刚被租约过期顶掉
      }
      hello = await this.send(CMD.HELLO);
      this.onLog?.('HELLO 结果：' + hello + '（seq ' + this.seq + '）');
    }
    if (hello !== 'OK') throw new Error('手柄没回应接管请求（HELLO ' + hello + '）');
    // 固件收到 CLAIM 会把正按着的键记进 blocked（controller.c AK_CLAIM：blocked |= buttons|raw），之后上报帧里这个键一直是 0：
    // 主机收到一个假的「松开」（按住 V 说话的这一句被提前收掉），用户真松手时又没有边沿。
    // HELLO 和 CLAIM 之间要等回执（可能还重试几次），这期间用户可能刚按下键，所以紧挨着发 CLAIM 前再问一次上层。
    // 只发了 HELLO 不要紧：没接管时租约到期固件只是断开主机连接，不屏蔽按键。
    if (this.holdClaim?.()) {
      this.onLog?.('有手柄键按着，CLAIM 等松开再发');
      return false;
    }
    const claim = await this.send(CMD.CLAIM);
    if (claim !== 'OK') throw new Error('手柄拒绝接管（' + claim + '）' + (claim === 'HELD' ? '：先松开 L/R 再试' : ''));
    this.claimed = true;
    this.owner = 'HOST';
    if (this.keepalive) (this.timers?.clearInterval ?? clearInterval)(this.keepalive);
    this.keepalive = (this.timers?.setInterval ?? setInterval)(() => { this.send(CMD.KEEPALIVE).catch(() => {}); }, KEEPALIVE_MS);
    this.onState?.({ phase: 'host', text: '已接管：四键和麦克风归工作台，手柄暂时当不了鼠标' });
    return true;
  }

  stopKeepalive() {
    if (this.keepalive) {
      (this.timers?.clearInterval ?? clearInterval)(this.keepalive);
      this.keepalive = null;
    }
  }

  async release() {
    this.stopKeepalive();
    if (!this.device || !this.claimed) return false;
    this.claimed = false;
    this.owner = 'POINTER';
    await this.send(CMD.RELEASE).catch(() => {});
    this.onState?.({ phase: 'pointer', text: '交还指针：手柄恢复鼠标' });
    return true;
  }

  // 说话时开 / 关固件麦克风闸门（只在已接管时有效）
  async record(on) {
    if (!this.device) return false;
    if (!this.claimed) return false; // 没接管时固件不理 RECORD
    let ack = await this.send(CMD.RECORD, on ? 1 : 0);
    if (on && ack === 'HELD') {
      // 按键事件比固件采样晚一拍时会被回 HELD，等一下再要一次
      await this.sleep(80);
      ack = await this.send(CMD.RECORD, 1);
    }
    if (ack !== 'OK') this.onLog?.('RECORD=' + (on ? 1 : 0) + ' 回执 ' + ack);
    return ack === 'OK';
  }

  async waitForSession(timeoutMs = 2000) {
    const now = this.timers?.now ?? (() => Date.now());
    const deadline = now() + timeoutMs;
    while (!this.session && this.device && now() < deadline) {
      await this.sleep(50);
    }
    return this.session;
  }

  // 诊断用：不同主机的写通道对「报告号怎么带」处理不一样，逐个试一遍谁有回执
  async probeWrites() {
    if (!this.device) throw new Error('手柄还没连上');
    const results = [];
    const variants = [
      { name: 'id=2 + 32 字节', id: 2, bytes: () => encodeCommand(CMD.HELLO, this.session, ++this.seq) },
      { name: 'id=2 + [02]+32 字节', id: 2, bytes: () => new Uint8Array([2, ...encodeCommand(CMD.HELLO, this.session, ++this.seq)]) },
      { name: 'id=0 + 32 字节', id: 0, bytes: () => encodeCommand(CMD.HELLO, this.session, ++this.seq) },
    ];
    for (const v of variants) {
      const before = this.ackCount;
      try {
        await this.device.sendReport(v.id, v.bytes());
      } catch (err) {
        results.push(v.name + ' → 发送报错：' + err.message);
        continue;
      }
      await this.sleep(700);
      const got = this.ackCount > before;
      results.push(v.name + ' → ' + (got ? '收到回执' : '没有回执'));
      if (got) break;
    }
    return results;
  }

  detachDevice() {
    this.stopKeepalive();
    this.claimed = false;
    this.owner = 'POINTER';
    this.buttons = 0;
    this.session = 0;
    for (const resolve of this.pending.values()) resolve('LOST');
    this.pending.clear();
    this.device?.removeEventListener?.('inputreport', this.onInput);
    this.hidApi?.removeEventListener?.('disconnect', this.onDisconnect);
    const dev = this.device;
    this.device = null;
    return dev;
  }

  lost(text) {
    this.detachDevice();
    this.onState?.({ phase: 'lost', text });
  }

  async close() {
    if (!this.device) return;
    await this.release().catch(() => {});
    const dev = this.detachDevice();
    try { await dev?.close(); } catch { /* 拔掉了 */ }
    this.onState?.({ phase: 'idle', text: '手柄已断开连接' });
  }
}
