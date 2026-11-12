// 场景。每条检查写的是“联调时应该成立的行为”，所以当前失败 = 问题重现；修好后全绿，这份脚本就是回归门槛。
import { load } from './harness.mjs';

const { HidLink } = await load('island-poc/devices.js');
const { ConfigClient, DEFAULT_CFG, OP, encodeVib, encodeLed } = await load('aikey-host/devcfg.js');
const { PenPanel } = await load('aikey-host/pen.js');
const { TipPanel, tipView } = await load('aikey-host/tip.js');
const { Telemetry } = await load('aikey-host/telemetry.js');
const { runWizard } = await load('aikey-host/wizard.js');
const { CMD } = await load('island-poc/protocol.js');

// 与 prototype/aikey-host/main.js 的 hooks()、status() 同样的接法
async function host(b, { autoClaim = false, existing } = {}) {
  const h = { keys: [], motion: [0, 0], frames: 0, states: [], logs: [], session: null, last: null, caps: null };
  h.link = new HidLink({
    autoClaim,
    onKey: (k, d) => h.keys.push([k, d]),
    onMotion: (dx, dy) => { h.motion[0] += dx; h.motion[1] += dy; h.frames++; },
    onCaps: (c) => { h.caps = c; },
    onLog: (t, c) => h.logs.push({ t: b.ms, text: t, c }),
    onConfig: (x) => h.client.onReply(x),
    onStatus: (r) => { h.session = r.session; h.last = r; },
    onState: (s) => h.states.push({ t: b.ms, ...s }),
  });
  h.client = new ConfigClient({ send: (x) => h.link.sendConfig(x), getSession: () => h.session, onLog: () => {} });
  await b.wait(h.link.connect(existing));
  await b.until(() => h.session !== null, 500);
  return h;
}
const hostIs = (h) => () => h.link.owner === 'HOST';
const hellos = (b, from = 0) => b.outLog.filter((o) => o.id === 2 && o.cmd === CMD.HELLO && o.t >= from).length;
const yawRight = (dps) => [0, 0, -dps];   // 平放时绕设备 Z 负向 = 向右转
const near = (v, want, tol) => Math.abs(v - want) <= tol;

// AI 笔 P1 新增的配置操作（固件 devcfg.h 的 0x1A–0x1C）。编解码用上位机网页自己的 devcfg.js（encodeVib / encodeLed / 回复里的 r.pen），
// 所以下面 P 开头的场景同时在核对网页这部分代码和真实固件对不对得上；P7 再把网页面板的逻辑（pen.js）整个接上来。
const PEN_OP = { STATUS: OP.PEN, VIB: OP.VIB, LED: OP.LED };
const LED = { OFF: 0, IDLE: 1, HOST: 2, FULL: 3, CHARGING: 4, CALIBRATING: 5, LOW: 6, ERROR: 7, MIC_WAIT: 8, RECORDING: 9 };
const penStatus = (r) => ({ ...r.pen, spread: r.pen.spreadMv });
const vibPayload = encodeVib, ledPayload = encodeLed;
// 上位机编码器不肯编的非法负载：直接拼字节，看固件拒不拒
const rawVib = (pattern, strength, mode = 0) => { const p = new Uint8Array(16); p.set([0x56, 0x49, 0x42, 0x21, pattern, strength, mode]); return p; }; // "VIB!"
const failText = async (b, promise) => { try { await b.wait(promise); return ''; } catch (e) { return e.message; } };

// 笔尖压感 0x1D（固件 devcfg.h / tip.h）。状态解码用上位机网页的 devcfg.js（回复里的 r.tip），所以 T 开头的场景同时在核对网页的解码；
// 负载在这里按字节自己拼，为的是能发出网页编码器不肯编的非法值，看固件拒不拒。网页自己的编码器和面板逻辑（tip.js）在 T11 里接上。
const TIP_OP = OP.TIP;
const TIP = { OFF: 0, CLICK: 1, REPORT: 2 };
const tipSub = (n) => { const p = new Uint8Array(16); p[0] = n; return p; };
const tipMode = (mode, haptic = false) => { const p = new Uint8Array(16); p.set([3, mode, haptic ? 1 : 0]); return p; };
const tipLevels = (down, up, fs) => { const p = new Uint8Array(16); p.set([2, 0, down & 255, down >> 8, up & 255, up >> 8, fs & 255, fs >> 8]); return p; };
const tipDecode = (r) => { const t = r.tip; return { ...t, raw: t.rawMv, base: t.baselineMv, sat: t.saturated, fullScale: t.fullScaleMv, noise: t.noiseMv, rezero: t.rezeroCount }; };
const tipReq = async (b, h, payload = tipSub(0)) => tipDecode(await b.wait(h.client.request(TIP_OP, payload)));
// 开一个书写模式并等自动取零完成（64 个样本 × 5 ms，再加供电稳定时间）
const tipOn = async (b, h, mode, haptic = false) => { await tipReq(b, h, tipMode(mode, haptic)); await b.tick(400); return tipReq(b, h); };
const press = (b, mv) => b.cmd(`f tip_mv ${mv}`);

function parseReportDesc(d) {
  const out = {}; let page = 0, usage = 0, id = 0, size = 0, count = 0, depth = 0, top = null;
  for (let i = 0; i < d.length;) {
    const h = d[i++], n = [0, 1, 2, 4][h & 3], tag = h & 0xfc; let v = 0;
    for (let k = 0; k < n; k++) v |= d[i + k] << (8 * k);
    i += n;
    if (tag === 0x04) page = v; else if (tag === 0x08) usage = v; else if (tag === 0x84) id = v; else if (tag === 0x74) size = v; else if (tag === 0x94) count = v;
    else if (tag === 0xa0) { if (!depth++) top = { page, usage }; } else if (tag === 0xc0) depth--;
    else if (tag === 0x80 || tag === 0x90) { const o = (out[id] ??= { top, in: 0, out: 0 }); o[tag === 0x80 ? 'in' : 'out'] += size * count; }
  }
  return out;
}

export const scenarios = [
  { id: 'A1', title: 'USB 描述符（usb_link.c 真实字节）', run: async (b, c) => {
    await b.tick(50);
    const { rep, cfg, dev } = await b.descriptors();
    const r = parseReportDesc(rep);
    c('ID1 鼠标集合 5 字节输入', r[1]?.in === 40 && r[1].top.page === 1 && r[1].top.usage === 2, JSON.stringify(r[1]));
    c('ID2 厂商集合 0xFF00/1，收发各 32 字节', r[2]?.in === 256 && r[2].out === 256 && r[2].top.page === 0xff00 && r[2].top.usage === 1, JSON.stringify(r[2]));
    c('ID3 厂商集合 0xFF00/3，收发各 32 字节', r[3]?.in === 256 && r[3].out === 256 && r[3].top.page === 0xff00 && r[3].top.usage === 3, JSON.stringify(r[3]));
    c('VID/PID 沿用 E24（上位机按它找设备），bcdDevice 0x0201 标明是笔 P1', dev.readUInt16LE(8) === 0xcafe && dev.readUInt16LE(10) === 0x4031 && dev.readUInt16LE(12) === 0x0201);
    c('配置描述符长度自洽', cfg.readUInt16LE(2) === cfg.length && cfg[4] === 5, `总长 ${cfg.length}，接口 ${cfg[4]}`);
  } },
  { id: 'A2', title: '上电、枚举、校准', run: async (b, c) => {
    await b.boot(); await b.tick(2000);
    const s = await b.read(), n = b.status.filter((x) => x.t > b.ms - 2000).length;
    c('状态报告约 10 Hz', n >= 19 && n <= 21, `2 s 内 ${n} 帧`);
    c('静置后完成校准', s.dev.calibrated === 1, `第 ${b.logs.find((l) => l.includes('已校准'))?.match(/\((\d+)\)/)?.[1]} ms`);
    c('外设都就绪时故障位为 0（E24 这里是 4：触觉未实现）', s.dev.faults === 0, `faults=${s.dev.faults}`);
    c('session 全程不变', b.sessions.length === 1, `${b.sessions.length} 个`);
    c('零偏估计接近注入值 0.4/-0.3/0.2', near(s.dev.bias[0], 0.4, 0.02) && near(s.dev.bias[1], -0.3, 0.02) && near(s.dev.bias[2], 0.2, 0.02), s.dev.bias.join(','));
  } },
  { id: 'A3', title: '不开上位机，当普通鼠标用', run: async (b, c) => {
    await b.boot();
    const t0 = b.ms; b.move(yawRight(30));
    await b.until(() => b.mouse.x !== 0, 200);
    c('转动后首个位移报告的固件内延迟', b.ms - t0 <= 15, `${b.ms - t0} ms（不含 USB 和系统）`);
    await b.tick(995); b.move([0, 0, 0]); await b.tick(300);
    c('转 30°：位移 ≈ 30×28 = 840 计数', near(b.mouse.x, 840, 45) && Math.abs(b.mouse.y) < 12, `x=${b.mouse.x} y=${b.mouse.y}`);
    const x0 = b.mouse.x; await b.tick(2000);
    c('静止不漂', Math.abs(b.mouse.x - x0) <= 1, `2 s 内 ${b.mouse.x - x0}`);
    const k0 = b.ms; b.key(1); await b.tick(40); c('按 L → 鼠标左键，去抖约 25 ms', b.mouse.b === 1 && near(b.mouse.edges[0].t - k0, 26, 3), `${b.mouse.edges[0].t - k0} ms`); b.key(0); await b.tick(40); c('松 L', b.mouse.b === 0);
  } },
  { id: 'A4', title: '调参通道（不接管）', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    const g = await b.wait(h.client.get());
    c('读回默认参数', g.cfg.sens === 28 && g.cfg.deadzone === 0.7 && g.cfg.accelHi === 250);
    const s = await b.wait(h.client.set({ ...g.cfg, sens: 33.337, deadzone: 0.84 }));
    c('写入后以设备回显为准（量化）', s.cfg.sens === 33.34 && s.cfg.deadzone === 0.8, JSON.stringify([s.cfg.sens, s.cfg.deadzone]));
    await b.wait(h.client.save());
    b.cmd('f nvs_fail 1');
    let e = ''; try { await b.wait(h.client.save()); } catch (x) { e = x.message; }
    c('NVS 失败给中文错误', e.includes('NVS'), e);
    b.cmd('f nvs_fail 0');
    await b.wait(h.client.calibrate());
    let st = (await b.wait(h.client.get())).state;
    c('校准中状态 = 1', st === 1, `state=${st}`);
    await b.tick(1300); st = (await b.wait(h.client.get())).state;
    c('静置 1.2 s 后恢复可用', st === 2, `state=${st}`);
    c('调参期间没发 HELLO/CLAIM', hellos(b) === 0 && h.link.owner === 'POINTER');
    b.move(yawRight(30)); await b.tick(500); b.move([0, 0, 0]); await b.tick(100);
    c('调参时系统光标照常动', b.mouse.x > 300, `x=${b.mouse.x}`);
    c('session 全程不变', b.sessions.length === 1);
  } },
  { id: 'A5', title: '接管 HOST、0x81 位移、交还', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    h.link.takeHost();
    const ms = await b.until(hostIs(h), 200);
    c('HELLO→CLAIM→HOST', ms >= 0 && ms < 30, `${ms} ms`);
    const x0 = b.mouse.reports, t1 = b.ms; b.move(yawRight(30));
    await b.until(() => h.frames > 0, 100);
    c('转动后首帧 0x81 的固件内延迟', b.ms - t1 <= 15, `${b.ms - t1} ms（不含 USB、浏览器）`);
    await b.tick(1000 - (b.ms - t1)); b.move([0, 0, 0]); await b.tick(300);
    c('0x81 位移守恒 ≈ 840', near(h.motion[0], 840, 45), `x=${h.motion[0]} y=${h.motion[1]}，${h.frames} 帧`);
    c('0x81 帧率不超过 250 Hz', h.frames <= 260, `${h.frames} 帧/s`);
    c('HOST 期间不发系统鼠标位移', b.mouse.reports - x0 <= 1, `${b.mouse.reports - x0} 个`);
    b.key(1); await b.tick(40); b.key(0); await b.tick(40);
    c('按键走事件，不走系统鼠标', h.keys.length === 2 && b.mouse.b === 0, JSON.stringify(h.keys));
    await b.tick(1000);
    const ka = (b.counts['out2:3'] ?? 0);
    c('KEEPALIVE 保活', ka >= 5 && h.link.owner === 'HOST', `${ka} 次`);
    h.link.recenter(); await b.tick(10);
    c('RECENTER 有 ACK', h.logs.some((l) => l.text.includes('RECENTER') && l.text.includes('OK')));
    h.link.releaseHost(); await b.tick(10);
    c('RELEASE 后立即回到系统鼠标', h.link.owner === 'POINTER' && (await b.read()).dev.owner === 0);
  } },
  { id: 'A6', title: '轴向向导全流程（错位安装，真实遥测）', run: async (b, c) => {
    b.mount = { p: [1, 2, 0], s: [1, -1, -1] }; b.dirty = true;
    await b.boot();
    const h = await host(b);
    const tel = new Telemetry({ onSample: () => { h.samples = (h.samples ?? 0) + 1; }, onLog: () => {} });
    await b.wait(tel.connect(b.port));
    const cfg = (await b.wait(h.client.get())).cfg;
    const acts = { flat: () => b.pose([0, 0, 1]), noseUp: () => b.pose([0, 1, 0]), rest: () => b.pose([0, 0, 1]),
      right: () => { b.pose([0, 0, 1]); b.move(yawRight(30)); setTimeout(() => b.move([0, 0, 0]), 1000); },
      up: () => { b.pose([0, 0, 1]); b.move([30, 0, 0]); setTimeout(() => b.move([0, 0, 0]), 1000); } };
    const ui = { step: (s) => new Promise((r) => { acts[s.id](); setTimeout(r, s.id === 'right' || s.id === 'up' ? 1 : 400); }), note: () => {} };
    const res = await b.wait(runWizard({ cfg, client: h.client, tel, ui }), 30000);
    c('向导推导并写入轴映射', res.applied.axisSrc.join() === '1,2,0' && res.applied.axisNeg === 6, JSON.stringify([res.applied.axisSrc, res.applied.axisNeg]));
    c('方向核对通过', res.passed, res.checks.map((k) => `${k.label} ${k.angle.toFixed(1)}°`).join('；'));
    c('遥测约 100 Hz，无解析丢弃', tel.dropped === 0 && h.samples > 800, `样本 ${h.samples}，丢弃 ${tel.dropped}`);
    b.pose([0, 0, 1]); await b.tick(200);
    const x0 = b.mouse.x; b.move(yawRight(30)); await b.tick(1000); b.move([0, 0, 0]); await b.tick(200);
    c('写入后向右转光标向右', b.mouse.x - x0 > 700, `dx=${b.mouse.x - x0}`);
    await b.wait(tel.close());
  } },
  { id: 'A7', title: '租约超时（页面卡 1 s）', run: async (b, c) => {
    await b.boot();
    const h = await host(b, { autoClaim: true });
    await b.until(hostIs(h), 100);
    const t0 = b.ms; h.link.stopKeepalive();
    const ms = await b.until(async () => (await b.read()).dev.owner === 0, 1000);
    c('约 750 ms 后设备自己交还系统鼠标', near(ms, 750, 210), `${ms} ms`);
    await b.until(hostIs(h), 1000);
    c('页面恢复后自动重新接管', h.link.owner === 'HOST', `+${b.ms - t0} ms`);
    c('新 session 生效', b.sessions.length === 2);
  } },
  { id: 'A8', title: '上位机 FEEDBACK → 振一下“确认”', run: async (b, c) => {
    await b.boot();
    const h = await host(b, { autoClaim: true });
    await b.until(hostIs(h), 100);
    c('caps 标记音频、触觉都可用', h.caps?.audio === true && h.caps?.haptic === true, JSON.stringify(h.caps));
    c('上电到现在马达没动过', (await b.read()).sim.motor_starts === 0);
    const sent = h.link.pulse(); await b.tick(5);
    let s = (await b.read()).sim;
    c('FEEDBACK 下发后 5 ms 内马达通电', !!sent && b.counts['out2:7'] === 1 && s.motor === 100 && s.motor_starts === 1, JSON.stringify([sent, s.motor, s.motor_starts]));
    await b.tick(200); s = (await b.read()).sim;
    c('“确认”样式：通电 60 ms 后自己停', s.motor === 0 && near(s.motor_on_ms, 60, 2) && s.motor_lra === 0, `通电 ${s.motor_on_ms} ms`);
    c('ACK 为 OK，没有被当成不支持', h.logs.some((l) => l.text.includes('FEEDBACK') && l.text.includes('OK')) && h.caps.haptic === true);
    await h.link.draw(true); await b.tick(10);
    c('DRAW 可用', h.logs.some((l) => l.text.includes('DRAW') && l.text.includes('OK')));
    await h.link.draw(false); await b.tick(10);
  } },
  { id: 'A9', title: '进下载模式', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    const r = await b.wait(h.client.download());
    c('先收到回复再重启', r.code === 0);
    await b.tick(120);
    c('固件写入 FORCE_DOWNLOAD 后重启', b.restart?.includes('download=1'), b.restart);
  } },

  { id: 'A10', title: '放在桌上时跟踪温漂', run: async (b, c) => {
    await b.boot(); await b.tick(1000);
    const x0 = b.mouse.x; b.cmd('f bias_z_mdps 500');   // 零偏 0.2 → 0.5 °/s，模拟升温
    await b.tick(30000);
    const z = (await b.read()).dev.bias[2];
    c('30 s 内零偏跟上', near(z, 0.5, 0.08), `Z 零偏 ${z.toFixed(3)} °/s`);
    c('跟踪期间光标基本不动', Math.abs(b.mouse.x - x0) <= 30, `漂 ${b.mouse.x - x0} 计数`);
  } },

  { id: 'L01', title: 'RELEASE 之后 750 ms：系统鼠标被打断', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    h.link.takeHost(); await b.until(hostIs(h), 100); await b.tick(500);
    const s0 = (await b.read()).dev.session;
    h.link.releaseHost(); await b.tick(300);
    b.key(1); await b.tick(40);                     // 交还后按住 L 拖动
    const pressed = b.mouse.b;
    await b.tick(1500);
    const s1 = (await b.read()).dev;
    c('拖动中左键保持按下', pressed === 1 && b.mouse.b === 1, `按下 ${pressed}，1.5 s 后 ${b.mouse.b}，沿 ${JSON.stringify(b.mouse.edges)}`);
    c('已交还后 session 不再变化', s1.session === s0, `0x${s0.toString(16)} → 0x${s1.session.toString(16)}`);
    c('已交还后 host_connected 清零', s1.host_connected === 0);
    b.key(0); await b.tick(60);
  } },
  { id: 'L02', title: '页面失焦后反复重连', run: async (b, c) => {
    await b.boot();
    const h = await host(b, { autoClaim: true });
    await b.until(hostIs(h), 100); await b.tick(300);
    const t0 = b.ms, sess0 = b.sessions.length;
    h.link.suspend();
    await b.tick(3000);
    b.key(1); await b.tick(40);
    const pressed = b.mouse.b;
    await b.tick(5000);
    const held = b.mouse.b; b.key(0); await b.tick(2000);
    const cuts = b.mouse.edges.filter((e) => e.t > t0 && e.to === 0).length;
    c('失焦期间不发 HELLO', hellos(b, t0 + 1) === 0, `10 s 内 ${hellos(b, t0 + 1)} 次`);
    c('失焦期间 session 不变', b.sessions.length === sess0, `多了 ${b.sessions.length - sess0} 次`);
    c('失焦期间系统鼠标按键不被切断', pressed === 1 && held === 1, `按下 ${pressed}，5 s 后 ${held}，切断 ${cuts} 次`);
    c('没有误报“设备未应答”', !h.states.some((s) => s.phase === 'error'), h.states.filter((s) => s.phase === 'error').map((s) => `${s.t - t0} ms: ${s.text}`)[0] ?? '');
    h.link.resume(); await b.until(hostIs(h), 2000);
    c('回到页面重新接管', h.link.owner === 'HOST');
  } },
  { id: 'L03', title: '断开再连接：旧监听器还活着', run: async (b, c) => {
    await b.boot();
    const h1 = await host(b);
    h1.link.takeHost(); await b.until(hostIs(h1), 100);
    await b.wait(h1.link.close());
    await b.tick(1000);
    const h2 = await host(b, { existing: b.hidDevice });
    h2.link.takeHost(); await b.until(hostIs(h2), 200);
    h1.motion = [0, 0]; h1.frames = 0; h2.motion = [0, 0];
    b.move(yawRight(30)); await b.tick(1000); b.move([0, 0, 0]); await b.tick(200);
    c('新连接收到全部位移', near(h2.motion[0], 840, 45), `x=${h2.motion[0]}`);
    c('已关闭的旧 HidLink 不再收到报告', h1.frames === 0, `旧链路仍收到 ${h1.frames} 帧，x=${h1.motion[0]}`);
  } },
  { id: 'A11', title: '晚几秒才打开串口，还能看到启动日志', run: async (b, c) => {
    await b.boot(); await b.tick(7000);             // 人打开串口总要几秒
    b.cmd('d 1'); await b.tick(800);
    const t = b.cdc;
    c('能看到 复位原因（查崩溃要用）', t.includes('复位原因'), `FIFO 只留最后 1024 字节，收到 ${Buffer.byteLength(t)} 字节，从“${t.slice(0, 24).replace(/\s+/g, ' ')}…”开始`);
    c('能看到 电池电压和 VBUS', t.includes('电池 39') && t.includes('VBUS 存在'), t.match(/电池[^\r\n]*/)?.[0]);
    c('能看到 I2C 探测结果（总线上只有 BMI270）', t.includes('I2C 探测：BMI270 0x68 ACK') && !t.includes('BQ25180') && !t.includes('DRV2605L'));
    c('能看到 BMI270 就绪', t.includes('BMI270 就绪'));
    c('能看到 陀螺仪已校准', t.includes('已校准'));
    b.cdc = '';
  } },
  { id: 'A12', title: '录音隐私闸门', run: async (b, c) => {
    await b.boot();
    const h = await host(b, { autoClaim: true });
    await b.until(hostIs(h), 100);
    const gate = async () => (await b.read()).sim;
    c('空闲时闸门关、不要时钟', (await gate()).mic_gate === 0 && (await gate()).mic_power === 0);
    h.link.record(true); await b.tick(100);
    c('没按 V：主机请求也打不开', (await gate()).mic_gate === 0 && (await gate()).gate_opens === 0);
    b.key(4); await b.tick(40);
    c('按住 V 但没请求：不开', (await gate()).mic_gate === 0);
    h.link.record(true); await b.tick(30);
    let s = await gate();
    c('请求后先上电，稳定前闸门关', s.mic_power === 1 && s.mic_gate === 0, JSON.stringify(s));
    await b.tick(40);
    c('50 ms 稳定后闸门开', (await gate()).mic_gate === 1);
    const t0 = b.ms; b.key(0); await b.tick(10);
    s = await gate();
    c('松键 10 ms 内关闸（规格目标）', s.mic_gate === 0 && s.gate_closed_ms - t0 <= 10, `${s.gate_closed_ms - t0} ms`);
    await b.tick(40);
    b.key(4); await b.tick(40); h.link.record(true); await b.tick(80);
    c('再次录音能打开', (await gate()).mic_gate === 1);
    h.link.suspend?.(); await b.tick(1000);
    c('切走页面或租约结束后闸门关', (await gate()).mic_gate === 0);
    b.key(0);
  } },
  { id: 'L05', title: 'IMU 任务先于 imu_init 启动', run: async (b, c) => {
    await b.boot();
    const s = (await b.read()).sim;
    c('bmi270_init 期间没有并发读传感器', s.race_reads === 0, `初始化期间 imu_read 被调用 ${s.race_reads} 次（模型 0.9 s）`);
  } },
  { id: 'L06', title: '电脑睡眠时位移累积，唤醒后光标跳', run: async (b, c) => {
    await b.boot(); await b.tick(100);
    const x0 = b.mouse.x;
    b.cmd('s 1'); await b.tick(50);
    b.move(yawRight(30)); await b.tick(2000); b.move([0, 0, 0]); await b.tick(50);
    const st = (await b.read()).dev;
    b.cmd('s 0'); await b.tick(300);
    c('挂起期间不累积位移', st.acc_x === 0, `acc_x=${st.acc_x}`);
    c('唤醒后光标不跳', Math.abs(b.mouse.x - x0) <= 2, `dx=${b.mouse.x - x0}`);
  } },
  { id: 'L07', title: 'CDC 暂停读取 100 ms（遥测整行性）', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    const tel = new Telemetry({ onSample: () => {}, onLog: () => {} });
    await b.wait(tel.connect(b.port)); await b.wait(h.client.telemetry(true)); await b.tick(500);
    b.cmd('f cdc_rate 0'); await b.tick(100); b.cmd('f cdc_rate 256'); await b.tick(500);
    const s = (await b.read()).sim;
    c('FIFO 满时整行丢弃，不写半行', s.cdc_partial === 0, `半行 ${s.cdc_partial} 次，解析丢弃 ${tel.dropped} 行`);
    await b.wait(tel.close());
  } },
  { id: 'L08', title: 'session 切换瞬间发配置（重试用了旧 session）', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    h.link.takeHost(); await b.until(hostIs(h), 100);
    h.link.wantHost = false; h.link.stopKeepalive();
    const s0 = (await b.read()).dev.session;
    await b.until(async () => (await b.read()).dev.session !== s0, 1000);
    let e = ''; try { await b.wait(h.client.get(), 2000); } catch (x) { e = x.message; }
    c('配置请求自动换到新 session', e === '', e);
  } },
  { id: 'L09', title: '慢速平移被零偏跟踪吃掉', run: async (b, c) => {
    await b.boot(); await b.tick(100);
    const x0 = b.mouse.x, rate = 2, secs = 6;
    b.move(yawRight(rate)); await b.tick(secs * 1000); b.move([0, 0, 0]);
    const moved = b.mouse.x - x0, want = rate * secs * 28, bias = (await b.read()).dev.bias[2];
    await b.tick(200); const x1 = b.mouse.x; await b.tick(5000); const back = b.mouse.x - x1;
    c('2 °/s 匀速 6 s 位移完整（±10%）', near(moved, want, want * 0.1), `应 ${want}，实得 ${moved}`);
    c('零偏不被运动带跑', near(bias, 0.2, 0.1), `Z 零偏 0.2 → ${bias.toFixed(2)} °/s`);
    c('停下后不回爬', Math.abs(back) <= 5, `5 s 内回爬 ${back} 计数`);
    b.cmd('f noise_mdps 400');                      // 手持：叠加约 0.4 °/s 手抖
    await b.tick(3000); const x2 = b.mouse.x;
    b.move(yawRight(1)); await b.tick(6000); b.move([0, 0, 0]); await b.tick(200);
    c('手持 1 °/s 慢移 6 s 位移基本完整（±25%）', near(b.mouse.x - x2, 168, 42), `应 168，实得 ${b.mouse.x - x2}`);
  } },
  { id: 'L10', title: 'IMU 运行中故障与恢复', run: async (b, c) => {
    await b.boot();
    const h = await host(b, { autoClaim: true });
    await b.until(hostIs(h), 100); await b.tick(200);
    b.cmd('f imu_fail_read 1'); await b.tick(1000);
    c('状态报告带 IMU 故障位', (h.last?.faults & 1) === 1, `faults=${h.last?.faults}`);
    b.cmd('f imu_fail_read 0'); await b.tick(1500);
    const d = (await b.read()).dev; const m0 = h.motion[0], f0 = h.frames;
    b.move(yawRight(30)); await b.tick(500); b.move([0, 0, 0]); await b.tick(100);
    const moved = h.frames > f0;
    c('故障位与实际行为一致（要么恢复且清位，要么真的停用）', ((d.faults & 1) === 1) !== moved, `faults=${d.faults}，日志说“停用指向”，恢复后仍出位移 ${h.motion[0] - m0}`);
  } },
  { id: 'L11', title: 'BMI270 初始化失败（虚焊）', run: async (b, c) => {
    b.cmd('f imu_fail_init 1');
    await b.boot(); await b.tick(5000);
    const s = await b.read();
    c('上报 IMU 故障，按键仍可用', (s.dev.faults & 1) === 1);
    c('不再空转读总线', s.sim.failed_reads < 20, `失败读 ${s.sim.failed_reads} 次（每次真机都打一条 I2C 错误日志）`);
  } },
  { id: 'L12', title: '按住 L 时点接管', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    b.key(1); await b.tick(40);
    h.link.takeHost(); await b.tick(3000);
    c('提示先松键，不误报设备无响应', !h.states.some((s) => s.phase === 'error'), h.states.at(-1)?.text);
    c('不影响正在按住的左键', b.mouse.b === 1, `沿 ${JSON.stringify(b.mouse.edges)}`);
    b.key(0); await b.tick(1500);
  } },
  { id: 'L13', title: 'HOST 时拔线再插', run: async (b, c) => {
    await b.boot();
    const h = await host(b, { autoClaim: true });
    await b.until(hostIs(h), 100);
    b.key(1); await b.tick(40);
    b.unplug(); await b.tick(100);
    c('页面进入断开状态，按键不悬挂', h.states.at(-1).phase === 'lost' && h.link.buttons === 0, JSON.stringify(h.states.at(-1)));
    b.key(0); await b.tick(100); b.cmd('m 1'); await b.tick(200);
    const d = (await b.read()).dev;
    c('固件回到普通鼠标、输入已清', d.owner === 0 && d.host_connected === 0 && d.hid_buttons === 0);
  } },
  { id: 'P1', title: '电量与 VBUS：状态报告和配置通道', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    const st = b.status.at(-1);
    c('状态报告带电量（协议 v1 原有字段）', st.battValid && near(st.battMv, 3900, 8) && st.socQ8 === 66 * 256, JSON.stringify([st.battMv, st.socQ8 / 256, st.battValid]));
    let p = penStatus(await b.wait(h.client.request(PEN_OP.STATUS)));
    c('0x1A 读回电压、百分比、VBUS', p.valid && p.vbus && near(p.mv, 3900, 8) && p.percent === 66 && !p.low && !p.cutoff, JSON.stringify(p));
    c('ADC 引脚电压 = 电池 / 2，样本离散在噪声范围内', near(p.pinMv, 1950, 4) && p.spread <= 6, `引脚 ${p.pinMv} mV，离散 ${p.spread} mV`);
    b.cmd('f batt_mv 4150'); await b.tick(4100);
    p = penStatus(await b.wait(h.client.request(PEN_OP.STATUS)));
    c('显示值做了平滑：4 s（两轮采样）后走了不到一半', p.mv > 3950 && p.mv < 4040, `${p.mv} mV`);
    await b.tick(20000);
    p = penStatus(await b.wait(h.client.request(PEN_OP.STATUS)));
    c('约 24 s（2 s 采一次，四分之一步长）后跟上', near(p.mv, 4150, 15) && p.percent >= 95, `${p.mv} mV ${p.percent}%`);
    c('插着 USB 且接近满电：灯效为“已充满”', p.ledState === LED.FULL && (await b.read()).sim.led[1] > 0, `灯效 ${p.ledState}`);
    b.cmd('f vbus 0'); await b.tick(40);
    p = penStatus(await b.wait(h.client.request(PEN_OP.STATUS)));
    c('VBUS 拔掉 20 ms 去抖后生效', p.vbus === false && p.ledState === LED.IDLE, JSON.stringify([p.vbus, p.ledState]));
    c('读电量不影响指向参数通道', (await b.wait(h.client.get())).cfg.sens === 28);
    c('调试期间没发 HELLO/CLAIM', hellos(b) === 0 && h.link.owner === 'POINTER');
  } },
  { id: 'P2', title: '试振与设灯（配置通道 0x1B / 0x1C）', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    let p = penStatus(await b.wait(h.client.request(PEN_OP.VIB, vibPayload(2, 100)))); await b.tick(400);
    let s = (await b.read()).sim;
    c('“连击”：两下各 50 ms', p.vibOk && s.motor_starts === 2 && near(s.motor_on_ms, 100, 3) && s.motor === 0, `${s.motor_starts} 下，共 ${s.motor_on_ms} ms`);
    await b.wait(h.client.request(PEN_OP.VIB, vibPayload(4, 50, 2))); await b.tick(30);
    s = (await b.read()).sim;
    c('LRA 方式、强度 50%：长振基础强度 70% × 50% = 35%，不加起转助推', s.motor === 35 && s.motor_lra === 1, `强度 ${s.motor} lra=${s.motor_lra}`);
    await b.tick(700);
    await b.wait(h.client.request(PEN_OP.VIB, vibPayload(4, 50, 1))); await b.tick(5);
    s = (await b.read()).sim;
    c('ERM 方式：头 15 ms 按 100% 助推起转', s.motor === 100 && s.motor_lra === 0, `强度 ${s.motor}`);
    await b.tick(25);
    c('助推结束后回到设定强度 35%', (await b.read()).sim.motor === 35);
    await b.tick(700);
    c('非法参数被固件拒绝，中文报错', (await failText(b, h.client.request(PEN_OP.VIB, rawVib(9, 100)))).includes('参数超出范围'));
    c('口令不对不振', (await failText(b, h.client.request(PEN_OP.VIB, new Uint8Array(16)))).includes('参数超出范围') && (await b.read()).sim.motor === 0);

    p = penStatus(await b.wait(h.client.request(PEN_OP.LED, ledPayload(2, 0, [255, 0, 0], 300)))); await b.tick(20);
    s = (await b.read()).sim;
    c('强制颜色：只有红色通道亮，且不超过亮度上限 40%', s.led[0] === 102 && s.led[1] === 0 && s.led[2] === 0, s.led.join(','));
    await b.tick(400); p = penStatus(await b.wait(h.client.request(PEN_OP.STATUS)));
    c('300 ms 到期自动回到正常灯效', p.ledForce === 0 && p.ledState === LED.CHARGING, JSON.stringify([p.ledForce, p.ledState]));
    await b.wait(h.client.request(PEN_OP.LED, ledPayload(1, LED.RECORDING))); await b.tick(20);
    c('强制状态（不限时）：录音灯效 = 红色常亮', (await b.read()).sim.led.join() === '102,0,0');
    await b.tick(3000);
    c('不限时的强制会一直保持', penStatus(await b.wait(h.client.request(PEN_OP.STATUS))).ledForce === 1);
    await b.wait(h.client.request(PEN_OP.LED, ledPayload(0, 0))); await b.tick(20);
    c('回到自动', penStatus(await b.wait(h.client.request(PEN_OP.STATUS))).ledState === LED.CHARGING);
  } },
  { id: 'P3', title: '状态灯跟随业务状态；录音时不振动', run: async (b, c) => {
    await b.tick(400); b.cmd('m 1'); await b.tick(600);
    const h = await host(b);
    const led = async () => penStatus(await b.wait(h.client.request(PEN_OP.STATUS))).ledState;
    c('校准完成前：白色闪烁“请放稳”', (await led()) === LED.CALIBRATING);
    await b.tick(2500);
    c('校准完成、插着 USB：橙色呼吸', (await led()) === LED.CHARGING);
    b.cmd('f vbus 0'); await b.tick(40);
    c('没插 USB：待机蓝色呼吸', (await led()) === LED.IDLE);
    const s0 = (await b.read()).sim; await b.tick(2000); const s1 = (await b.read()).sim;
    c('呼吸灯在变化，只有蓝绿通道', s1.led_writes - s0.led_writes > 50 && s1.led[0] === 0 && s1.led[2] > 0, `2 s 内改写 ${s1.led_writes - s0.led_writes} 次，当前 ${s1.led.join(',')}`);
    h.link.takeHost(); await b.until(hostIs(h), 200); await b.tick(20);
    c('上位机接管：青色常亮', (await led()) === LED.HOST);
    b.key(4); await b.tick(40); h.link.record(true); await b.tick(20);
    let s = (await b.read()).sim;
    c('已请求录音、麦克风未稳定：灯效为“等麦克风”', s.mic_power === 1 && s.mic_gate === 0 && (await led()) === LED.MIC_WAIT);
    await b.tick(60); s = (await b.read()).sim;
    c('闸门打开的同时红灯常亮', s.mic_gate === 1 && s.led.join() === '102,0,0', s.led.join(','));
    const m0 = s.motor_starts;
    h.link.pulse(); await b.tick(20);
    c('录音中上位机要求振动：控制核心回 CONFLICT，马达不动', (await b.read()).sim.motor_starts === m0 && h.logs.some((l) => l.text.includes('FEEDBACK') && l.text.includes('CONFLICT')));
    const busy = await failText(b, h.client.request(PEN_OP.VIB, vibPayload(1, 100)));
    c('录音中试振也被拒绝（马达噪声会进麦克风）', busy.includes('忙') && (await b.read()).sim.motor_starts === m0, busy);
    const t0 = b.ms; b.key(0); await b.tick(15); s = (await b.read()).sim;
    c('松开 V：15 ms 内红灯熄灭，回到接管灯效', s.mic_gate === 0 && s.led[0] === 0 && s.led[2] > 0, `${b.ms - t0} ms 后 ${s.led.join(',')}`);
    await b.tick(100); h.link.pulse(); await b.tick(100);
    c('录音结束后振动恢复', (await b.read()).sim.motor_starts === m0 + 1);
    b.cmd('f imu_fail_read 1'); await b.tick(1200);
    c('IMU 故障：品红双闪', (await b.read()).dev.faults === 1 && penStatus(await b.wait(h.client.request(PEN_OP.STATUS))).ledState === LED.ERROR);
  } },
  { id: 'P4', title: '振动连续通电上限（上位机狂发 FEEDBACK）', run: async (b, c) => {
    await b.boot();
    const h = await host(b, { autoClaim: true });
    await b.until(hostIs(h), 100);
    // 每 40 ms 发一次 FEEDBACK，“确认”样式 60 ms，首尾相接，想让马达一直转
    let cut = -1, resume = -1, on = false; const t0 = b.ms;
    for (let i = 0; i < 4000; i++) {
      if (i % 40 === 0) h.link.pulse();
      await b.tick(1);
      const m = (await b.read()).sim.motor > 0;
      if (on && !m && cut < 0) cut = b.ms - t0;
      if (!on && m && cut >= 0 && resume < 0) resume = b.ms - t0;
      on = m;
    }
    const s = (await b.read()).sim;
    c('连续通电约 1900 ms 时被样式逻辑强制关断', near(cut, 1900, 15) && near(s.motor_longest_ms, 1900, 10), `第 ${cut} ms 关断，最长连续 ${s.motor_longest_ms} ms`);
    c('任何一段连续通电都没超过 2 s', s.motor_longest_ms < 2000);
    c('先动作的是逻辑层上限，驱动层硬时限没被用到', s.motor_limit === 0);
    c('冷却 500 ms 内拒绝再振', resume - cut >= 500 && resume - cut <= 545, `停了 ${resume - cut} ms`);
    c('只限制单次连续通电：冷却后可以再振（长期占空比不设上限）', s.motor_starts === 2 && s.motor_on_ms < 3600, `4 s 内通电 ${s.motor_on_ms} ms，${s.motor_starts} 段`);
    await b.tick(1000);
    c('停发后马达保持关', (await b.read()).sim.motor === 0);
    c('期间按键、会话正常', b.sessions.length <= 2 && h.link.owner === 'HOST');
  } },
  { id: 'P5', title: '低电提醒与关机保护', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    const stat = async () => penStatus(await b.wait(h.client.request(PEN_OP.STATUS)));
    // 插着 USB 把电池拉到关机门限以下：只报低电，不进深睡
    b.cmd('f batt_mv 3000'); await b.tick(9000);
    let p = await stat(), s = await b.read();
    c('插着 USB：报低电但不关机', p.low && !p.cutoff && !b.sleep && s.sim.sleeping === 0, JSON.stringify([p.low, p.cutoff, p.mv]));
    c('插着 USB：灯效仍是“插着 USB”，不振动', p.ledState === LED.CHARGING && s.sim.motor_starts === 0, `灯效 ${p.ledState}，马达 ${s.sim.motor_starts} 次`);
    // 回到正常电压，清掉低电
    b.cmd('f batt_mv 3900'); await b.tick(9000);
    c('电压回升并连续确认后退出低电', (await stat()).low === false);
    // 拔 USB 用电池（模拟器里 USB 数据仍连着，便于读状态；真机拔线后要靠 BLE 或串口看）
    b.cmd('f vbus 0'); await b.tick(100);
    b.cmd('f batt_mv 3250'); await b.tick(4100);
    c('单次或两次低读数不报低电（要连续 3 次）', (await stat()).low === false);
    await b.tick(2500);
    p = await stat(); s = await b.read();
    c('连续 3 次低于 3.3 V：报低电，红灯慢闪', p.low && !p.cutoff && p.ledState === LED.LOW, JSON.stringify([p.low, p.cutoff, p.ledState, p.mv]));
    c('进入低电时振一次“警告”（三下）', s.sim.motor_starts === 3 && near(s.sim.motor_on_ms, 540, 6), `${s.sim.motor_starts} 下，共 ${s.sim.motor_on_ms} ms`);
    c('状态报告的电量字段同步变化', b.status.at(-1).battValid && b.status.at(-1).battMv < 3500, `${b.status.at(-1).battMv} mV`);
    await b.tick(10000);
    c('低电持续期间不重复振动、不关机', (await b.read()).sim.motor_starts === 3 && !b.sleep);
    // 继续掉到 3.1 V 以下
    b.cmd('f batt_mv 3050'); const t0 = b.ms;
    const ms = await b.until(() => !!b.sleep, 12000);
    c('没插 USB 且连续 3 次低于 3.1 V：进深睡', ms >= 0 && near(b.ms - t0, 6000, 2200), `${b.ms - t0} ms 后 ${b.sleep}`);
    c('低电保护只允许插 USB 唤醒，不开按键唤醒', b.sleep?.includes('key_wake=0'), b.sleep);
    s = await b.read();
    c('进深睡前马达关、灯灭', s.sim.motor === 0 && s.sim.led.join() === '0,0,0' && s.sim.sleeping === 1);
    c('日志里说明了原因', b.logs.some((l) => l.includes('关机门限') && l.includes('深睡')));
  } },
  { id: 'P6', title: '没接电池 / 电量 ADC 异常', run: async (b, c) => {
    b.cmd('f batt_mv 150'); b.cmd('f vbus 0');
    await b.boot();
    const h = await host(b);
    await b.tick(20000);
    const p = penStatus(await b.wait(h.client.request(PEN_OP.STATUS))), s = await b.read();
    c('读数过低：标为无效，不报低电', !p.valid && p.absent && !p.low && !p.cutoff, JSON.stringify(p));
    c('绝不因为读数异常进深睡', !b.sleep && s.sim.sleeping === 0);
    c('状态报告 battery_valid = 0，电压字段为 0（不显示成空电池）', b.status.at(-1).battValid === false && b.status.at(-1).battMv === 0);
    c('其余功能照常：指向已校准，没有故障位', s.dev.calibrated === 1 && s.dev.faults === 0);
    c('没有误触发低电振动', s.sim.motor_starts === 0);
  } },
  { id: 'P7', title: '上位机 AI 笔面板（pen.js）：探测、轮询、试振、设灯', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    let hidden = false;
    const panel = new PenPanel({ client: h.client, isHidden: () => hidden });
    const reads = () => b.counts[`out3:${OP.PEN}`] ?? 0;
    const t0 = b.ms; await b.wait(panel.start());
    c('探测成功：认出 AI 笔，读到电量和 VBUS', panel.phase === 'ready' && panel.pen.valid && panel.pen.vbus && near(panel.pen.mv, 3900, 8) && panel.pen.percent === 66, JSON.stringify([panel.phase, panel.pen]));
    c('探测往返远小于面板的探测超时（400 ms）', b.ms - t0 <= 20, `${b.ms - t0} ms`);
    await b.tick(10000);
    c('之后每 2.5 s 读一次，不多发', reads() === 5, `10 s 内共 ${reads()} 帧（含探测）`);
    hidden = true; const n0 = reads(); await b.tick(6000);
    c('页面不可见时不发帧', reads() === n0 && panel.paused, `${reads() - n0} 帧`);
    hidden = false; panel.wake(); await b.tick(30);
    c('回到前台立刻续读', reads() === n0 + 1);
    c('面板自己不发 HELLO/CLAIM，不抢系统鼠标', hellos(b) === 0 && h.link.owner === 'POINTER');
    const m0 = (await b.read()).sim.motor_starts;
    const okVib = await b.wait(panel.vib(2, 100, 0));
    c('面板试振“连击”：固件接受，回显播放中', okVib && panel.pen.vibActive && panel.pen.vibOk && panel.error === '', panel.error);
    await b.tick(450);
    let s = (await b.read()).sim;
    c('马达真的转了两下，共约 100 ms', s.motor_starts === m0 + 2 && near(s.motor_on_ms, 100, 3) && s.motor === 0, `${s.motor_starts - m0} 下，共 ${s.motor_on_ms} ms`);
    c('播放期间面板读得更勤，已经读回“空闲”', panel.pen.vibActive === false);
    const okLed = await b.wait(panel.led(2, 0, [0, 0, 255], 500)); await b.tick(30);
    s = (await b.read()).sim;
    c('面板设自选颜色：只有蓝色通道亮（亮度上限 40%）', okLed && s.led.join() === '0,0,102' && panel.pen.ledForce === 2, s.led.join(','));
    await b.tick(700);
    c('500 ms 到期后面板自己读回“自动”', panel.pen.ledForce === 0 && panel.pen.ledState === LED.CHARGING, JSON.stringify([panel.pen.ledForce, panel.pen.ledState]));
    await b.wait(panel.led(1, LED.RECORDING)); await b.tick(2600);
    c('指定状态（不限时）：下一轮轮询读回红灯', panel.pen.ledForce === 1 && panel.pen.ledState === LED.RECORDING && panel.pen.rgb.join() === '102,0,0', JSON.stringify(panel.pen.rgb));
    await b.wait(panel.led(0)); await b.tick(400);
    c('回到自动', panel.pen.ledForce === 0 && panel.pen.ledState === LED.CHARGING);
    c('面板拦下越界参数，不发给设备', (await b.wait(panel.led(1, 99))) === false && panel.error.includes('灯效状态') && (await b.wait(panel.vib(1, 0))) === false && panel.error.includes('强度'));
    c('轮询期间指向参数通道照常', (await b.wait(h.client.get())).cfg.sens === 28);
    // 录音（等麦克风）时试振：固件回“忙”，面板显示原因并采用回复里的状态
    h.link.takeHost(); await b.until(hostIs(h), 200); await b.tick(20);
    b.key(4); await b.tick(40); h.link.record(true); await b.tick(20);
    const m1 = (await b.read()).sim.motor_starts;
    const okBusy = await b.wait(panel.vib(1, 100));
    c('录音时试振被拒：面板报“忙”，马达不动', okBusy === false && panel.error.includes('忙') && (await b.read()).sim.motor_starts === m1, panel.error);
    c('“忙”的回复里带着当下的笔状态（灯效已是录音相关）', panel.pen.ledState === LED.MIC_WAIT || panel.pen.ledState === LED.RECORDING, `灯效 ${panel.pen.ledState}`);
    b.key(0); await b.tick(100); h.link.releaseHost(); await b.tick(100);
    panel.stop(); const n1 = reads(); await b.tick(6000);
    c('面板停止后不再发帧', reads() === n1 && panel.phase === 'off');
  } },
  { id: 'T1', title: '书写模式默认关：霍尔不供电，不落笔；遥测行兼容现有上位机', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    let t = await tipReq(b, h), s = await b.read();
    c('默认模式关，霍尔没供电', t.mode === TIP.OFF && !t.powered && !t.zeroed && t.driverOk && s.sim.tip_on === 0 && s.sim.tip_power_ons === 0, JSON.stringify(t));
    c('默认门限 40 / 25、量程 200 mV', t.downThr === 40 && t.upThr === 25 && t.fullScale === 200);
    press(b, 900); await b.tick(1000);
    t = await tipReq(b, h); s = await b.read();
    c('没供电时 ADC 上是什么都不算落笔，也不采样', !t.down && t.pressure === 0 && b.mouse.b === 0 && s.sim.tip_samples === 0, `样本 ${s.sim.tip_samples}`);
    c('没供电时取零点被明确拒绝', (await failText(b, h.client.request(TIP_OP, tipSub(1)))) !== '');
    const tel = new Telemetry({ onSample: (d) => { (h.tel ??= []).push(d); }, onLog: () => {} });
    await b.wait(tel.connect(b.port)); await b.wait(h.client.telemetry(true)); await b.tick(500);
    c('imu 遥测行多了 p / pd / pmv 三个字段，现有 telemetry.js 照常解析、没有丢弃', tel.dropped === 0 && h.tel.length > 40 && h.tel.every((d) => d.p === 0 && d.pd === 0 && d.pmv === 0), `样本 ${h.tel.length}，丢弃 ${tel.dropped}`);
    await b.wait(tel.close());
    c('读笔尖状态不影响指向参数和电量通道', (await b.wait(h.client.get())).cfg.sens === 28 && penStatus(await b.wait(h.client.request(PEN_OP.STATUS))).valid);
  } },
  { id: 'T2', title: '模式 1 落笔即左键：边写边出笔画', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    let t = await tipOn(b, h, TIP.CLICK);
    let s = await b.read();
    c('开模式后霍尔上电并自动取到零点', t.mode === TIP.CLICK && t.powered && t.zeroed && near(t.base, 1650, 2) && t.pressure < 10 && s.sim.tip_on === 1 && s.sim.tip_power_ons === 1, JSON.stringify(t));
    c('采样约 200 Hz', near(s.sim.tip_samples, 80, 8), `约 400 ms 内 ${s.sim.tip_samples} 个`);
    c('取零期间没有误按左键', b.mouse.b === 0 && b.mouse.edges.length === 0);
    // 对照：先空转 1 s 量位移
    b.move(yawRight(30)); await b.tick(1000); b.move([0, 0, 0]); await b.tick(300);
    const x1 = b.mouse.x;
    // 转动中途落笔 400 ms 再抬笔（负方向偏移 120 mV）
    b.move(yawRight(30)); await b.tick(300);
    const t0 = b.ms; press(b, 1530);
    const lat = await b.until(() => b.mouse.b === 1, 100);
    c('落笔后 25 ms 内按下鼠标左键', lat >= 0 && lat <= 25, `${lat} ms`);
    await b.tick(50);                                       // 读数过一阶低通，落笔判定时还没走完
    t = await tipReq(b, h);
    c('压力 = 偏移 120 mV / 量程 200 mV ≈ 614', t.down && near(t.pressure, 614, 12) && near(t.raw, 1530, 2), `${t.pressure}`);
    await b.tick(400 - (b.ms - t0)); const t1 = b.ms; press(b, 1650);
    const rel = await b.until(() => b.mouse.b === 0, 100);
    c('抬笔后 30 ms 内松开左键', rel >= 0 && rel <= 30, `${rel} ms`);
    await b.tick(1000 - (b.ms - (t0 - 300))); b.move([0, 0, 0]); await b.tick(300);
    const x2 = b.mouse.x - x1;
    c('落笔、抬笔不冻结光标：这 1 s 的位移和对照组一样（笔画开头不被吃掉）', near(x2, x1, 12), `对照 ${x1}，带落笔 ${x2}`);
    c('整个过程只有一次按下、一次松开', b.mouse.edges.length === 2 && b.mouse.edges[0].to === 1 && b.mouse.edges[1].to === 0, JSON.stringify(b.mouse.edges));
    // 对照：物理 L 键的按下沿会触发点击稳定（冻结约 70 ms），位移明显变少
    const x3a = b.mouse.x; b.move(yawRight(30)); await b.tick(300); b.key(1); await b.tick(400); b.key(0); await b.tick(300); b.move([0, 0, 0]); await b.tick(300);
    c('对照：物理 L 键仍然有点击稳定（位移比不按键少）', b.mouse.x - x3a < x1 - 40, `${b.mouse.x - x3a} 对 ${x1}`);
    // 正方向偏移同样算落笔（磁铁装向不定）
    press(b, 1770); await b.tick(40);
    c('电压往高处偏同样落笔', b.mouse.b === 1 && (await tipReq(b, h)).down);
    press(b, 1650); await b.tick(60);
    c('回到基线抬笔', b.mouse.b === 0);
    c('没发 HELLO/CLAIM，系统鼠标一直归设备', hellos(b) === 0 && h.link.owner === 'POINTER');
    // 关掉模式：断电
    press(b, 1530); await b.tick(40);
    t = await tipReq(b, h, tipMode(TIP.OFF)); await b.tick(20);
    c('落笔中关掉书写模式：左键马上松开，霍尔断电', b.mouse.b === 0 && !t.powered && !t.down && (await b.read()).sim.tip_on === 0);
  } },
  { id: 'T3', title: '落笔 / 抬笔回差：压力在门限之间晃不抖动', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    b.cmd('f tip_noise 0');                                // 这一条把噪声关掉，偏移量才能卡在门限边上
    await tipOn(b, h, TIP.CLICK);
    press(b, 1650 + 7); await b.tick(500);                 // 7 mV ≈ 36，没到落笔门限 40
    c('没到落笔门限不按键', b.mouse.b === 0 && (await tipReq(b, h)).pressure === 36);
    press(b, 1650 + 9); await b.tick(40);                  // 9 mV ≈ 46
    c('越过落笔门限：按下', b.mouse.b === 1);
    for (let i = 0; i < 100; i++) { press(b, 1650 + (i % 2 ? 7 : 6)); await b.tick(20); }   // 31–36，在 25 和 40 之间
    c('在两个门限之间晃 2 s：保持按下，没有多余的沿', b.mouse.b === 1 && b.mouse.edges.length === 1, JSON.stringify(b.mouse.edges));
    press(b, 1650 + 4); await b.tick(40);                  // 4 mV ≈ 20，低于抬笔门限 25
    c('低于抬笔门限：松开', b.mouse.b === 0 && b.mouse.edges.length === 2);
    for (let i = 0; i < 100; i++) { press(b, 1650 + (i % 2 ? 7 : 6)); await b.tick(20); }
    c('再回到两个门限之间：保持松开', b.mouse.b === 0 && b.mouse.edges.length === 2);
    // 带噪声（±3 mV）压在量程中段：稳稳按住
    b.cmd('f tip_noise 3'); press(b, 1750); await b.tick(3000);
    c('有噪声时按住 3 s 不掉键', b.mouse.b === 1 && b.mouse.edges.length === 3, JSON.stringify(b.mouse.edges.slice(2)));
    press(b, 1650); await b.tick(3000);
    c('有噪声时抬笔 3 s 不误按', b.mouse.b === 0 && b.mouse.edges.length === 4);
    // 单拍毛刺（一个样本偏 24 mV，约为落笔门限的 3 倍）
    b.cmd('f tip_noise 0');
    for (let i = 0; i < 20; i++) { press(b, 1674); await b.tick(5); press(b, 1650); await b.tick(95); }
    c('单个样本的毛刺不算落笔', b.mouse.edges.length === 4, `${b.mouse.edges.length - 4} 个多余的沿`);
  } },
  { id: 'T4', title: '模式 2 只上报：不动鼠标键，压力走遥测和配置通道', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    const tel = new Telemetry({ onSample: (d) => { h.sample = d; }, onLog: () => {} });
    await b.wait(tel.connect(b.port)); await b.wait(h.client.telemetry(true));
    await tipOn(b, h, TIP.REPORT);
    c('抬笔时遥测 pd=0，pmv 是霍尔读数', h.sample.pd === 0 && h.sample.p < 10 && near(h.sample.pmv, 1650, 2), JSON.stringify([h.sample.p, h.sample.pd, h.sample.pmv]));
    press(b, 1750); await b.tick(100);
    const t = await tipReq(b, h);
    c('落笔：配置通道读到落笔和压力 ≈ 512', t.down && near(t.pressure, 512, 12) && t.mode === TIP.REPORT, `${t.pressure}`);
    c('落笔：遥测行 pd=1、p ≈ 512、pmv ≈ 1750', h.sample.pd === 1 && near(h.sample.p, 512, 12) && near(h.sample.pmv, 1750, 2), JSON.stringify([h.sample.p, h.sample.pd, h.sample.pmv]));
    c('鼠标左键没有动', b.mouse.b === 0 && b.mouse.edges.length === 0);
    b.move(yawRight(30)); await b.tick(500); b.move([0, 0, 0]); await b.tick(200);
    c('指向照常', b.mouse.x > 300 && b.mouse.b === 0);
    press(b, 1650); await b.tick(100);
    c('抬笔：遥测 pd 回 0', h.sample.pd === 0 && h.sample.p < 10);
    c('遥测全程没有被上位机丢弃的行', tel.dropped === 0);
    await b.wait(tel.close());
  } },
  { id: 'T5', title: '书写模式与控制核心共处：物理 L 键取或、接管期间不发键、先抬笔才算', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    await tipOn(b, h, TIP.CLICK);
    // 物理 L 与落笔取或
    b.key(1); await b.tick(40); press(b, 1750); await b.tick(40);
    c('L 键按着时落笔：左键保持按下，没有多余的沿', b.mouse.b === 1 && b.mouse.edges.length === 1);
    b.key(0); await b.tick(60);
    c('松开 L 键但笔还压着：左键仍按下', b.mouse.b === 1 && b.mouse.edges.length === 1);
    press(b, 1650); await b.tick(60);
    c('抬笔后才松开', b.mouse.b === 0 && b.mouse.edges.length === 2);
    b.key(2); await b.tick(40); press(b, 1750); await b.tick(40);
    c('右键 + 落笔 = 左右键同时按下', b.mouse.b === 3);
    b.key(0); press(b, 1650); await b.tick(80);
    // 上位机接管期间
    const e0 = b.mouse.edges.length, r0 = b.mouse.reports;
    h.link.takeHost(); await b.until(hostIs(h), 200);
    press(b, 1750); await b.tick(300);
    c('上位机接管期间落笔：不发系统鼠标键（沿用控制核心的规则）', b.mouse.b === 0 && b.mouse.edges.length === e0 && b.mouse.reports - r0 <= 1);
    c('接管期间落笔不产生按键事件（按键事件只属于四个实体键）', h.keys.length === 0, JSON.stringify(h.keys));
    b.key(8); await b.tick(40); b.key(0); await b.tick(40);
    c('实体键的事件照常上报', h.keys.length === 2, JSON.stringify(h.keys));
    c('接管期间仍能读到落笔和压力', (await tipReq(b, h)).down);
    h.link.releaseHost(); await b.tick(600);
    c('交还时笔还压着：不会突然按下左键', b.mouse.b === 0 && h.link.owner === 'POINTER');
    press(b, 1650); await b.tick(60); press(b, 1750); await b.tick(60);
    c('抬笔再落笔后恢复', b.mouse.b === 1);
    // 压着笔拔线再插
    b.unplug(); await b.tick(200); b.cmd('m 1'); await b.tick(400);
    c('压着笔时 USB 重连：左键不按下', b.mouse.b === 0, JSON.stringify(b.mouse.edges.slice(-2)));
    press(b, 1650); await b.tick(60); press(b, 1750); await b.tick(60);
    c('重连后抬笔再落笔恢复', b.mouse.b === 1);
    press(b, 1650); await b.tick(60);
    // 录音隐私闸门不受影响
    const h2 = await host(b, { existing: b.hidDevice, autoClaim: true });
    await b.until(hostIs(h2), 200);
    b.key(4); await b.tick(40); h2.link.record(true); await b.tick(100);
    press(b, 1750); await b.tick(100);
    let s = await b.read();
    c('录音中落笔：闸门照常开着，不发鼠标键', s.sim.mic_gate === 1 && b.mouse.b === 0);
    b.key(0); await b.tick(20);
    c('松开 V：闸门照常关', (await b.read()).sim.mic_gate === 0);
    press(b, 1650);
  } },
  { id: 'T6', title: '饱和、没焊霍尔、驱动失败', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    press(b, 60);                                           // 霍尔没输出（没焊、供电没上来）
    let t = await tipOn(b, h, TIP.CLICK); await b.tick(2000); t = await tipReq(b, h);
    c('读数在饱和区：置饱和标志，取不到零点，不落笔', t.sat && !t.zeroed && !t.down && t.pressure === 0 && b.mouse.b === 0, JSON.stringify(t));
    press(b, 3200); await b.tick(1000); t = await tipReq(b, h);
    c('贴着电源轨同样', t.sat && !t.zeroed && b.mouse.b === 0);
    press(b, 1400); await b.tick(500); t = await tipReq(b, h);
    c('读数回到线性区后自动取到零点（基线不必是 VCC/2）', !t.sat && t.zeroed && near(t.base, 1400, 2));
    press(b, 60); await b.tick(60); t = await tipReq(b, h);
    c('运行中压到饱和：压力封顶 1023、饱和标志置位、仍算落笔', t.sat && t.down && t.pressure === 1023 && b.mouse.b === 1);
    press(b, 1400); await b.tick(60); t = await tipReq(b, h);
    c('回到基线：标志清除、抬笔，基线没被饱和读数带跑', !t.sat && !t.down && b.mouse.b === 0 && near(t.base, 1400, 2));
  } },
  { id: 'T6b', title: '笔尖驱动初始化失败', run: async (b, c) => {
    b.cmd('f tip_fail 1');
    await b.boot();
    const h = await host(b);
    const e = await failText(b, h.client.request(TIP_OP, tipMode(TIP.CLICK)));
    const t = await tipReq(b, h), s = await b.read();
    c('开书写模式被拒绝，状态里“驱动可用”为 0', e !== '' && !t.driverOk && t.mode === TIP.OFF && !t.powered, e);
    c('霍尔保持断电，其余功能照常', s.sim.tip_on === 0 && s.dev.calibrated === 1 && s.dev.faults === 0);
    c('日志里有说明', b.logs.some((l) => l.includes('笔尖压感初始化失败')));
  } },
  { id: 'T7', title: '取零点、门限与量程、保存', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    await tipOn(b, h, TIP.REPORT);
    press(b, 1700); await b.tick(100);
    let t = await tipReq(b, h);
    c('偏移 50 mV、量程 200 mV：压力 ≈ 256', near(t.pressure, 256, 10) && t.down, `${t.pressure}`);
    t = await tipReq(b, h, tipLevels(40, 25, 100)); await b.tick(50); t = await tipReq(b, h);
    c('量程改成 100 mV：同样的偏移压力 ≈ 512，基线保留', near(t.pressure, 512, 16) && t.fullScale === 100 && near(t.base, 1650, 2), `${t.pressure}`);
    t = await tipReq(b, h, tipLevels(700, 600, 100)); await b.tick(50); t = await tipReq(b, h);
    c('门限改成 700 / 600：512 低于抬笔门限，抬笔', !t.down && t.downThr === 700 && t.upThr === 600);
    c('非法门限（抬笔 ≥ 落笔）被固件拒绝', (await failText(b, h.client.request(TIP_OP, tipLevels(100, 100, 200)))).includes('参数超出范围'));
    c('非法量程（10 mV）被固件拒绝', (await failText(b, h.client.request(TIP_OP, tipLevels(40, 25, 10)))).includes('参数超出范围'));
    c('没有这个子命令：拒绝', (await failText(b, h.client.request(TIP_OP, tipSub(5)))).includes('参数超出范围'));
    t = await tipReq(b, h);
    c('被拒绝的请求没有改动配置', t.downThr === 700 && t.upThr === 600 && t.fullScale === 100);
    // 手动取零点：在当前位置（1700）重新取
    t = await tipReq(b, h, tipSub(1));
    c('取零点开始：马上回到未取零、压力 0', !t.zeroed && t.pressure === 0 && !t.down);
    await b.tick(400); t = await tipReq(b, h);
    c('约 0.3 s 后取到新零点 1700 mV', t.zeroed && near(t.base, 1700, 2) && t.pressure < 30, JSON.stringify([t.base, t.pressure]));
    c('日志里有零点数值', b.logs.some((l) => l.includes('笔尖零点 17')));
    // 手在抖的时候取零：取不到，停稳后取到
    b.cmd('f tip_noise 30'); await tipReq(b, h, tipSub(1)); await b.tick(1500); t = await tipReq(b, h);
    c('读数不稳时取不到零点（不会拿一个抖动中的值当基线）', !t.zeroed && !t.down, `抖动 ${t.noise} mV`);
    b.cmd('f tip_noise 1'); await b.tick(600); t = await tipReq(b, h);
    c('稳下来后自动取到', t.zeroed && near(t.base, 1700, 3));
    // 保存
    await tipReq(b, h, tipSub(4));
    let s = await b.read();
    c('保存：NVS 里写入 8 字节笔尖配置', s.sim.nvs_tip === 8);
    b.cmd('f nvs_fail 1');
    c('NVS 写失败有中文报错', (await failText(b, h.client.request(TIP_OP, tipSub(4)))).includes('NVS'));
    b.cmd('f nvs_fail 0');
    c('保存指向参数不受影响', (await b.wait(h.client.save())).code === 0);
  } },
  { id: 'T8', title: '上电即书写模式（配置来自 NVS），不需要上位机', run: async (b, c) => {
    b.cmd('f nvs_tip_mode 1');                              // 相当于上次 tip mode click 后 tip save 过
    await b.boot();
    let s = await b.read();
    c('开机读到 NVS 里的模式，霍尔上电并取好零点', s.dev.tip.mode === TIP.CLICK && s.dev.tip.powered === 1 && s.dev.tip.zeroed === 1 && near(s.dev.tip.base, 1650, 2), JSON.stringify(s.dev.tip));
    c('日志说明配置来源', b.logs.some((l) => l.includes('书写模式 落笔即左键（NVS）')));
    press(b, 1750); await b.tick(40);
    b.move(yawRight(30)); await b.tick(1000); b.move([0, 0, 0]); await b.tick(300);
    c('不开上位机：落笔按下左键并拖出位移', b.mouse.b === 1 && near(b.mouse.x, 840, 45), `x=${b.mouse.x}`);
    press(b, 1650); await b.tick(60);
    c('抬笔松开', b.mouse.b === 0 && b.mouse.edges.length === 2);
  } },
  { id: 'T8b', title: '开机时笔尖正压着', run: async (b, c) => {
    b.cmd('f nvs_tip_mode 1'); press(b, 1750);              // 压着笔开机：零点会取在按压位置
    await b.boot();
    c('开机取零期间不按键', b.mouse.edges.length === 0);
    press(b, 1650); await b.tick(100);                      // 松开：读数偏到另一边，看起来像落笔
    c('零点取错后松开笔会被当成落笔（已知局限）', b.mouse.b === 1);
    const ms = await b.until(() => b.mouse.b === 0, 25000);
    const s = await b.read();
    c('读数 20 s 不变后卡住保护动作：自动改零并松开左键', near(ms, 20000, 300) && s.dev.tip.rezero === 1 && near(s.dev.tip.base, 1650, 2), `${ms} ms`);
    press(b, 1750); await b.tick(40); c('之后正常落笔', b.mouse.b === 1);
    press(b, 1650); await b.tick(60); c('正常抬笔', b.mouse.b === 0);
  } },
  { id: 'T9', title: '基线慢漂移与长时间书写', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    await tipOn(b, h, TIP.CLICK);
    for (let i = 1; i <= 30; i++) { press(b, 1650 + i); await b.tick(1000); }     // 30 s 漂 30 mV（温漂、电源变化）
    let t = await tipReq(b, h);
    c('抬笔时基线跟着慢漂移走，不误按左键', b.mouse.edges.length === 0 && near(t.base, 1680, 4), `基线 ${t.base}`);
    // 连续写 40 s：每 400 ms 一笔，笔画内压力起伏
    let strokes = 0;
    for (let i = 0; i < 100; i++) { press(b, 1680 + 60 + (i % 3) * 25); await b.tick(250); press(b, 1680); await b.tick(150); strokes++; }
    t = await tipReq(b, h);
    c('100 笔 = 100 次按下 + 100 次松开，不多不少', b.mouse.edges.length === 2 * strokes, `${b.mouse.edges.length} 个沿`);
    c('落笔期间基线不动，卡住保护没被触发', near(t.base, 1680, 4) && t.rezero === 0, `基线 ${t.base}`);
  } },
  { id: 'T10', title: '落笔振动反馈（默认关，可开）', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    await tipOn(b, h, TIP.CLICK);
    press(b, 1750); await b.tick(100); press(b, 1650); await b.tick(100);
    c('默认不振', (await b.read()).sim.motor_starts === 0);
    let t = await tipReq(b, h, tipMode(TIP.CLICK, true)); await b.tick(50);
    c('只改振动开关不重新上电、不丢零点', t.haptic && t.zeroed && (await b.read()).sim.tip_power_ons === 1);
    press(b, 1750); await b.tick(100);
    let s = (await b.read()).sim;
    c('开了以后：落笔瞬间振一下“轻点”（25 ms）', s.motor_starts === 1 && near(s.motor_on_ms, 25, 2) && s.motor === 0, `${s.motor_starts} 下 ${s.motor_on_ms} ms`);
    press(b, 1650); await b.tick(100);
    c('抬笔不振', (await b.read()).sim.motor_starts === 1);
    for (let i = 0; i < 10; i++) { press(b, 1750); await b.tick(150); press(b, 1650); await b.tick(150); }
    s = (await b.read()).sim;
    c('连续 10 笔各振一次，没有触发连续通电保护', s.motor_starts === 11 && s.motor_longest_ms <= 26, `${s.motor_starts} 下，最长 ${s.motor_longest_ms} ms`);
  } },
  { id: 'T11', title: '上位机「书写 / 笔尖压感」面板（tip.js）：探测、模式、归零、阈值、保存、遥测', run: async (b, c) => {
    await b.boot();
    const h = await host(b);
    let hidden = false;
    const panel = new TipPanel({ client: h.client, isHidden: () => hidden });
    const reads = () => b.counts[`out3:${OP.TIP}`] ?? 0;
    const t0 = b.ms; await b.wait(panel.start());
    let t = panel.tip;
    c('探测成功：默认模式关、霍尔没上电，阈值 40 / 25、量程 200 mV', panel.phase === 'ready' && t.mode === 0 && !t.powered && !t.zeroed && t.driverOk && t.downThr === 40 && t.upThr === 25 && t.fullScaleMv === 200 && !panel.unsaved, JSON.stringify(t));
    c('探测往返远小于探测超时（400 ms）', b.ms - t0 <= 20, `${b.ms - t0} ms`);
    c('显示：未上电醒目标出，压力为 0', tipView(t, panel.live).flags.some((f) => f.text.includes('霍尔未上电') && f.cls === 'warn') && tipView(t, panel.live).state === '未上电');
    c('没上电时归零被固件拒绝（结果码 6），面板显示原因', (await b.wait(panel.zero())) === false && panel.error.includes('不可用') && panel.error.includes('没上电'), panel.error);
    const n0 = reads(); await b.tick(10000);
    c('模式关着时每 2.5 s 才读一次', reads() - n0 >= 4 && reads() - n0 <= 5, `10 s 内 ${reads() - n0} 帧`);
    const okMode = await b.wait(panel.setMode(2, false)); await b.tick(500); t = panel.tip;
    c('切到“只上报”：霍尔上电，面板不用再点就读到自动归零完成', okMode && t.mode === 2 && t.powered && t.zeroed && near(t.baselineMv, 1650, 2) && (await b.read()).sim.tip_on === 1 && panel.unsaved, JSON.stringify(t));
    press(b, 1550); await b.tick(450);
    c('压下 100 mV：没有遥测时靠读状态看到落笔，压力约 512', panel.live.source === 'poll' && panel.live.down && near(panel.live.pressure, 512, 16), JSON.stringify(panel.live));
    const n1 = reads(); await b.tick(2000);
    c('霍尔上电、没有遥测时每 200 ms 读一次', near(reads() - n1, 10, 1), `2 s 内 ${reads() - n1} 帧`);
    c('读得勤也不挡别的请求', (await b.wait(h.client.get())).cfg.sens === 28 && (await b.wait(h.client.pen())).pen.valid);
    hidden = true; await b.tick(300); const n2 = reads(); await b.tick(3000);
    c('页面不可见时不发帧，回来续上', reads() === n2 && panel.paused && (hidden = false, panel.wake(), await b.tick(30), reads() === n2 + 1));
    // 遥测：p / pd / pmv
    const tel = new Telemetry({ onSample: (d) => panel.feed(d), onLog: () => {} });
    await b.wait(tel.connect(b.port)); await b.wait(h.client.telemetry(true)); await b.tick(300);
    c('接上遥测后实时压力改用 imu 行的 p / pd / pmv', panel.live.source === 'tel' && panel.live.down && near(panel.live.pressure, 512, 16) && near(panel.live.rawMv, 1550, 4) && tel.dropped === 0, JSON.stringify(panel.live));
    const n3 = reads(); await b.tick(4000);
    c('有遥测时读状态降到每秒一次', near(reads() - n3, 4, 1), `4 s 内 ${reads() - n3} 帧`);
    press(b, 1650); const up = await b.until(() => !panel.live.down, 200);
    c('抬笔经遥测 50 ms 内到面板', up >= 0 && up <= 50, `${up} ms`);
    // 阈值与量程
    const bad1 = await b.wait(panel.setLevels(100, 100, 200)), e1 = panel.error, bad2 = await b.wait(panel.setLevels(40, 25, 10)), e2 = panel.error, bad3 = await b.wait(panel.setLevels(1024, 25, 200));
    c('越界的阈值、量程被面板拦下，报中文原因', !bad1 && !bad2 && !bad3 && e1.includes('1 ≤ 抬笔 < 落笔 ≤ 1023') && e2.includes('20–1500'), `${e1} | ${e2}`);
    const okLv = await b.wait(panel.setLevels(700, 600, 100)); t = panel.tip;
    c('阈值 700 / 600、量程 100 mV：固件接受，回显一致', okLv && t.downThr === 700 && t.upThr === 600 && t.fullScaleMv === 100 && panel.error === '' && panel.unsaved);
    press(b, 1600); await b.tick(100);
    const mid = panel.live.pressure, midDown = panel.live.down;
    press(b, 1575); await b.tick(100);
    // 容差放到 45：量程 100 mV 时 1 mV ≈ 10 个压力单位，而且偏移低于抬笔阈值时固件的基线慢跟随会把基线往读数方向带几毫伏
    c('新阈值生效：偏移 50 mV（约 512）不落笔，75 mV（约 767）落笔', !midDown && near(mid, 512, 45) && panel.live.down && near(panel.live.pressure, 767, 45), `${mid} → ${panel.live.pressure}`);
    press(b, 1660); await b.tick(100);
    // 归零：在 1660 mV 重新取
    const okZero = await b.wait(panel.zero());
    c('归零：回复里马上是“未归零”，显示为归零中', okZero && !panel.tip.zeroed && tipView(panel.tip, panel.live).state === '归零中');
    await b.tick(600); t = panel.tip;
    c('约 0.3 s 后面板自己读到新基线 1660 mV', t.zeroed && near(t.baselineMv, 1660, 2) && !panel.live.down, JSON.stringify([t.zeroed, t.baselineMv]));
    // 落笔即左键 + 落笔振动
    const m0 = (await b.read()).sim.motor_starts;
    const okClick = await b.wait(panel.setMode(1, true)); await b.tick(50);
    press(b, 1760); await b.tick(100);
    let s = (await b.read()).sim;
    c('“落笔即左键”+ 落笔振动：落笔按下左键，马达轻点一下', okClick && panel.tip.haptic && panel.tip.mode === 1 && b.mouse.b === 1 && s.motor_starts === m0 + 1, `左键 ${b.mouse.b}，马达 ${s.motor_starts - m0} 下`);
    press(b, 1660); await b.tick(100);
    c('抬笔松开左键', b.mouse.b === 0 && !panel.live.down);
    // 保存
    const okSave = await b.wait(panel.save());
    c('保存：NVS 写入 8 字节，“未保存”标记消失', okSave && (await b.read()).sim.nvs_tip === 8 && !panel.unsaved);
    b.cmd('f nvs_fail 1');
    const okSave2 = await b.wait(panel.save());
    c('NVS 写失败：面板报中文原因，状态照常更新', okSave2 === false && panel.error.includes('NVS') && panel.tip.mode === 1, panel.error);
    b.cmd('f nvs_fail 0');
    press(b, 60); await b.tick(1300);
    c('读数打到底：饱和标志醒目', panel.tip.saturated && tipView(panel.tip, panel.live).flags.some((f) => f.text.startsWith('饱和') && f.cls === 'bad'));
    press(b, 1660); await b.tick(200);
    await b.wait(panel.setMode(0, false)); await b.tick(50);
    c('切回“关”：霍尔断电，左键松开', !panel.tip.powered && (await b.read()).sim.tip_on === 0 && b.mouse.b === 0);
    await b.wait(tel.close());
    panel.stop(); const n4 = reads(); await b.tick(6000);
    c('面板停止后不再发帧', reads() === n4 && panel.phase === 'off');
    c('整个过程没有发 HELLO/CLAIM', hellos(b) === 0 && h.link.owner === 'POINTER');
  } },
  { id: 'F1', title: '随机压力 60 s', run: async (b, c) => {
    await b.boot();
    const h = await host(b, { autoClaim: true });
    let seed = 0x1234567; const r = (n) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return (seed >>> 8) % n; };
    let keys = 0, spurious = 0;
    for (let i = 0; i < 600; i++) {
      const a = r(12);
      if (a < 4) { keys ^= 1 << r(4); b.key(keys); }
      else if (a === 4) h.link.suspend(); else if (a === 5) h.link.resume();
      else if (a === 6) h.link.takeHost(); else if (a === 7) h.link.releaseHost();
      else if (a === 8) h.client.get().catch(() => {});
      else if (a === 9) { b.cmd('s 1'); await b.tick(30 + r(50)); b.cmd('s 0'); }
      else b.move([r(61) - 30, 0, r(121) - 60]);
      await b.tick(100);
      if (b.mouse.b && !(keys & 3) && (await b.read()).dev.owner === 0 && b.mouse.edges.at(-1).t < b.ms - 60) spurious++;
    }
    b.move([0, 0, 0]); b.key(0); h.link.releaseHost(); await b.tick(2500);
    const d = (await b.read()).dev;
    c('全部松开后鼠标按键清零', b.mouse.b === 0 && d.hid_buttons === 0 && d.buttons === 0);
    c('没有悬挂的鼠标按键', spurious === 0, `${spurious} 次`);
    c('页面按键状态清零', h.link.buttons === 0);
    c('上位机待确认命令不无限增长', h.link.pending.size < 20, `${h.link.pending.size} 条`);
    const sim = (await b.read()).sim;
    c('压力期间马达没有被意外驱动', sim.motor === 0 && sim.motor_starts === 0, `${sim.motor_starts} 次`);
  } },
];
