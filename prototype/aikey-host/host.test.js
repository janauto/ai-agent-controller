// 对端是固件同一份 C 代码（tests/host/devcfg_shim.c + aikey_core），不是 JS 自己对自己。
import test, { after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { OP, DEFAULT_CFG, ConfigClient, buildFrame, parseReply, encodeCfg, decodeCfg, encodeTone, cfgProblems, decodePen, encodeVib, encodeLed, VIB_PATTERNS, VIB_PATTERN_TEXT, VIB_MODES, LED_STATES, LED_STATE_TEXT, LED_HOLD_MAX_MS, decodeTip, encodeTipSub, encodeTipLevels, encodeTipMode, tipLevelProblems, TIP_SUB, TIP_MODES, TIP_MODE_TEXT, TIP_PRESSURE_MAX } from './devcfg.js';
import { deriveAxes, integrate, summarizeStill } from './axes.js';
import { parseLine, LineSplitter, CDC_BAUD, Telemetry } from './telemetry.js';
import { runWizard } from './wizard.js';
import { HidLink } from '../island-poc/devices.js';
import { CMD, EVT, crc16, decodeReport } from '../island-poc/protocol.js';
import { SimDevice, battPercent } from './sim.js';
import { PenPanel, NOT_PEN, battView, vibView, ledView, hexToRgb } from './pen.js';
import { TipPanel, NO_TIP, tipView, Ink, inkWidth } from './tip.js';
import { pickMic } from './miccap.js';
import { TESTS, judgeMic, judgeResponse, judgeClosed, judgeRecord, judgeTelemetry, SegmentStats, wavBytes, report } from './bench.js';

const E24 = fileURLToPath(new URL('../../engineering/e24/', import.meta.url));
const CORE = join(E24, 'firmware/components/aikey_core');
const dir = mkdtempSync(join(tmpdir(), 'aikey-host-'));
const bin = join(dir, 'shim');
after(() => rmSync(dir, { recursive: true, force: true }));
const built = spawnSync('cc', ['-std=c11', '-O1', `-I${CORE}/include`, join(E24, 'tests/host/devcfg_shim.c'), ...['controller', 'pointer', 'protocol', 'devcfg'].map((n) => join(CORE, n + '.c')), '-lm', '-o', bin], { encoding: 'utf8' });
assert.equal(built.status, 0, built.stderr);

const hex = (b) => Buffer.from(b).toString('hex');
const unhex = (s) => new Uint8Array(Buffer.from(s, 'hex'));
function shim() {
  const p = spawn(bin, [], { stdio: ['pipe', 'pipe', 'inherit'] }), waiters = [];
  const rl = createInterface({ input: p.stdout });
  rl.on('line', (l) => waiters.shift()?.(l));
  const cmd = (line) => new Promise((res) => { waiters.push(res); p.stdin.write(line + '\n'); });
  return {
    cmd, close() { p.stdin.end(); rl.close(); },
    async session() { return decodeReport(unhex((await cmd('status')).slice(2))).session; },
    async cfg(frame) { return parseReply(unhex((await cmd('cfg ' + hex(frame))).slice(2))); },
    async feed(g, a, n) { const f = (await cmd(`feed ${g.join(' ')} ${a.join(' ')} ${n}`)).split(' '); return { dx: +f[1], dy: +f[2], state: +f[3] }; },
  };
}

test('读参数：固件默认值与 DEFAULT_CFG 一致', async () => {
  const s = shim(), session = await s.session();
  const r = await s.cfg(buildFrame(OP.GET, session, 7));
  assert.equal(r.code, 0); assert.equal(r.tx, 7); assert.equal(r.op, OP.GET); assert.equal(r.session, session);
  assert.deepEqual(r.cfg, DEFAULT_CFG);
  s.close();
});
test('写参数：500 组随机值经固件量化后，回显与本地编码逐字节相同', async () => {
  const s = shim(), session = await s.session();
  let seed = 12345; const rnd = (lo, hi) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return lo + (seed / 0x7fffffff) * (hi - lo); };
  const perms = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
  for (let i = 0; i < 500; i++) {
    const accelLo = Math.round(rnd(0, 200)), smoothLo = Math.round(rnd(0, 100));
    const c = { sens: rnd(1, 200), accel: rnd(1, 4), accelLo, accelHi: Math.min(510, accelLo + 2 + Math.round(rnd(0, 300)) * 2), deadzone: rnd(0, 5), smoothLo, smoothHi: smoothLo + Math.round(rnd(0, 150)), tau: rnd(0, 200), freeze: Math.round(rnd(0, 255)), invertX: i % 2 === 0, invertY: i % 3 === 0, gravity: i % 5 !== 0, axisSrc: perms[i % 6], axisNeg: i % 8 };
    assert.deepEqual(cfgProblems(c), []);
    const w = encodeCfg(c), r = await s.cfg(buildFrame(OP.SET, session, i + 1, w));
    assert.equal(r.code, 0, JSON.stringify(c));
    assert.deepEqual([...r.cfgBytes], [...w]);
    assert.deepEqual([...encodeCfg(r.cfg)], [...w], '回显解码后再编码必须不变');
  }
  s.close();
});
test('固件拒绝的情况：越界、保留位、session、CRC、存储失败', async () => {
  const s = shim(), session = await s.session();
  const bad = (patch) => encodeCfg({ ...DEFAULT_CFG, ...patch });
  for (const p of [{ sens: 0.5 }, { accel: 4.5 }, { accelLo: 250, accelHi: 250 }, { deadzone: 5.5 }, { smoothLo: 20, smoothHi: 10 }, { tau: 201 }, { axisSrc: [0, 0, 2] }]) {
    assert.equal((await s.cfg(buildFrame(OP.SET, session, 1, bad(p)))).code, 3, JSON.stringify(p));
    assert.ok(cfgProblems({ ...DEFAULT_CFG, ...p }).length, '本地也要拦下：' + JSON.stringify(p));
  }
  const rsv = encodeCfg(DEFAULT_CFG); rsv[14] = 1;
  assert.equal((await s.cfg(buildFrame(OP.SET, session, 2, rsv))).code, 3);
  assert.equal((await s.cfg(buildFrame(OP.GET, session + 1, 3))).code, 2);
  const f = buildFrame(OP.GET, session, 4); f[9] ^= 1;
  assert.equal((await s.cfg(f)).code, 1);
  await s.cmd('savefail 1');
  assert.equal((await s.cfg(buildFrame(OP.SAVE, session, 5))).code, 4);
  await s.cmd('savefail 0');
  assert.equal((await s.cfg(buildFrame(OP.SAVE, session, 6))).code, 0);
  const tel = new Uint8Array(16); tel[0] = 1;
  assert.equal((await s.cfg(buildFrame(OP.TEL, session, 7, tel))).telemetry, true);
  const dfu = new Uint8Array(16); dfu.set([0x44, 0x46, 0x55, 0x21]);
  assert.equal((await s.cfg(buildFrame(OP.DFU, session, 8, dfu))).code, 0);
  s.close();
});

// 24 种安装方向：sensor = R · device。
function rotations() {
  const out = [], perms = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]], parity = [1, -1, -1, 1, 1, -1];
  perms.forEach((p, k) => { for (const s0 of [1, -1]) for (const s1 of [1, -1]) { const s2 = parity[k] * s0 * s1; out.push({ p, s: [s0, s1, s2] }); } });
  return out; // 设备第 i 轴 = 传感器第 p[i] 轴 × s[i]
}
const toSensor = ({ p, s }, d) => { const v = [0, 0, 0]; for (let i = 0; i < 3; i++) v[p[i]] = s[i] * d[i]; return v; };

test('轴向推导：24 种安装方向写进固件后，右转光标向右、抬头光标向上', async () => {
  assert.equal(rotations().length, 24);
  for (const R of rotations()) {
    const s = shim(), session = await s.session();
    const up = toSensor(R, [0, 0, 1]);
    const axes = deriveAxes(up, toSensor(R, [0, 1, 0]));
    assert.deepEqual(axes.axisSrc, R.p);
    const r = await s.cfg(buildFrame(OP.SET, session, 1, encodeCfg({ ...DEFAULT_CFG, ...axes })));
    assert.equal(r.code, 0);
    assert.equal((await s.feed([0, 0, 0], up, 300)).state, 2, '静置后校准完成');
    const right = await s.feed(toSensor(R, [0, 0, -60]), up, 40);
    assert.ok(right.dx > 100 && Math.abs(right.dy) < right.dx / 10, JSON.stringify({ R, right }));
    const lift = await s.feed(toSensor(R, [60, 0, 0]), up, 40);
    assert.ok(lift.dy < -100 && Math.abs(lift.dx) < -lift.dy / 10, JSON.stringify({ R, lift }));
    s.close();
  }
});
test('轴向推导：与 e24ctl.py 的 derive_axes 结果一致', { skip: !existsSync(join(E24, 'tools/e24ctl.py')) }, () => {
  const cases = rotations().map((R) => [toSensor(R, [0, 0, 1]), toSensor(R, [0, 1, 0])]);
  const py = `import json,sys\nsys.path.insert(0,${JSON.stringify(join(E24, 'tools'))})\nfrom e24ctl import derive_axes\nprint(json.dumps([derive_axes(a,b) for a,b in json.load(sys.stdin)]))`;
  const r = spawnSync('python3', ['-B', '-c', py], { input: JSON.stringify(cases), encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  JSON.parse(r.stdout).forEach(([src, neg], i) => { const a = deriveAxes(...cases[i]); assert.deepEqual(a.axisSrc, src); assert.equal(a.axisNeg, neg); });
});
test('轴向推导：姿势不合格时报错，不写入', () => {
  assert.throws(() => deriveAxes([0, 0, 1], [0, 0, 1]), /同一个传感器轴/);
  assert.throws(() => deriveAxes([0, 0, 0.5], [0, 1, 0]), /不像静止/);
  assert.throws(() => deriveAxes([0, 0.7, 0.7], [0, 1, 0]), /单一轴/);
  assert.throws(() => summarizeStill([]), /样本太少/);
});

test('遥测解析：只收完整的 imu 行，日志和断行不混入', () => {
  const ok = '{"v":1,"type":"imu","t":12345,"dt":0.0050,"g":[0.12,-0.40,3.10],"a":[0.010,0.020,0.998],"h":3.05,"vv":-0.10,"dx":1,"dy":0,"bias":[1.20,-0.80,0.50],"cal":2,"still":0}';
  assert.equal(parseLine(ok + '\r').kind, 'imu');
  assert.equal(parseLine('I (123) e24: 陀螺仪已校准').kind, 'log');
  assert.equal(parseLine('\x1b[0;32mI (77869) e24: 遥测 开\x1b[0m\r').text, 'I (77869) e24: 遥测 开');
  assert.equal(parseLine('{"v":1,"type":"imu","t":1I (123) e24: 日志插进来').kind, 'drop');
  assert.equal(parseLine('{"v":1,"type":"imu","t":1,"g":[1,2],"a":[0,0,1],"h":0,"vv":0}').kind, 'drop');
  assert.equal(parseLine('{"v":2,"type":"imu"}').kind, 'drop');
  assert.equal(parseLine('').kind, 'empty');
  const got = []; const sp = new LineSplitter((l) => got.push(l));
  sp.push('ab'); sp.push('c\nde\nf'); assert.deepEqual(got, ['abc', 'de']);
  sp.push('x'.repeat(5000)); sp.push('\n'); assert.equal(got.at(-1), '', '超长残行被丢弃');
  assert.notEqual(CDC_BAUD, 1200);
});
test('积分：角速度对时间积分', () => {
  const s = Array.from({ length: 101 }, (_, i) => ({ t: i * 10, h: 30 }));
  assert.ok(Math.abs(integrate(s, 'h') - 30) < 1e-9);
});

function bench() {
  const sent = [];
  const c = new ConfigClient({ send: (b) => { sent.push(b); return true; }, getSession: () => bench.session, timeoutMs: 30 });
  const reply = (frame, code = 0) => { const b = new Uint8Array(32); b[0] = 1; b[1] = frame[1] | 0x80; b[2] = code; b.set(frame.slice(4, 12), 4); b.set(encodeCfg(DEFAULT_CFG), 12); const k = crc16(b, 30); b[30] = k & 0xff; b[31] = k >> 8; return b; };
  return { c, sent, reply };
}
const tick = () => new Promise((r) => setTimeout(r, 0));
test('请求队列：一次一帧，错配回复不算数，session 换了重发一次', async () => {
  bench.session = 5;
  const { c, sent, reply } = bench();
  const p1 = c.get(), p2 = c.save();
  await tick(); assert.equal(sent.length, 1, '第二帧要等第一帧回来');
  const wrong = reply(sent[0]); wrong[8] ^= 1; const k = crc16(wrong, 30); wrong[30] = k & 0xff; wrong[31] = k >> 8;
  c.onReply(wrong); await tick(); assert.equal(sent.length, 1);
  c.onReply(reply(sent[0])); await p1; await tick();
  assert.equal(sent.length, 2); assert.equal(sent[1][1], OP.SAVE);
  bench.session = 6;
  c.onReply(reply(sent[1], 2)); await tick();
  assert.equal(sent.length, 3); assert.equal(sent[2][4], 6, '用新 session 重发');
  c.onReply(reply(sent[2])); await p2;
});
test('请求队列：超时报错后后续还能用；失败原因是中文', async () => {
  bench.session = 5;
  const { c, sent, reply } = bench();
  await assert.rejects(c.get(), /没有回复/);
  const p = c.save(); await tick();
  c.onReply(reply(sent.at(-1), 4));
  await assert.rejects(p, /保存失败/);
  await assert.rejects(c.set({ ...DEFAULT_CFG, sens: 0 }), /灵敏度/);
  bench.session = null;
  await assert.rejects(c.get(), /还没收到设备状态/);
});
test('滑块连拖：只发最新一份', async () => {
  bench.session = 5;
  const { c, sent, reply } = bench(), done = [];
  for (const sens of [10, 11, 12, 13]) c.setLive({ ...DEFAULT_CFG, sens }, (e, r) => done.push(r?.op));
  await tick(); assert.equal(sent.length, 1);
  c.onReply(reply(sent[0])); await tick(); await tick();
  assert.equal(sent.length, 2); assert.equal(decodeCfg(sent[1].slice(12, 28)).sens, 13);
  c.onReply(reply(sent[1])); await tick(); await tick();
  assert.equal(sent.length, 2); assert.equal(done.length, 2);
});

function hidBench() {
  const sent = [], keys = [];
  const dev = new SimDevice({ mount: null });
  const link = new HidLink({ autoClaim: false, onKey: (k, d) => keys.push(k + (d ? '↓' : '↑')), onMotion() {}, onState() {}, onLog() {}, transport: { sendReport: async (id, b) => { sent.push([id, b[1]]); dev.sendReport(id, b); } } });
  dev.onReport = (id, b) => { if (id === 2) link.receive(b); };
  return { sent, keys, dev, link };
}
test('仅调参：不发 HELLO/CLAIM；接管后才转发按键；交还后回普通鼠标', async () => {
  const { sent, keys, dev, link } = hidBench();
  dev.status(); dev.press('L', true); dev.press('L', false); await tick();
  assert.deepEqual(sent, [], '调参模式不抢系统鼠标'); assert.deepEqual(keys, []); assert.equal(link.owner, 'POINTER');
  link.takeHost(); await tick(); await tick();
  assert.deepEqual(sent.map((s) => s[1]).slice(0, 2), [CMD.HELLO, CMD.CLAIM]); assert.equal(link.owner, 'HOST');
  dev.press('S', true); await tick(); assert.deepEqual(keys, ['S↓']);
  link.releaseHost(); await tick(); await tick();
  assert.equal(sent.at(-1)[1], CMD.RELEASE); assert.equal(link.owner, 'POINTER'); assert.deepEqual(keys, ['S↓', 'S↑']);
  assert.equal(dev.leaseActive(), false);
  link.stopKeepalive(); clearTimeout(link.helloTimer); dev.stop();
});
test('租约到期被动交还：按住的键要松开', () => {
  const keys = [];
  const link = new HidLink({ onKey: (k, d) => keys.push(k + (d ? '↓' : '↑')), onMotion() {}, onState() {}, onLog() {}, transport: { sendReport: async () => {} } });
  const report = (owner, buttons) => { const b = new Uint8Array(32); b[0] = 1; b[1] = EVT.STATUS; b[2] = owner; b[3] = buttons; b[4] = 5; const k = crc16(b, 30); b[30] = k & 0xff; b[31] = k >> 8; return b; };
  link.receive(report(1, 8)); assert.deepEqual(keys, ['S↓']);
  link.receive(report(0, 8)); assert.deepEqual(keys, ['S↓', 'S↑']);
  link.stopKeepalive(); clearTimeout(link.helloTimer);
});

test('轴向向导全流程：错位安装的虚拟手柄写入后核对通过', async () => {
  const dev = new SimDevice({ mount: { p: [1, 2, 0], s: [1, -1, -1] }, speed: 20 });
  const client = new ConfigClient({ send: (b) => { dev.sendReport(3, b); return true; }, getSession: () => dev.session, timeoutMs: 200 });
  dev.onReport = (id, b) => { if (id === 3) client.onReply(b); };
  const samples = new Set();
  dev.onLine = (l) => { const p = parseLine(l); if (p.kind === 'imu') for (const c of samples) c.push(p.data); };
  const tel = { collect: async (ms) => { const o = []; samples.add(o); await new Promise((r) => setTimeout(r, ms)); samples.delete(o); return o; } };
  dev.start();
  const seen = [];
  const ui = { note: (t) => seen.push(t), step: async (s) => { seen.push(s.id); dev.act(s.id); } };
  const cfg = (await client.get()).cfg;
  const res = await runWizard({ cfg, client, tel, ui, captureMs: 150, moveMs: 350, tickMs: 10 });
  dev.stop();
  assert.deepEqual(res.axes.axisSrc, [1, 2, 0]);
  assert.equal(res.passed, true, JSON.stringify(res.checks));
  assert.deepEqual(seen.filter((x) => !x.includes(' ') && !x.includes('：')), ['flat', 'noseUp', 'rest', 'right', 'up']);
  assert.equal(res.applied.invertX, false);
});

test('WebHID 接线：报告 2、3 分流，带偏移的 DataView 也能读对', async () => {
  Object.defineProperty(navigator, 'hid', { value: { addEventListener() {}, removeEventListener() {} }, configurable: true });
  let handler; const sent = [], cfgs = [], stat = [];
  const dev = { opened: false, productName: 'AI KEY E24', open: async () => { dev.opened = true; }, close: async () => {}, addEventListener: (_, f) => { handler = f; }, sendReport: async (id, b) => sent.push([id, b.length]) };
  const link = new HidLink({ autoClaim: false, onKey() {}, onMotion() {}, onState() {}, onLog() {}, onConfig: (b) => cfgs.push(b), onStatus: (r) => stat.push(r.session) });
  await link.connect(dev);
  const wrap = (b) => { const buf = new Uint8Array(40); buf.set(b, 5); return new DataView(buf.buffer, 5, 32); };
  const st = new SimDevice({ mount: null }).frame(EVT.STATUS);
  handler({ reportId: 2, data: wrap(st) });
  assert.equal(stat.length, 1); assert.equal(link.session, 0x5a17e24);
  handler({ reportId: 3, data: wrap(buildFrame(OP.GET, 1, 2)) });
  assert.equal(cfgs.length, 1); assert.equal(cfgs[0][1], OP.GET);
  handler({ reportId: 1, data: wrap(st) });
  assert.equal(stat.length, 1, '报告 1 不处理');
  assert.equal(await link.sendConfig(buildFrame(OP.GET, 1, 3)), true);
  assert.deepEqual(sent, [[3, 32]]);
  delete navigator.hid;
});
test('Web Serial 接线：115200、打开 DTR、跨块拼行；打不开时说清原因', async () => {
  Object.defineProperty(navigator, 'serial', { value: {}, configurable: true });
  const enc = new TextEncoder(), line = '{"v":1,"type":"imu","t":1,"g":[0,0,0],"a":[0,0,1],"h":1,"vv":2}\n';
  const chunks = [line.slice(0, 10), line.slice(10) + 'I (5) e24: 日', '志\n{"broken\n'];
  const opened = [], sig = [], got = [], logs = [];
  const port = {
    open: async (o) => opened.push(o), close: async () => {}, setSignals: async (s) => sig.push(s),
    readable: new ReadableStream({ start(c) { for (const k of chunks) c.enqueue(enc.encode(k)); c.close(); } }),
  };
  const t = new Telemetry({ onSample: (d) => got.push(d.vv), onLog: (l) => logs.push(l), onState() {} });
  await t.connect(port);
  await new Promise((r) => setTimeout(r, 20));
  assert.deepEqual(opened, [{ baudRate: 115200 }]); assert.deepEqual(sig, [{ dataTerminalReady: true }]);
  assert.deepEqual(got, [2]); assert.deepEqual(logs, ['I (5) e24: 日志']); assert.equal(t.dropped, 1);
  const busy = new Telemetry({});
  await assert.rejects(busy.connect({ open: async () => { throw new Error('Failed to open'); } }), /被 screen 或 e24ctl 占用/);
  delete navigator.serial;
});

// ---------- 逐项测试 ----------
function benchRig({ speed = 20, dead = '' } = {}) {
  const sim = new SimDevice({ speed }); sim.keysDead = dead;
  let waiters = [], lastReport = null;
  const hooks = { autoClaim: false, onKey() {}, onCaps() {}, onMotion() {}, onLog() {}, onState() {},
    onConfig: (b) => client.onReply(b), onStatus(r) { lastReport = r; waiters = waiters.filter((w) => { if (!w.test(r)) return true; clearTimeout(w.t); w.res(r); return false; }); } };
  const hid = new HidLink({ ...hooks, transport: sim });
  const client = new ConfigClient({ send: (b) => hid.sendConfig(b), getSession: () => hid.session });
  sim.onReport = (id, b) => (id === 2 ? hid.receive(b) : client.onReply(b));
  const says = [];
  const ctx = {
    hid, client, now: () => performance.now(), last: () => lastReport, level() {},
    sleep: (ms) => new Promise((r) => setTimeout(r, ms / speed)),
    waitReport: (test, ms, msg = '超时') => new Promise((res, rej) => { const w = { test, res, t: setTimeout(() => { waiters = waiters.filter((x) => x !== w); rej(new Error(msg)); }, ms / speed + 300) }; waiters.push(w); }),
    say: (t) => says.push(t), capture: () => sim.capture(), expectSound: () => sim.clap(),
    toneParams: () => ({ hz: 1000, ms: 200, atten: 50 }), ask: async () => 0,
    telemetry: async () => ({ count: 300, hz: 99, dropped: 0 }),
  };
  sim.start();
  return { sim, ctx, says, stop: () => sim.stop(), test: (id) => TESTS.find((t) => t.id === id) };
}
const nap = (ms) => new Promise((r) => setTimeout(r, ms));

test('逐项测试：判定函数', () => {
  assert.equal(judgeMic({ testValid: true, rxErrors: 0, leftPct: 99, rightPct: 0, rmsDb: -59, peakDb: -44 }).pass, true);
  assert.match(judgeMic({ testValid: true, rxErrors: 0, leftPct: 0, rightPct: 0, rmsDb: -120, peakDb: -120 }).text, /U3/);
  assert.match(judgeMic({ testValid: true, rxErrors: 0, leftPct: 99, rightPct: 99, rmsDb: -50, peakDb: -40 }).text, /SELECT/);
  assert.equal(judgeMic({ testValid: true, rxErrors: 2, leftPct: 99, rightPct: 0, rmsDb: -50, peakDb: -40 }).pass, false);
  assert.equal(judgeResponse({ peakDb: -44 }, { peakDb: -20 }).pass, true);
  assert.equal(judgeResponse({ peakDb: -44 }, { peakDb: -40 }).pass, false);
  assert.equal(judgeClosed({ samples: 32000, nonzero: 0, peak: 0, streaming: true, gate: false }).pass, true);
  assert.equal(judgeClosed({ samples: 32000, nonzero: 3, peak: 0.1, streaming: true, gate: false }).pass, false);
  assert.match(judgeClosed({ samples: 32000, nonzero: 0, peak: 0, streaming: false, gate: false }).text, /不算数/); // 假通过防护
  assert.equal(judgeClosed({ samples: 100, nonzero: 0, peak: 0, streaming: true, gate: false }).pass, false);
  assert.equal(judgeTelemetry({ hz: 98, dropped: 0, count: 300 }).pass, true);
  assert.equal(judgeTelemetry({ hz: 50, dropped: 0, count: 150 }).pass, false);
  assert.equal(judgeTelemetry({ hz: 99, dropped: 2, count: 300 }).pass, false);
  const seg = (nz) => { const s = new SegmentStats(); s.add(new Float32Array(1000).fill(nz ? 0.1 : 0)); return s; };
  const rec = (o) => judgeRecord({ opened: true, before: seg(0), during: seg(1), after: seg(0), durationMs: 2000, ...o });
  assert.equal(rec({}).pass, true);
  assert.equal(rec({ before: seg(1) }).pass, false);
  assert.equal(rec({ after: seg(1) }).pass, false);
  assert.equal(rec({ during: seg(0) }).pass, false);
  assert.equal(rec({ durationMs: 100 }).pass, false);
  assert.equal(rec({ opened: false }).pass, false);
});
test('逐项测试：WAV 头和样本', () => {
  const b = wavBytes([new Float32Array([0, 1, -1])]), d = new DataView(b.buffer);
  assert.equal(String.fromCharCode(...b.slice(0, 4)), 'RIFF'); assert.equal(d.getUint32(24, true), 16000); assert.equal(d.getUint32(40, true), 6);
  assert.deepEqual([d.getInt16(44, true), d.getInt16(46, true), d.getInt16(48, true)], [0, 32767, -32768]);
});
test('逐项测试：虚拟手柄走完连接、麦克风、闸门、提示音', async () => {
  const g = benchRig(); await nap(150);
  assert.equal((await g.test('conn').run(g.ctx)).pass, true);
  assert.equal((await g.test('cal').run(g.ctx)).pass, true);
  assert.equal((await g.test('mic').run(g.ctx)).pass, true);
  assert.equal((await g.test('micLoud').run(g.ctx)).pass, true);
  assert.equal((await g.test('gate').run(g.ctx)).pass, true);
  assert.equal((await g.test('tone').run(g.ctx)).pass, true);
  g.stop();
});
test('逐项测试：四键全按才通过，缺键点名焊盘，结束后交还控制权', async () => {
  let g = benchRig(); await nap(150);
  let p = g.test('keys').run(g.ctx); await nap(120);
  assert.equal(g.ctx.hid.owner, 'HOST');
  for (const k of 'LRVS') { g.sim.press(k, true); await nap(30); g.sim.press(k, false); await nap(30); }
  assert.equal((await p).pass, true); await nap(50);
  assert.equal(g.ctx.hid.owner, 'POINTER'); g.stop();
  g = benchRig({ speed: 2000, dead: 'V' }); await nap(150);
  p = g.test('keys').run(g.ctx); await nap(120);
  for (const k of 'LRS') { g.sim.press(k, true); await nap(20); g.sim.press(k, false); await nap(20); }
  g.ctx.now = () => performance.now() + 1e6; // 时间到
  g.sim.status();
  const r = await p; assert.equal(r.pass, false); assert.match(r.text, /V → J7/); g.stop();
});
test('逐项测试：真实录音路径，只有按住 V 才有声音，松键归零，可回放', async () => {
  const g = benchRig({ speed: 1 }); await nap(150);
  const p = g.test('record').run(g.ctx); await nap(400);
  assert.equal(g.ctx.hid.owner, 'HOST');
  g.sim.press('V', true); await nap(900);
  assert.equal(g.sim.micReady, true);
  g.sim.press('V', false); assert.equal(g.sim.micReady, false);
  const r = await p; g.stop();
  assert.equal(r.pass, true, r.text); assert.ok(r.wav.length > 44);
});
test('逐项测试：旧固件不响应音频命令时说清楚', async () => {
  const g = benchRig(); await nap(150);
  const c = g.ctx.client, orig = c.audio; c.audio = () => Promise.reject(new Error('读音频状态：800 ms 内没有回复'));
  const r = await g.test('conn').run(g.ctx);
  assert.equal(r.pass, false); assert.match(r.text, /旧固件/); c.audio = orig; g.stop();
});
test('逐项测试：报告列出每项状态和板号', () => {
  const t = report({ conn: { pass: true, text: 'ok' }, keys: { pass: false, text: '没收到 V' }, mic: { skipped: true } }, 'd3:bc');
  assert.match(t, /板子 d3:bc/); assert.match(t, /通过 {2}连接与固件：ok/); assert.match(t, /不通过 {2}四键：没收到 V/); assert.match(t, /跳过 {2}麦克风电平/); assert.match(t, /未测 {2}真实录音/);
});
test('POC 档：两种设备名都能选中，闸门项报不适用而不是隐私故障', async () => {
  const mic = (label) => ({ kind: 'audioinput', label });
  assert.equal(pickMic([mic('MacBook'), mic('AI KEY Mic POC')]).label, 'AI KEY Mic POC');
  assert.equal(pickMic([mic('Held-key microphone')]).label, 'Held-key microphone');
  assert.equal(pickMic([mic('MacBook'), { kind: 'audiooutput', label: 'AI KEY Mic POC' }]), undefined);
  let closed = 0;
  const ctx = { capture: async () => ({ poc: true, close: async () => { closed++; } }) };
  for (const id of ['gate', 'record']) {
    const r = await TESTS.find((t) => t.id === id).run(ctx);
    assert.equal(r.skipped, true); assert.match(r.text, /不适用/);
  }
  assert.equal(closed, 2, '取到的流要关掉');
});
test('音频状态解码与固件一致', async () => {
  const s = shim(), session = await s.session();
  const r = await s.cfg(buildFrame(OP.AUDIO, session, 9));
  assert.equal(r.code, 0); assert.equal(r.cfg, null);
  assert.equal(r.audio.clock, true); assert.equal(r.audio.testValid, true); assert.equal(r.audio.leftPct, 99); assert.equal(r.audio.rmsDb, -55.92); assert.equal(r.audio.peakDb, -35.68); assert.equal(r.audio.frames, 32000); assert.equal(r.audio.rxErrors, 1); assert.equal(r.audio.uacOverflow, 2);
  const t = await s.cfg(buildFrame(OP.TONE, session, 10, encodeTone(1000, 200, 50))); assert.equal(t.code, 0);
  const bad = await s.cfg(buildFrame(OP.TONE, session, 11, encodeTone(1000, 200, 10))); assert.equal(bad.code, 3); // 音量超上限，固件拒绝
  s.close();
});

// ---------- AI 笔 P1：0x1A 读笔状态 / 0x1B 试振动 / 0x1C 设状态灯 ----------
// 三个对端：penctl.py（Python 参考实现，现算，不是抄下来的夹具）、P1 固件 C 代码（pen-p1 的 devcfg_shim）、E24 固件 C 代码（不认识这三个操作码）。
const PEN = fileURLToPath(new URL('../../engineering/pen-p1/', import.meta.url));
const hasPen = existsSync(join(PEN, 'tools/penctl.py')) && existsSync(join(PEN, 'tests/host/devcfg_shim.c'));
const penBin = join(dir, 'pen-shim');
if (hasPen) {
  const core = join(PEN, 'firmware/components/aikey_core');
  const b = spawnSync('cc', ['-std=c11', '-O1', `-I${core}/include`, join(PEN, 'tests/host/devcfg_shim.c'), ...['controller', 'pointer', 'protocol', 'devcfg', 'tip'].map((n) => join(core, n + '.c')), '-lm', '-o', penBin], { encoding: 'utf8' });
  assert.equal(b.status, 0, b.stderr);
}
function penShim() {
  const p = spawn(penBin, [], { stdio: ['pipe', 'pipe', 'inherit'] }), waiters = [];
  const rl = createInterface({ input: p.stdout });
  rl.on('line', (l) => waiters.shift()?.(l));
  const cmd = (line) => new Promise((res) => { waiters.push(res); p.stdin.write(line + '\n'); });
  return {
    cmd, close() { p.stdin.end(); rl.close(); },
    async session() { return decodeReport(unhex((await cmd('status')).slice(2))).session; },
    async raw(frame) { return unhex((await cmd('cfg ' + hex(frame))).slice(2)); },
    async cfg(frame) { return parseReply(await this.raw(frame)); },
  };
}
// 在 penctl.py 里现算：stdin 给 JSON，stdout 回 JSON。-B 不在仓库里留 __pycache__。
function penctl(body, input) {
  const py = `import json,sys\nsys.path.insert(0,${JSON.stringify(join(PEN, 'tools'))})\nimport penctl as T\nIN=json.load(sys.stdin)\n${body}`;
  const r = spawnSync('python3', ['-B', '-c', py], { input: JSON.stringify(input), encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
}
const PEN_KEYS = { mv: 'mv', percent: 'percent', valid: 'valid', vbus: 'vbus', low: 'low', cutoff: 'cutoff', adc_calibrated: 'adcCalibrated', absent: 'absent', pin_mv: 'pinMv', spread_mv: 'spreadMv', vib_active: 'vibActive', vib_cooldown: 'vibCooldown', vib_lra: 'vibLra', vib_limit_fired: 'vibLimitFired', vib_ok: 'vibOk', led_state: 'ledState', led_force: 'ledForce', vib_level: 'vibLevel', rgb: 'rgb' };
const fromPy = (d) => Object.fromEntries(Object.entries(d).map(([k, v]) => { assert.ok(PEN_KEYS[k], 'penctl 多了字段 ' + k); return [PEN_KEYS[k], v]; }));
const VIB_CASES = [1, 2, 3, 4, 5].flatMap((p) => [1, 37, 100].flatMap((s) => [0, 1, 2].map((m) => [p, s, m])));
const LED_CASES = [[0, 0, [0, 0, 0], 0],
  ...Object.values(LED_STATES).flatMap((st) => [0, 1, 1500, 60000].map((ms) => [1, st, [0, 0, 0], ms])),
  ...[[255, 0, 0], [0, 255, 0], [1, 2, 3], [255, 128, 1], [0, 0, 0], [255, 255, 255]].flatMap((rgb) => [0, 300, 59999, 60000].map((ms) => [2, 0, rgb, ms])),
  [1, 6, [9, 9, 9], 1000], [2, 7, [1, 2, 3], 0], [0, 5, [1, 2, 3], 0]]; // 多带的字段要和 penctl 一样被清零（最后一组：auto 时 hold 只能给 0）

test('AI 笔编码：试振动、设状态灯与 penctl.py 逐字节一致（含整帧和 CRC）', { skip: !hasPen }, () => {
  const out = penctl(`
vib=[T.encode_vib(*c).hex() for c in IN['vib']]
led=[T.encode_led(c[0],state=c[1],rgb=tuple(c[2]),hold_ms=c[3]).hex() for c in IN['led']]
frames=[T.build_frame(op,IN['session'],IN['tx']+i,bytes.fromhex(h)).hex() for i,(op,h) in enumerate([(T.OP_PEN,'00'*16)]+[(T.OP_VIB,h) for h in vib]+[(T.OP_LED,h) for h in led])]
print(json.dumps({'vib':vib,'led':led,'frames':frames,'ops':[T.OP_PEN,T.OP_VIB,T.OP_LED],'pat':T.VIB_PATTERNS,'pat_text':T.VIB_PATTERN_TEXT,'modes':T.VIB_MODES,'states':T.LED_STATES,'state_text':T.LED_STATE_TEXT,'hold':T.LED_HOLD_MAX_MS}))`,
  { vib: VIB_CASES, led: LED_CASES, session: 0x89abcdef, tx: 0xfffffff0 });
  const vib = VIB_CASES.map((c) => encodeVib(...c)), led = LED_CASES.map((c) => encodeLed(...c));
  assert.equal(out.vib.length, 45); assert.equal(out.led.length, LED_CASES.length);
  assert.deepEqual(vib.map(hex), out.vib);
  assert.deepEqual(led.map(hex), out.led);
  const frames = [[OP.PEN, new Uint8Array(16)], ...vib.map((p) => [OP.VIB, p]), ...led.map((p) => [OP.LED, p])].map(([op, p], i) => hex(buildFrame(op, 0x89abcdef, (0xfffffff0 + i) >>> 0, p)));
  assert.deepEqual(frames, out.frames);
  // 操作码和名字表
  assert.deepEqual([OP.PEN, OP.VIB, OP.LED], out.ops); assert.deepEqual(VIB_PATTERNS, out.pat); assert.deepEqual(VIB_MODES, out.modes); assert.deepEqual(LED_STATES, out.states);
  assert.deepEqual(VIB_PATTERN_TEXT, out.pat_text); assert.deepEqual(LED_STATE_TEXT, out.state_text); assert.equal(LED_HOLD_MAX_MS, out.hold);
});
test('AI 笔编码：penctl.py 拒绝的参数，JS 也拒绝，不发给设备', { skip: !hasPen }, async () => {
  const bad = { vib: [[0, 100, 0], [6, 100, 0], [1, 0, 0], [1, 101, 0], [1, 50, 3], [1, 50, -1]], led: [[3, 0, [0, 0, 0], 0], [1, 10, [0, 0, 0], 0], [2, 0, [256, 0, 0], 0], [2, 0, [0, -1, 0], 0], [2, 0, [1, 2, 3], 60001], [1, 1, [0, 0, 0], -1]] };
  const out = penctl(`
def rej(f):
    try: f(); return False
    except ValueError: return True
print(json.dumps({'vib':[rej(lambda: T.encode_vib(*c)) for c in IN['vib']],'led':[rej(lambda: T.encode_led(c[0],state=c[1],rgb=tuple(c[2]),hold_ms=c[3])) for c in IN['led']]}))`, bad);
  assert.deepEqual(out.vib, bad.vib.map(() => true)); assert.deepEqual(out.led, bad.led.map(() => true));
  for (const c of bad.vib) assert.throws(() => encodeVib(...c), /样式|强度|驱动方式/, JSON.stringify(c));
  for (const c of bad.led) assert.throws(() => encodeLed(...c), /方式|灯效状态|颜色|保持时间/, JSON.stringify(c));
  assert.throws(() => encodeVib(1.5, 50), /样式/); assert.throws(() => encodeLed(2, 0, [1, 2], 0), /颜色/);
  const sent = [], c = new ConfigClient({ send: (b) => { sent.push(b); return true; }, getSession: () => 5, timeoutMs: 20 });
  await assert.rejects(c.vib(9, 100), /样式/); await assert.rejects(c.led(1, 99), /灯效状态/);
  assert.equal(sent.length, 0);
});
test('AI 笔解码：300 组笔状态字节与 penctl.py 的 decode_pen 逐字段一致', { skip: !hasPen }, () => {
  let seed = 20261111; const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return (seed >> 8) & 0xff; };
  const blocks = [new Uint8Array(16), new Uint8Array(16).fill(0xff), ...Array.from({ length: 298 }, () => Uint8Array.from({ length: 16 }, rnd))];
  const out = penctl(`print(json.dumps([T.decode_pen(bytes.fromhex(h)) for h in IN]))`, blocks.map(hex));
  assert.equal(out.length, 300);
  out.forEach((d, i) => assert.deepEqual(decodePen(blocks[i]), fromPy(d), hex(blocks[i])));
  assert.equal(Object.keys(decodePen(blocks[0])).length, Object.keys(PEN_KEYS).length, 'JS 没有多出 penctl 没有的字段');
});
test('AI 笔 × P1 固件 C 代码：JS 编的帧被固件接受，回复解码与 penctl.py 的 parse_reply 一致', { skip: !hasPen }, async () => {
  const s = penShim(), session = await s.session();
  const raws = []; let tx = 100;
  const ask = async (op, payload) => { const raw = await s.raw(buildFrame(op, session, ++tx, payload)); raws.push(raw); const r = parseReply(raw); assert.equal(r.tx, tx); assert.equal(r.op, op); return r; };
  // 0x10–0x19 在 P1 固件上照旧
  assert.deepEqual((await ask(OP.GET)).cfg, DEFAULT_CFG);
  assert.equal((await ask(OP.AUDIO)).audio.leftPct, 99);
  // 0x1A：shim 回固定的笔状态
  let r = await ask(OP.PEN);
  assert.equal(r.code, 0); assert.equal(r.cfg, null); assert.equal(r.audio, null);
  assert.deepEqual(r.pen, { mv: 3987, percent: 80, valid: true, vbus: true, low: false, cutoff: false, adcCalibrated: true, absent: false, pinMv: 1993, spreadMv: 6, vibActive: false, vibCooldown: false, vibLra: false, vibLimitFired: false, vibOk: true, ledState: LED_STATES.charging, ledForce: 0, vibLevel: 0, rgb: [0, 0, 0] });
  // 0x1B：shim 把固件校验后转发的参数回显出来（强度在 vibLevel，样式在 rgb[0]，LRA 在标志位）
  for (const [p, st, m] of VIB_CASES) {
    r = await ask(OP.VIB, encodeVib(p, st, m));
    assert.equal(r.code, 0, JSON.stringify([p, st, m]));
    assert.deepEqual([r.pen.vibActive, r.pen.vibLra, r.pen.vibLevel, r.pen.rgb[0]], [true, m === 2, st, p]);
  }
  // 0x1C：方式、状态号、颜色回显
  for (const c of LED_CASES) {
    const [m, st, rgb] = c;
    r = await ask(OP.LED, encodeLed(...c));
    assert.equal(r.code, 0, JSON.stringify(c));
    assert.equal(r.pen.ledForce, m); assert.equal(r.pen.ledState, m === 1 ? st : LED_STATES.charging); assert.deepEqual(r.pen.rgb, m === 2 ? rgb : [0, 0, 0]);
  }
  // 固件拒绝的负载：口令、范围、保留字节、互斥字段
  const v = (patch) => { const p = encodeVib(1, 100); for (const [i, x] of patch) p[i] = x; return p; };
  const l = (bytes) => { const p = new Uint8Array(16); p.set(bytes); return p; };
  for (const p of [new Uint8Array(16), v([[0, 0x76]]), v([[4, 0]]), v([[4, 6]]), v([[5, 0]]), v([[5, 101]]), v([[6, 3]]), v([[7, 1]]), v([[15, 1]])]) assert.equal((await ask(OP.VIB, p)).code, 3, hex(p));
  for (const p of [l([3]), l([1, 10]), l([0, 1]), l([0, 0, 0, 0, 0, 1]), l([1, 2, 9]), l([2, 1, 9, 9, 9]), l([2, 0, 1, 2, 3, 0x61, 0xea]), l([1, 2, 0, 0, 0, 0, 0, 1])]) assert.equal((await ask(OP.LED, p)).code, 3, hex(p));
  assert.equal((await ask(OP.PEN, l([1]))).code, 3);
  assert.equal((await ask(OP.LED, l([2, 0, 1, 2, 3, 0x60, 0xea]))).code, 0, '60000 ms 正好是上限');
  r = await ask(OP.VIB, new Uint8Array(16));
  assert.deepEqual([...r.cfgBytes], [...encodeCfg(DEFAULT_CFG)], '参数被拒时回复里是指向参数，不是笔状态');
  assert.equal((await s.cfg(buildFrame(OP.PEN, session + 1, 1))).code, 2);
  s.close();
  // 同一批固件回复字节交给 penctl.py 解析，逐字段对比
  const out = penctl(`
o=[]
for h in IN:
    r=T.parse_reply(bytes.fromhex(h)); r.pop('raw_cfg'); o.append(r)
print(json.dumps(o))`, raws.map(hex));
  raws.forEach((raw, i) => {
    const js = parseReply(raw), py = out[i];
    assert.deepEqual([js.op, js.code, js.state, js.session, js.tx, js.telemetry], [py.op, py.code, py.state, py.session, py.tx, py.telemetry]);
    assert.equal(js.pen === null, py.pen === null); assert.equal(js.cfg === null, py.cfg === null); assert.equal(js.audio === null, py.audio === null);
    if (js.pen) assert.deepEqual(js.pen, fromPy(py.pen), hex(raw));
  });
  assert.ok(out.filter((r) => r.pen).length > 100);
});

// ConfigClient 接到一个异步对端上；sent 记下发出的操作码
function wire(respond, timeoutMs = 60) {
  const sent = [];
  const client = new ConfigClient({ send: (b) => { sent.push(b[1]); respond(b, (reply) => client.onReply(reply)); return true; }, getSession: () => wire.session, timeoutMs });
  return { client, sent };
}
test('E24 固件 C 代码不认识 0x1A–0x1C：回“帧格式错误”，面板判为不支持，后面的请求照常', async () => {
  const s = shim(); wire.session = await s.session();
  for (const op of [OP.PEN, OP.VIB, OP.LED]) assert.equal((await s.cfg(buildFrame(op, wire.session, 1, op === OP.VIB ? encodeVib(1, 100) : undefined))).code, 1);
  const { client, sent } = wire((b, reply) => s.cmd('cfg ' + hex(b)).then((l) => reply(unhex(l.slice(2)))), 500);
  const seen = [], panel = new PenPanel({ client, onChange: (p) => seen.push(p.phase), pollMs: 20, fastMs: 5 });
  const probing = panel.start(), get = client.get(); // 探测还在途时就来了别的请求
  await probing;
  assert.equal(panel.phase, 'unsupported'); assert.match(panel.reason, /读笔状态失败：帧格式错误/); assert.equal(panel.pen, null);
  assert.deepEqual((await get).cfg, DEFAULT_CFG);
  assert.equal((await client.set({ ...DEFAULT_CFG, sens: 40 })).cfg.sens, 40);
  assert.equal(await panel.vib(1, 100), false, '不支持时按钮不发帧');
  await nap(80);
  assert.deepEqual(sent, [OP.PEN, OP.GET, OP.SET], '只探测一次，之后不轮询');
  assert.deepEqual(seen, ['probing', 'unsupported']);
  s.close();
});
test('E24 实机路径（0x1A 不回复）：探测超时只占一次队列，一次一帧的顺序不乱；重新检测也只发一帧', async () => {
  const dev = new SimDevice({ mount: null }), lines = []; wire.session = dev.session;
  dev.onLine = (l) => lines.push(l);
  const { client, sent } = wire((b, reply) => { dev.onReport = (id, o) => { if (id === 3) reply(o); }; dev.sendReport(3, b); }, 500);
  const panel = new PenPanel({ client, pollMs: 20, fastMs: 5, probeTimeoutMs: 40 });
  const t0 = performance.now(), probing = panel.start(), live = [];
  for (const sens of [30, 31, 32]) client.setLive({ ...DEFAULT_CFG, sens }, (e, r) => live.push(e ? e.message : r.cfg.sens)); // 探测期间用户在拖滑块
  await tick(); assert.deepEqual(sent, [OP.PEN], '探测在途时别的帧不抢发');
  await probing; const waited = performance.now() - t0;
  assert.equal(panel.phase, 'unsupported'); assert.match(panel.reason, /读笔状态：40 ms 内没有回复/);
  assert.ok(waited >= 35 && waited < 300, `探测占了 ${waited.toFixed(0)} ms`);
  await nap(30);
  assert.deepEqual(live, [30, 32], '滑块照旧：第一份排在探测后面发出，中间的 31 被最新一份顶掉');
  assert.deepEqual(sent, [OP.PEN, OP.SET, OP.SET]);
  assert.ok(lines.some((l) => l.includes('0x1A') && l.includes('不支持')), '虚拟手柄像固件一样只在日志里说一声');
  await nap(100); assert.equal(sent.filter((op) => op === OP.PEN).length, 1, '不支持就不轮询');
  await panel.start();
  assert.equal(panel.phase, 'unsupported'); assert.equal(sent.filter((op) => op === OP.PEN).length, 2);
  assert.equal((await client.audio()).code, 0, '0x17 这类老操作在虚拟手柄上照旧');
});

// 手动时钟的虚拟 AI 笔：now 由测试推进，不靠定时器
function penRig() {
  const dev = new SimDevice({ mount: null, pen: true }); let t = 1000;
  dev.now = () => t; wire.session = dev.session;
  const { client, sent } = wire((b, reply) => { dev.onReport = (id, o) => { if (id === 3) reply(o); }; dev.sendReport(3, b); }, 200);
  const step = (ms, every = 10) => { for (let left = ms; left > 0; left -= every) { t += Math.min(every, left); dev.tick(); } };
  return { dev, client, sent, step, pen: async () => (await client.pen()).pen };
}
test('虚拟 AI 笔：电量缓慢变化、低电与没接电池', async () => {
  const g = penRig();
  let p = await g.pen();
  assert.ok(p.valid && p.vbus && p.adcCalibrated && !p.low && !p.cutoff && !p.absent, JSON.stringify(p));
  assert.ok(Math.abs(p.mv - 3870) <= 3 && Math.abs(p.pinMv * 2 - p.mv) <= 4 && p.spreadMv <= 6, JSON.stringify(p));
  assert.equal(p.percent, battPercent(p.mv)); assert.equal(p.ledState, LED_STATES.charging); assert.equal(p.ledForce, 0);
  const mv0 = p.mv;
  g.step(120000, 500); p = await g.pen();
  assert.ok(p.mv > mv0 + 40 && p.mv < mv0 + 75, `插着 USB 两分钟涨了 ${p.mv - mv0} mV`);
  g.dev.pen.setVbus(false); g.step(120000, 500); const mv1 = (await g.pen()).mv;
  assert.ok(mv1 < p.mv - 40, `拔掉 USB 两分钟掉了 ${p.mv - mv1} mV`); assert.equal((await g.pen()).ledState, LED_STATES.idle);
  // 低电：没插 USB 时红灯慢闪，并振一次“警告”
  g.dev.pen.setBattery(3250); g.step(2100);
  p = await g.pen();
  assert.ok(p.low && !p.cutoff && p.valid && p.percent === 0, JSON.stringify(p)); assert.equal(p.ledState, LED_STATES.low); assert.equal(p.vibActive, true, '进入低电振一次警告');
  g.step(1000); g.dev.pen.setBattery(3050); p = await g.pen();
  assert.ok(p.low && p.cutoff);
  g.dev.pen.setVbus(true); g.dev.pen.setBattery(3050); p = await g.pen();
  assert.ok(p.low && !p.cutoff, '插着 USB 不触发关机门限');
  g.dev.pen.setBattery(3900); p = await g.pen();
  assert.ok(!p.low && p.percent > 60);
  g.dev.pen.setBattery(150); p = await g.pen();
  assert.ok(!p.valid && p.absent && !p.low, JSON.stringify(p));
  // 百分比曲线的几个点（固件 battery.c 的表）
  assert.deepEqual([3300, 3450, 3820, 3987, 4060, 4200, 4300].map(battPercent), [0, 5, 50, 81, 90, 100, 100]);
});
test('虚拟 AI 笔：振动有播放、强度、冷却和录音互斥', async () => {
  const g = penRig();
  let r = await g.client.vib(VIB_PATTERNS.double, 100);
  assert.equal(r.pen.vibActive, true); assert.equal(r.pen.vibOk, true); assert.equal(r.pen.vibLra, false);
  g.step(30); assert.equal((await g.pen()).vibLevel, 100);
  g.step(60); let p = await g.pen(); assert.deepEqual([p.vibActive, p.vibLevel], [true, 0], '两下之间的间隔');
  g.step(60); assert.equal((await g.pen()).vibLevel, 100);
  g.step(60); p = await g.pen(); assert.deepEqual([p.vibActive, p.vibLevel, p.vibCooldown], [false, 0, false]);
  // 长振 70% × 强度 50% = 35%；ERM 头 15 ms 助推到 100%，LRA 不助推
  await g.client.vib(VIB_PATTERNS.long, 50, VIB_MODES.erm); g.step(10); assert.equal((await g.pen()).vibLevel, 100);
  g.step(30); p = await g.pen(); assert.deepEqual([p.vibLevel, p.vibLra], [35, false]);
  g.step(700);
  await g.client.vib(VIB_PATTERNS.long, 50, VIB_MODES.lra); g.step(10); p = await g.pen(); assert.deepEqual([p.vibLevel, p.vibLra], [35, true]);
  g.step(700);
  // 连着触发长振：连续通电到 1900 ms 被强制停，冷却 500 ms 内回“忙”
  for (let i = 0; i < 4; i++) { await g.client.vib(VIB_PATTERNS.long, 100); g.step(500); }
  p = await g.pen(); assert.deepEqual([p.vibActive, p.vibCooldown, p.vibLevel], [false, true, 0], JSON.stringify(p));
  const busy = await g.client.vib(VIB_PATTERNS.click, 100).catch((e) => e);
  assert.match(busy.message, /试振动失败：忙/); assert.equal(busy.code, 5); assert.equal(busy.reply.pen.vibCooldown, true);
  g.step(300); await assert.rejects(g.client.vib(VIB_PATTERNS.click, 100), /忙/, '冷却没满 500 ms');
  g.step(250); assert.equal((await g.client.vib(VIB_PATTERNS.click, 100)).pen.vibActive, true); g.step(100);
  // 录音时不振，状态灯是录音红灯
  g.dev.rec = true; g.dev.readyAt = 0; g.step(20);
  await assert.rejects(g.client.vib(VIB_PATTERNS.click, 100), /忙/);
  p = await g.pen(); assert.equal(p.ledState, LED_STATES.recording); assert.deepEqual(p.rgb, [102, 0, 0]);
  g.dev.rec = false; g.step(20);
  // 固件会拒绝的负载，虚拟笔也回“参数超出范围”，回复里是指向参数
  const raw = await new Promise((res) => { g.dev.onReport = (id, o) => { if (id === 3) res(parseReply(o)); }; g.dev.sendReport(3, buildFrame(OP.VIB, g.dev.session, 9)); });
  assert.equal(raw.code, 3); assert.deepEqual([...raw.cfgBytes], [...encodeCfg(DEFAULT_CFG)]);
  await assert.rejects(g.client.request(OP.PEN, Uint8Array.of(1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)), /参数超出范围/);
});
test('虚拟 AI 笔：状态灯自动、强制状态、强制颜色与限时回显', async () => {
  const g = penRig();
  let p = (await g.client.led(2, 0, [255, 128, 1], 300)).pen;
  assert.equal(p.ledForce, 2); g.step(20);
  p = await g.pen(); assert.deepEqual([p.ledForce, p.rgb], [2, [102, 51, 0]], '亮度上限 40%');
  g.step(300); p = await g.pen(); assert.deepEqual([p.ledForce, p.ledState], [0, LED_STATES.charging], '300 ms 到期回自动');
  assert.ok(p.rgb[0] > 0 && p.rgb[2] === 0, '橙色呼吸：' + p.rgb);
  await g.client.led(1, LED_STATES.recording); g.step(20);
  p = await g.pen(); assert.deepEqual([p.ledForce, p.ledState, p.rgb], [1, LED_STATES.recording, [102, 0, 0]]);
  g.step(5000); assert.equal((await g.pen()).ledForce, 1, '不限时的强制一直保持');
  await g.client.led(1, LED_STATES.off); g.step(20); assert.deepEqual((await g.pen()).rgb, [0, 0, 0]);
  await g.client.led(0); g.step(20);
  p = await g.pen(); assert.deepEqual([p.ledForce, p.ledState], [0, LED_STATES.charging]);
  // 自动时跟随设备状态：接管 → 拔掉 USB 后是青色；校准中是白色闪
  g.dev.pen.setVbus(false); g.dev.owner = 1; g.dev.lease = Infinity; g.step(20); assert.equal((await g.pen()).ledState, LED_STATES.host);
  g.dev.owner = 0; g.dev.state = 1; g.dev.calUntil = Infinity; g.step(20); assert.equal((await g.pen()).ledState, LED_STATES.calibrating);
  for (const bad of [[3], [1, 10], [0, 1], [1, 2, 9], [2, 1, 9, 9, 9], [2, 0, 1, 2, 3, 0x61, 0xea]]) { const pl = new Uint8Array(16); pl.set(bad); await assert.rejects(g.client.request(OP.LED, pl), /参数超出范围/, String(bad)); }
});
test('AI 笔面板：探测成功后轮询，页面不可见时停、回来续上；操作以设备回显为准；断开即停', async () => {
  const dev = new SimDevice({ mount: null, pen: true, speed: 20 }); wire.session = dev.session;
  const { client, sent } = wire((b, reply) => { dev.onReport = (id, o) => { if (id === 3) reply(o); }; dev.sendReport(3, b); });
  let hidden = false; const phases = [];
  const panel = new PenPanel({ client, onChange: (p) => { if (phases.at(-1) !== p.phase) phases.push(p.phase); }, isHidden: () => hidden, pollMs: 25, fastMs: 5 });
  const reads = () => sent.filter((op) => op === OP.PEN).length;
  await panel.start();
  assert.equal(panel.phase, 'ready'); assert.equal(panel.pen.valid, true); assert.equal(reads(), 1);
  await nap(140); const n1 = reads();
  assert.ok(n1 >= 3 && n1 <= 7, `140 ms 里按 25 ms 间隔读了 ${n1 - 1} 次`);
  hidden = true; await nap(60); const n2 = reads(); await nap(120);
  assert.equal(reads(), n2, '页面不可见时不发帧'); assert.equal(panel.paused, true);
  hidden = false; panel.wake(); await nap(60);
  assert.ok(reads() > n2, '回到前台继续读');
  // 试振动：回显里是“播放中”，随后加快读取直到回落
  assert.equal(await panel.vib(VIB_PATTERNS.warn, 80, VIB_MODES.lra), true);
  assert.deepEqual([panel.pen.vibActive, panel.pen.vibLra, panel.error], [true, true, '']);
  await nap(120); assert.equal(panel.pen.vibActive, false);
  // 连点：上一帧没回来之前的点击被忽略，不排队
  const a = panel.vib(1, 100), b = panel.vib(1, 100);
  assert.deepEqual(await Promise.all([a, b]), [true, false]);
  // 设备回“忙”：显示原因，同时采用回复里的状态
  dev.rec = true; dev.readyAt = 0;
  assert.equal(await panel.vib(1, 100), false); assert.match(panel.error, /忙/);
  dev.rec = false;
  assert.equal(await panel.led(2, 0, [0, 0, 255], 40), true);
  assert.deepEqual([panel.pen.ledForce, panel.error], [2, '']);
  await nap(80); assert.equal(panel.pen.ledForce, 0, '限时到期后自己读回了“自动”');
  assert.equal(await panel.led(1, 99), false); assert.match(panel.error, /灯效状态/);
  // 同时别的请求照常
  assert.deepEqual((await client.get()).cfg, DEFAULT_CFG);
  panel.stop(); const n3 = reads(); await nap(80);
  assert.equal(reads(), n3); assert.equal(panel.phase, 'off'); assert.equal(panel.pen, null);
  assert.deepEqual(phases, ['probing', 'ready', 'off']);
});
test('AI 笔面板：读着读着没回复，连续 3 次后停止轮询；显示文案', async () => {
  const dev = new SimDevice({ mount: null, pen: true }); wire.session = dev.session;
  let mute = false;
  const { client, sent } = wire((b, reply) => { dev.onReport = (id, o) => { if (id === 3 && !mute) reply(o); }; dev.sendReport(3, b); }, 15);
  const panel = new PenPanel({ client, pollMs: 10, fastMs: 5 });
  await panel.start(); assert.equal(panel.phase, 'ready');
  mute = true; await nap(200);
  assert.equal(panel.phase, 'lost'); assert.match(panel.reason, /没有回复/);
  const n = sent.length; await nap(60); assert.equal(sent.length, n, '停止轮询');
  mute = false; await panel.start(); assert.equal(panel.phase, 'ready'); panel.stop();

  const base = { mv: 3987, percent: 80, valid: true, vbus: true, low: false, cutoff: false, adcCalibrated: true, absent: false, pinMv: 1993, spreadMv: 6, vibActive: false, vibCooldown: false, vibLra: false, vibLimitFired: false, vibOk: true, ledState: 4, ledForce: 0, vibLevel: 0, rgb: [80, 28, 0] };
  assert.deepEqual(battView(base), { volts: '3.99 V', percent: '约 80%', bar: 80, usb: '已插（VBUS 存在）', note: '', warn: '', cls: '' });
  assert.match(battView({ ...base, low: true, vbus: false }).warn, /电量低/); assert.equal(battView({ ...base, low: true }).cls, 'bad');
  assert.match(battView({ ...base, low: true, cutoff: true }).warn, /关机门限/);
  assert.match(battView({ ...base, vbus: false }).usb, /未检测到/);
  assert.match(battView({ ...base, valid: false, absent: true }).warn, /没接电池/); assert.equal(battView({ ...base, valid: false }).volts, '—');
  assert.match(battView({ ...base, adcCalibrated: false }).note, /仅供参考/);
  assert.match(vibView(base).text, /^空闲/); assert.match(vibView({ ...base, vibActive: true, vibLevel: 35, vibLra: true }).text, /播放中 · 线性马达.*35%/);
  assert.deepEqual([vibView({ ...base, vibCooldown: true }).cls, vibView({ ...base, vibOk: false }).cls], ['warn', 'bad']); assert.match(vibView({ ...base, vibOk: false }).text, /不可用/);
  assert.match(vibView({ ...base, vibLimitFired: true }).text, /硬时限/);
  assert.match(ledView(base).text, /插着 USB（橙色呼吸） · 自动 · R\/G\/B 80\/28\/0/); assert.equal(ledView(base).css, 'rgb(80,28,0)');
  assert.match(ledView({ ...base, ledForce: 2 }).text, /^自选颜色 · 强制颜色/); assert.match(ledView({ ...base, ledState: 9, ledForce: 1 }).text, /录音中.*强制状态/);
  assert.deepEqual(hexToRgb('#ff8001'), [255, 128, 1]); assert.throws(() => hexToRgb('red'), /颜色/);
  assert.match(NOT_PEN, /不是 AI 笔，或固件不支持/);
});

// 页面接线。node 里没有浏览器，这里用一个只够 main.js 跑起来的假 DOM：#id 必须真的写在 template.html 里（写错会像浏览器一样拿到 null），
// 初始的 hidden / disabled / checked / value 也取自模板。它查的是“脚本和模板对得上、点了有反应”，不是版式，也不是真浏览器。
function fakePage() {
  const html = readFileSync(new URL('./template.html', import.meta.url), 'utf8'), byId = new Map(), loose = new Map();
  const ctx2d = new Proxy({}, { get: () => () => {}, set: () => true });
  const make = (tag = 'div') => {
    const kids = [], handlers = {}, classes = new Set();
    const el = {
      tagName: tag, textContent: '', hidden: false, disabled: false, value: '', checked: false, dataset: {}, style: {}, width: 300, height: 150, scrollTop: 0, scrollHeight: 0,
      classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c), toggle: (c, on) => ((on ?? !classes.has(c)) ? classes.add(c) : classes.delete(c)) },
      get className() { return [...classes].join(' '); }, set className(v) { classes.clear(); for (const c of String(v).split(/\s+/).filter(Boolean)) classes.add(c); },
      append: (...n) => { kids.push(...n); }, replaceChildren: (...n) => { kids.length = 0; kids.push(...n); }, get children() { return kids; }, get childElementCount() { return kids.length; }, get firstChild() { return kids.length ? { remove: () => kids.shift() } : null; },
      addEventListener: (t, f) => { (handlers[t] ??= []).push(f); }, fire: (t, e = {}) => { for (const f of handlers[t] ?? []) f({ target: el, currentTarget: el, preventDefault() {}, ...e }); },
      getContext: () => ctx2d, getBoundingClientRect: () => ({ width: 0, height: 0, left: 0, top: 0 }), removeAttribute() {}, setPointerCapture() {}, remove() {},
    };
    return el;
  };
  const one = (sel) => {
    const m = /^#([\w-]+)$/.exec(sel);
    if (!m) { if (!loose.has(sel)) loose.set(sel, make()); return loose.get(sel); }
    if (byId.has(m[1])) return byId.get(m[1]);
    const t = new RegExp(`<(\\w+)([^>]*\\bid="${m[1]}"[^>]*)>`).exec(html);
    if (!t) return null;
    const el = make(t[1]), attrs = t[2];
    el.hidden = /\shidden\b/.test(attrs); el.disabled = /\sdisabled\b/.test(attrs); el.checked = /\schecked\b/.test(attrs);
    el.className = /\bclass="([^"]*)"/.exec(attrs)?.[1] ?? '';
    el.value = /\bvalue="([^"]*)"/.exec(attrs)?.[1] ?? (t[1] === 'select' ? /<option value="([^"]*)"/.exec(html.slice(t.index, html.indexOf('</select>', t.index)))?.[1] ?? '' : '');
    byId.set(m[1], el); return el;
  };
  const keys = ['L', 'R', 'V', 'S'].map((k) => Object.assign(make('button'), { dataset: { k } }));
  const document = { hidden: false, documentElement: make('html'), querySelector: one, querySelectorAll: (sel) => (sel === '#keys button' ? keys : []), createElement: make, addEventListener() {} };
  Object.assign(globalThis, { document, window: globalThis, devicePixelRatio: 1, requestAnimationFrame() {}, getComputedStyle: () => ({ getPropertyValue: () => '' }), addEventListener() {}, location: { href: '' } });
  return { $: one, ids: () => [...byId.keys()] };
}
test('页面接线（假 DOM）：虚拟 AI 笔的面板点得动；换成虚拟手柄显示“不是 AI 笔”，调参照常', async () => {
  const { $, ids } = fakePage();
  await import('./main.js');
  const host = globalThis.__host, until = async (fn, ms = 1500) => { for (const t0 = performance.now(); performance.now() - t0 < ms;) { if (fn()) return true; await nap(10); } return false; };
  try {
  assert.equal($('#penBody').hidden, true); assert.equal($('#penNote').textContent, '连接设备后自动检测。');
  assert.equal($('#penVibs').children.length, 5); assert.equal($('#penLedState').children.length, 10);

  await $('#useSimPen').onclick();
  assert.ok(await until(() => host.pen?.phase === 'ready'), '虚拟 AI 笔被认出来');
  assert.equal($('#penBody').hidden, false); assert.equal($('#penNote').hidden, true); assert.equal($('#penRetryRow').hidden, true);
  assert.equal($('#penSim').hidden, false, '标明是模拟数据'); assert.equal($('#penSimBox').hidden, false); assert.match($('#kvLink').textContent, /虚拟 AI 笔（模拟数据）/); assert.match($('#banner').textContent, /虚拟 AI 笔：数据是模拟的/);
  assert.match($('#penVolt').textContent, /^3\.8\d V$/); assert.match($('#penPct').textContent, /^约 \d+%$/); assert.match($('#penUsb').textContent, /已插/); assert.equal($('#penWarn').hidden, true);
  assert.match($('#penLedText').textContent, /插着 USB（橙色呼吸） · 自动/); assert.match($('#penVibState').textContent, /^空闲/);
  assert.ok(host.cfg && !$('#save').disabled, '指向参数照常读到');
  // 振动：强度滑块 + 驱动方式 → 设备回显“播放中”，播完回“空闲”
  $('#penStrength').value = '60'; $('#penStrength').fire('input'); assert.equal($('#penStrengthOut').textContent, '60');
  $('#penMode').value = '2';
  $('#penVibs').children[3].onclick(); // 长振 600 ms
  assert.ok(await until(() => /播放中 · 线性马达.*42%/.test($('#penVibState').textContent)), $('#penVibState').textContent); // 70% × 60%
  assert.ok(await until(() => /^空闲 · 最近一次按线性马达/.test($('#penVibState').textContent), 2000), $('#penVibState').textContent);
  // 状态灯：自选颜色限时 → 回显 → 到期回自动
  $('#penLedMode').value = '2'; $('#penLedMode').fire('change');
  assert.deepEqual([$('#penLedStateBox').hidden, $('#penLedColorBox').hidden, $('#penLedHoldBox').hidden], [true, false, false]);
  $('#penLedColor').value = '#0000ff'; $('#penLedHold').value = '0.5'; $('#penLedApply').onclick();
  assert.ok(await until(() => /自选颜色 · 强制颜色 · R\/G\/B 0\/0\/102/.test($('#penLedText').textContent)), $('#penLedText').textContent);
  assert.equal($('#penSwatch').style.background, 'rgb(0,0,102)');
  assert.ok(await until(() => / · 自动 · /.test($('#penLedText').textContent), 2000), '限时到期回自动');
  $('#penLedMode').value = '1'; $('#penLedMode').fire('change'); $('#penLedState').value = '9'; $('#penLedHold').value = '0'; $('#penLedApply').onclick();
  assert.ok(await until(() => /录音中（红色常亮） · 强制状态/.test($('#penLedText').textContent)), $('#penLedText').textContent);
  $('#penLedHold').value = '61'; $('#penLedApply').onclick();
  assert.ok(await until(() => !$('#penErr').hidden)); assert.match($('#penErr').textContent, /保持时间/);
  // 低电提示（虚拟笔专用开关）
  $('#penSimLow').checked = true; $('#penSimLow').fire('change');
  assert.ok(await until(() => !$('#penWarn').hidden)); assert.match($('#penWarn').textContent, /电量低/); assert.match($('#penVolt').textContent, /^3\.2\d V$/);

  // ---- 书写 / 笔尖压感 ----
  const flags = () => $('#tipFlags').children.map((x) => `${x.className}:${x.textContent}`).join(' | ');
  assert.ok(await until(() => host.tip?.phase === 'ready'), '认出笔尖压感');
  assert.equal($('#tipBody').hidden, false); assert.equal($('#tipNote').hidden, true); assert.equal($('#tipMode').children.length, 3);
  assert.match(flags(), /warn:霍尔未上电（书写模式关）/); assert.equal($('#tipState').textContent, '未上电'); assert.equal($('#tipPressure').textContent, '0 / 1023');
  assert.equal($('#tipZero').disabled, true, '没上电时归零按钮不可点'); assert.match($('#tipZero').title, /先把模式切到/);
  assert.deepEqual([$('#tipMode').value, $('#tipHaptic').checked, $('#tipDown').value, $('#tipUp').value, $('#tipScale').value], ['0', false, '40', '25', '200'], '表单取自设备回显');
  assert.equal($('#tipApply').disabled, true); assert.equal($('#tipDirty').hidden, true);
  // 模式：只上报 → 上电、自动归零
  $('#tipMode').value = '2'; $('#tipMode').fire('change');
  assert.ok(await until(() => $('#tipState').textContent === '抬笔', 2500), `${$('#tipState').textContent} / ${flags()}`);
  assert.doesNotMatch(flags(), /未上电|未归零|饱和|驱动异常/); assert.match(flags(), /ok:读数稳定/);
  assert.match($('#tipRaw').textContent, /^16[45]\d mV$/); assert.match($('#tipBase').textContent, /^16[45]\d mV$/); assert.match($('#tipNoise').textContent, /^\d+ mV$/);
  assert.equal($('#tipZero').disabled, false); assert.equal($('#tipDirty').hidden, false, '改了模式还没保存');
  // 阈值校验：不合格的不发，按钮灰掉，说明原因
  $('#tipDown').value = '20'; $('#tipDown').fire('input');
  assert.equal($('#tipFormErr').hidden, false); assert.match($('#tipFormErr').textContent, /1 ≤ 抬笔 < 落笔 ≤ 1023/); assert.equal($('#tipApply').disabled, true);
  await $('#tipApply').onclick(); assert.equal(host.tip.tip.downThr, 40, '不合格时点了也不发');
  $('#tipDown').value = '300'; $('#tipUp').value = '100'; $('#tipScale').value = '1501'; $('#tipScale').fire('input');
  assert.match($('#tipFormErr').textContent, /量程需在 20–1500 mV/);
  $('#tipScale').value = '12.5'; $('#tipScale').fire('input'); assert.match($('#tipFormErr').textContent, /整数/);
  $('#tipScale').value = '400'; $('#tipScale').fire('input');
  assert.equal($('#tipFormErr').hidden, true); assert.equal($('#tipApply').disabled, false);
  await nap(450); assert.equal($('#tipDown').value, '300', '轮询回来的设备值不覆盖正在改的表单');
  await $('#tipApply').onclick();
  assert.deepEqual([host.tip.tip.downThr, host.tip.tip.upThr, host.tip.tip.fullScaleMv], [300, 100, 400]); assert.equal($('#tipApply').disabled, true);
  assert.equal($('#tipDownMark').style.left, `${300 / 1023 * 100}%`);
  // 归零、落笔振动、保存
  await $('#tipZero').onclick(); assert.equal($('#tipErr').hidden, true, $('#tipErr').textContent);
  assert.ok(await until(() => $('#tipState').textContent === '抬笔', 2500), '归零完成');
  $('#tipHaptic').checked = true; $('#tipHaptic').fire('change');
  assert.ok(await until(() => /落笔振动开/.test(flags())), flags());
  await $('#tipSave').onclick();
  assert.equal($('#tipDirty').hidden, true, '保存后“未保存”消失'); assert.deepEqual(host.sim.pen.tip.saved, { mode: 2, haptic: true, down: 300, up: 100, fullScaleMv: 400 });
  // 笔迹预览：按住拖动 = 压下笔尖；抬起断笔
  assert.match($('#tipInkHint').textContent, /虚拟笔：在上面按住鼠标拖动/);
  $('#tipInk').fire('pointerdown', { clientX: 0.2, clientY: 0.5, pointerId: 1 });
  assert.ok(await until(() => $('#tipState').textContent === '落笔'), `${$('#tipState').textContent} ${$('#tipPressure').textContent}`);
  assert.ok(parseInt($('#tipPressure').textContent, 10) >= 300); assert.match($('#tipOffset').textContent, /^-\d+ mV$/); assert.notEqual($('#tipBar').style.width, '0%');
  for (let i = 1; i <= 6; i++) { $('#tipInk').fire('pointermove', { clientX: 0.2 + i * 0.08, clientY: 0.5, pointerId: 1 }); await nap(30); }
  assert.ok(host.ink.segs.length >= 5, `画了 ${host.ink.segs.length} 段`); assert.ok(host.ink.segs.every((g) => g.w > 0.6 && g.w <= 8));
  $('#tipInk').fire('pointerup', { pointerId: 1 });
  assert.ok(await until(() => $('#tipState').textContent === '抬笔'));
  const n = host.ink.segs.length; $('#tipInk').fire('pointermove', { clientX: 0.9, clientY: 0.9, pointerId: 1 }); assert.equal(host.ink.segs.length, n, '抬笔后移动不出墨');
  $('#tipInkClear').onclick(); assert.equal(host.ink.segs.length, 0);
  // 仅虚拟笔的两个开关：饱和、驱动异常要醒目
  $('#tipSimSat').checked = true; $('#tipSimSat').fire('change');
  assert.ok(await until(() => /bad:饱和/.test(flags())), flags());
  await $('#tipZero').onclick(); await nap(700);
  assert.match(flags(), /warn:未归零/); assert.equal($('#tipState').textContent, '归零中');
  $('#tipSimSat').checked = false; $('#tipSimSat').fire('change');
  assert.ok(await until(() => $('#tipState').textContent === '抬笔', 2500), '不饱和了自己归零');
  $('#tipSimFail').checked = true; $('#tipSimFail').fire('change');
  assert.ok(await until(() => /bad:驱动异常/.test(flags()) && /warn:霍尔未上电/.test(flags())), flags());
  $('#tipMode').value = '1'; $('#tipMode').fire('change');
  assert.ok(await until(() => !$('#tipErr').hidden)); assert.match($('#tipErr').textContent, /笔尖压感失败：不可用/); assert.equal($('#tipMode').value, '2', '被拒后下拉框回到设备的实际模式');
  $('#tipSimFail').checked = false; $('#tipSimFail').fire('change');

  // 换成 E24 形态的虚拟手柄：不认 0x1A
  await $('#useSim').onclick();
  assert.equal($('#tipBody').hidden, true); assert.equal(host.tip?.phase, 'off');
  assert.equal($('#penBody').hidden, true); assert.equal($('#penSimLow').checked, false);
  assert.ok(await until(() => host.pen?.phase === 'unsupported'), '探测超时后判为不支持');
  assert.match($('#penNote').textContent, /当前设备不是 AI 笔，或固件不支持。其它功能不受影响。/); assert.equal($('#penNote').hidden, false);
  assert.equal($('#penBody').hidden, true); assert.equal($('#penRetryRow').hidden, false); assert.equal($('#penSim').hidden, true);
  assert.ok(host.cfg && !$('#save').disabled && !$('#recal').disabled, '调参面板照常');
  assert.equal(host.tip.phase, 'off', '不是 AI 笔就不去探测 0x1D'); assert.equal($('#tipBody').hidden, true);
  await $('#reload').onclick(); assert.equal($('#cfgErr').hidden, true, $('#cfgErr').textContent);
  await $('#save').onclick(); assert.equal($('#cfgErr').hidden, true, $('#cfgErr').textContent);
  $('#penRetry').onclick(); assert.equal(host.pen.phase, 'probing');
  assert.ok(await until(() => host.pen?.phase === 'unsupported'));

  await $('#useSim').onclick(); // 关掉
  assert.equal(host.sim, null); assert.equal(host.pen, null); assert.equal(host.tip, null); assert.equal($('#penNote').textContent, '连接设备后自动检测。');
  for (const id of ['penCard', 'penRead', 'penBar', 'penAdc', 'useSimPen']) assert.ok(ids().includes(id) || $('#' + id), id);
  } finally { if (host.sim) await $(host.sim.pen ? '#useSimPen' : '#useSim').onclick(); } // 断言失败也要把虚拟设备的定时器停掉，否则测试进程退不出去
});

// ---------- AI 笔 P1：笔尖压感 0x1D ----------
const TIP_KEYS = { raw_mv: 'rawMv', baseline_mv: 'baselineMv', pressure: 'pressure', powered: 'powered', zeroed: 'zeroed', down: 'down', saturated: 'saturated', haptic: 'haptic', driver_ok: 'driverOk', stable: 'stable', mode: 'mode', down_thr: 'downThr', up_thr: 'upThr', full_scale_mv: 'fullScaleMv', noise_mv: 'noiseMv', rezero_count: 'rezeroCount' };
const tipFromPy = (d) => Object.fromEntries(Object.entries(d).map(([k, v]) => { assert.ok(TIP_KEYS[k], 'penctl 多了字段 ' + k); return [TIP_KEYS[k], v]; }));
const LEVEL_CASES = [[40, 25, 200], [2, 1, 20], [1023, 1022, 1500], [600, 300, 100], [256, 255, 1000], [1023, 1, 20], [300, 299, 257]];
const LEVEL_BAD = [[1, 1, 200], [40, 0, 200], [1024, 25, 200], [40, 40, 200], [25, 40, 200], [40, 25, 19], [40, 25, 1501], [1, 0, 200]];
const MODE_CASES = [0, 1, 2].flatMap((m) => [false, true].map((h) => [m, h]));
const tipRaw = (bytes) => { const p = new Uint8Array(16); p.set(bytes); return p; };

test('笔尖压感编码：0x1D 各子命令与 penctl.py 逐字节一致（含整帧）；越界的阈值量程两边都拒绝', { skip: !hasPen }, async () => {
  const out = penctl(`
def rej(f):
    try: f(); return False
    except ValueError: return True
sub=[T.encode_tip_sub(n).hex() for n in (0,1,4)]
lv=[T.encode_tip_levels(*c).hex() for c in IN['lv']]
md=[T.encode_tip_mode(c[0],c[1]).hex() for c in IN['md']]
frames=[T.build_frame(T.OP_TIP,IN['session'],IN['tx']+i,bytes.fromhex(h)).hex() for i,h in enumerate(sub+lv+md)]
print(json.dumps({'sub':sub,'lv':lv,'md':md,'frames':frames,'op':T.OP_TIP,'subs':[T.TIP_SUB_STATUS,T.TIP_SUB_ZERO,T.TIP_SUB_LEVELS,T.TIP_SUB_MODE,T.TIP_SUB_SAVE],'modes':T.TIP_MODES,'mode_text':T.TIP_MODE_TEXT,'pmax':T.TIP_PRESSURE_MAX,
  'bad':[rej(lambda: T.encode_tip_levels(*c)) for c in IN['bad']],'bad_mode':rej(lambda: T.encode_tip_mode(3)),'bad_sub':[rej(lambda: T.encode_tip_sub(n)) for n in (2,3,5)]}))`,
  { lv: LEVEL_CASES, md: MODE_CASES, bad: LEVEL_BAD, session: 0x12345678, tx: 7 });
  const sub = [TIP_SUB.STATUS, TIP_SUB.ZERO, TIP_SUB.SAVE].map(encodeTipSub), lv = LEVEL_CASES.map((c) => encodeTipLevels(...c)), md = MODE_CASES.map((c) => encodeTipMode(...c));
  assert.deepEqual(sub.map(hex), out.sub); assert.deepEqual(lv.map(hex), out.lv); assert.deepEqual(md.map(hex), out.md);
  assert.deepEqual([...sub, ...lv, ...md].map((p, i) => hex(buildFrame(OP.TIP, 0x12345678, 7 + i, p))), out.frames);
  assert.equal(OP.TIP, out.op); assert.deepEqual(Object.values(TIP_SUB), out.subs); assert.deepEqual(TIP_MODES, out.modes); assert.deepEqual(TIP_MODE_TEXT, out.mode_text); assert.equal(TIP_PRESSURE_MAX, out.pmax);
  // 约束：1 ≤ 抬笔 < 落笔 ≤ 1023，量程 20–1500
  assert.deepEqual(out.bad, LEVEL_BAD.map(() => true)); assert.equal(out.bad_mode, true); assert.deepEqual(out.bad_sub, [true, true, true]);
  for (const c of LEVEL_CASES) assert.deepEqual(tipLevelProblems(...c), [], String(c));
  for (const c of LEVEL_BAD) { assert.ok(tipLevelProblems(...c).length, String(c)); assert.throws(() => encodeTipLevels(...c), /阈值需满足|量程需在/, String(c)); }
  assert.deepEqual(tipLevelProblems(40, 40, 10), ['阈值需满足 1 ≤ 抬笔 < 落笔 ≤ 1023', '量程需在 20–1500 mV']);
  assert.deepEqual(tipLevelProblems(40.5, 25, 200), ['阈值和量程要填整数']); assert.deepEqual(tipLevelProblems(40, NaN, 200), ['阈值和量程要填整数']);
  assert.throws(() => encodeTipMode(3), /模式/); for (const n of [2, 3, 5]) assert.throws(() => encodeTipSub(n), /子命令/);
  const sent = [], c = new ConfigClient({ send: (b) => { sent.push(b); return true; }, getSession: () => 5, timeoutMs: 20 });
  await assert.rejects(c.tipLevels(25, 40, 200), /阈值需满足/); await assert.rejects(c.tipMode(7), /模式/);
  assert.equal(sent.length, 0, '不合格的不发给设备');
});
test('笔尖压感解码：300 组状态字节与 penctl.py 的 decode_tip 逐字段一致', { skip: !hasPen }, () => {
  let seed = 4242; const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return (seed >> 8) & 0xff; };
  const blocks = [new Uint8Array(16), new Uint8Array(16).fill(0xff), ...Array.from({ length: 298 }, () => Uint8Array.from({ length: 16 }, rnd))];
  const out = penctl(`print(json.dumps([T.decode_tip(bytes.fromhex(h)) for h in IN]))`, blocks.map(hex));
  assert.equal(out.length, 300);
  out.forEach((d, i) => assert.deepEqual(decodeTip(blocks[i]), tipFromPy(d), hex(blocks[i])));
  assert.equal(Object.keys(decodeTip(blocks[0])).length, Object.keys(TIP_KEYS).length);
});
test('笔尖压感 × P1 固件 C 代码（devcfg.c + tip.c）：收发字节、约束、结果码 4 和 6、各标志位', { skip: !hasPen }, async () => {
  const s = penShim(), session = await s.session(); wire.session = session;
  const raws = [], { client } = wire((b, reply) => s.raw(b).then((raw) => { raws.push(raw); reply(raw); }), 500);
  const feed = async (mv, n) => decodeTip(unhex((await s.cmd(`tip ${mv} ${n}`)).slice(2)));
  let r = await client.tip();
  assert.equal(r.op, OP.TIP); assert.equal(raws[0][1], 0x9d, '回复 [1] = 0x9D'); assert.equal(r.cfg, null); assert.equal(r.pen, null);
  assert.deepEqual(r.tip, { rawMv: 0, baselineMv: 0, pressure: 0, powered: false, zeroed: false, down: false, saturated: false, haptic: false, driverOk: true, stable: false, mode: 0, downThr: 40, upThr: 25, fullScaleMv: 200, noiseMv: 0, rezeroCount: 0 });
  assert.deepEqual([...r.cfgBytes], [0, 0, 0, 0, 0, 0, 0x20, 0, 40, 0, 25, 0, 200, 0, 0, 0], '默认状态的 16 字节');
  let t = await feed(900, 200); assert.ok(!t.down && t.pressure === 0, '没上电时喂什么都不落笔');
  // 归零：没上电 → 结果码 6
  const e6 = await client.tipZero().catch((e) => e);
  assert.equal(e6.code, 6); assert.match(e6.message, /笔尖压感失败：不可用（书写模式关着、霍尔没上电/); assert.equal(e6.reply.tip.powered, false);
  // 模式：只上报 → 上电、未归零 → 喂 64 个稳定样本后归零
  t = (await client.tipMode(TIP_MODES.report)).tip;
  assert.deepEqual([t.mode, t.powered, t.zeroed, t.haptic], [2, true, false, false]);
  t = await feed(1652, 64); assert.ok(t.zeroed && t.baselineMv === 1652 && t.pressure === 0 && !t.down, JSON.stringify(t));
  t = await feed(1552, 20); assert.ok(t.down && t.pressure === 512 && t.rawMv === 1552, JSON.stringify(t)); // 100 mV / 200 mV × 1023
  assert.deepEqual((await client.tip()).tip, t, '0x1D 读状态与 shim 直接导出的状态一致');
  // 阈值与量程：边界值全部被固件接受并回显
  for (const [d, u, fs] of LEVEL_CASES) { t = (await client.tipLevels(d, u, fs)).tip; assert.deepEqual([t.downThr, t.upThr, t.fullScaleMv], [d, u, fs]); }
  t = (await client.tipLevels(600, 300, 100)).tip;
  assert.equal((await feed(1552, 4)).pressure, 1023);
  t = await feed(1612, 20); assert.ok(t.down && t.pressure === 409, '409 高于抬笔阈值 300，仍落笔');
  t = await feed(1632, 20); assert.ok(!t.down && t.pressure === 205, '205 低于抬笔阈值，抬笔');
  // 固件拒绝的负载（结果码 3）：越界、保留字节、互斥字段。JS 编码器不肯编，这里直接拼字节
  const lvRaw = (d, u, fs, extra = []) => tipRaw([2, 0, d & 255, d >> 8, u & 255, u >> 8, fs & 255, fs >> 8, ...extra]);
  for (const p of [...LEVEL_BAD.map((c) => lvRaw(...c)), lvRaw(40, 25, 200, [1]), tipRaw([2, 1, 40, 0, 25, 0, 200, 0]), tipRaw([5]), tipRaw([0, 1]), tipRaw([1, 0, 0, 0, 0, 0, 0, 1]), tipRaw([4, 0, 1]),
    tipRaw([3, 3]), tipRaw([3, 1, 2]), tipRaw([3, 1, 1, 1]), tipRaw([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1])]) {
    const e = await client.request(OP.TIP, p).catch((x) => x);
    assert.equal(e.code, 3, hex(p)); assert.match(e.message, /笔尖压感失败：参数超出范围/);
  }
  t = (await client.tip()).tip; assert.deepEqual([t.downThr, t.upThr, t.fullScaleMv, t.mode], [600, 300, 100, 2], '被拒的请求没改配置');
  // 手动归零、饱和、落笔振动标志
  assert.equal((await client.tipZero()).tip.zeroed, false);
  assert.equal((await feed(1700, 70)).baselineMv, 1700);
  t = await feed(60, 20); assert.ok(t.saturated && t.down && t.pressure === 1023, JSON.stringify(t));
  await feed(1700, 40);
  t = (await client.tipMode(TIP_MODES.click, true)).tip; assert.deepEqual([t.mode, t.haptic, t.powered], [1, true, true]);
  t = await feed(1700, 40); assert.equal(t.stable, true); assert.ok(t.noiseMv <= 12);
  // 保存：成功；NVS 写失败 → 结果码 4，回复里仍带有效状态
  assert.equal((await client.tipSave()).tip.mode, 1);
  await s.cmd('savefail 1');
  const e4 = await client.tipSave().catch((e) => e);
  assert.equal(e4.code, 4); assert.match(e4.message, /笔尖压感失败：保存失败（NVS）/); assert.equal(e4.reply.tip.mode, 1);
  await s.cmd('savefail 0');
  t = (await client.tipMode(TIP_MODES.off)).tip; assert.deepEqual([t.mode, t.powered, t.zeroed, t.rawMv], [0, false, false, 0]);
  s.close();
  // 同一批固件回复交给 penctl.py 的 parse_reply，逐字段对比
  const out = penctl(`print(json.dumps([T.parse_reply(bytes.fromhex(h))['tip'] for h in IN]))`, raws.map(hex));
  raws.forEach((raw, i) => assert.deepEqual(parseReply(raw).tip, tipFromPy(out[i]), hex(raw)));
  assert.ok(raws.length > 35);
});
test('笔尖压感探测：E24 固件 C 代码回“帧格式错误”；没有压感的旧 P1 固件不回复；两种都判为不支持且不再发', async () => {
  const s = shim(); wire.session = await s.session();
  assert.equal((await s.cfg(buildFrame(OP.TIP, wire.session, 1))).code, 1);
  let w = wire((b, reply) => s.cmd('cfg ' + hex(b)).then((l) => reply(unhex(l.slice(2)))), 500);
  let panel = new TipPanel({ client: w.client, idleMs: 20, liveMs: 5 });
  await panel.start();
  assert.equal(panel.phase, 'unsupported'); assert.match(panel.reason, /笔尖压感失败：帧格式错误/); assert.equal(await panel.zero(), false);
  await nap(80); assert.deepEqual(w.sent, [OP.TIP]); s.close();
  // 旧 P1：认 0x1A–0x1C，不认 0x1D
  const dev = new SimDevice({ mount: null, pen: true, tip: false, speed: 20 }), lines = []; wire.session = dev.session; dev.onLine = (l) => lines.push(l);
  w = wire((b, reply) => { dev.onReport = (id, o) => { if (id === 3) reply(o); }; dev.sendReport(3, b); }, 500);
  const pen = new PenPanel({ client: w.client, pollMs: 30, fastMs: 5 });
  panel = new TipPanel({ client: w.client, idleMs: 20, liveMs: 5, probeTimeoutMs: 40 });
  await pen.start(); assert.equal(pen.phase, 'ready');
  const probing = panel.start(), other = w.client.get();
  await probing;
  assert.equal(panel.phase, 'unsupported'); assert.match(panel.reason, /笔尖压感：40 ms 内没有回复/); assert.deepEqual((await other).cfg, DEFAULT_CFG);
  await nap(120);
  assert.equal(w.sent.filter((op) => op === OP.TIP).length, 1, '不支持就不轮询'); assert.ok(w.sent.filter((op) => op === OP.PEN).length >= 3, 'AI 笔的电量轮询照常');
  assert.ok(lines.some((l) => l.includes('0x1D') && l.includes('不支持')));
  dev.tel = true; dev.tick(); assert.ok(lines.some((l) => l.startsWith('{')) && !lines.some((l) => l.includes('"p":')), '旧固件的遥测行没有 p 字段');
  panel.feed({ p: 500, pd: 1, pmv: 1500 }); assert.equal(panel.live, null);
  pen.stop(); assert.match(NO_TIP, /没有笔尖压感/);
});
test('虚拟 AI 笔的笔尖：上电、归零、压力、回差、饱和、驱动异常、落笔振动、遥测字段', async () => {
  const g = penRig(), tp = g.dev.pen.tip; tp.noise = 0;
  const tip = async () => (await g.client.tip()).tip;
  let t = await tip();
  assert.deepEqual([t.mode, t.powered, t.zeroed, t.driverOk, t.downThr, t.upThr, t.fullScaleMv, t.rawMv], [0, false, false, true, 40, 25, 200, 0]);
  await assert.rejects(g.client.tipZero(), (e) => e.code === 6 && /不可用/.test(e.message));
  t = (await g.client.tipMode(2)).tip; assert.deepEqual([t.powered, t.zeroed], [true, false]);
  g.step(200); assert.equal((await tip()).zeroed, false, '64 个样本 × 5 ms 之前还没归零');
  g.step(200); t = await tip();
  assert.deepEqual([t.zeroed, t.baselineMv, t.rawMv, t.pressure, t.down, t.stable, t.saturated], [true, 1650, 1650, 0, false, true, false]);
  // 压下一半行程：120 mV / 200 mV × 1023 = 614
  tp.press = 0.5; g.step(50); t = await tip();
  assert.deepEqual([t.down, t.pressure, t.rawMv], [true, 614, 1530]);
  // 遥测行带 p / pd / pmv，现有解析照收
  const lines = []; g.dev.onLine = (l) => lines.push(l); g.dev.tel = true; g.step(30);
  const d = parseLine(lines.at(-1)); assert.equal(d.kind, 'imu'); assert.deepEqual([d.data.p, d.data.pd, d.data.pmv], [614, 1, 1530]);
  g.dev.tel = false;
  // 回差：落笔后压力回到 25–40 之间不抬笔，≤ 25 才抬
  tp.press = 6 / 240; g.step(50); t = await tip(); assert.deepEqual([t.down, t.pressure], [true, 31]);
  tp.press = 4 / 240; g.step(50); t = await tip(); assert.deepEqual([t.down, t.pressure], [false, 20]);
  tp.press = 6 / 240; g.step(50); assert.equal((await tip()).down, false, '31 没到落笔阈值 40');
  tp.press = 0; g.step(50);
  // 阈值与量程生效；非法负载回 3，回复里是指向参数
  t = (await g.client.tipLevels(800, 700, 200)).tip; assert.deepEqual([t.downThr, t.upThr, t.fullScaleMv], [800, 700, 200]);
  tp.press = 0.5; g.step(50); assert.deepEqual([(await tip()).down, (await tip()).pressure], [false, 614]);
  t = (await g.client.tipLevels(40, 25, 100)).tip; g.step(50); t = await tip(); assert.deepEqual([t.down, t.pressure], [true, 1023]);
  tp.press = 0; g.step(50);
  for (const bad of [[2, 0, 40, 0, 40, 0, 200, 0], [2, 0, 40, 0, 25, 0, 19, 0], [5], [3, 3], [3, 1, 2], [0, 1], [2, 1, 40, 0, 25, 0, 200, 0]]) {
    const e = await g.client.request(OP.TIP, tipRaw(bad)).catch((x) => x);
    assert.equal(e.code, 3, String(bad)); assert.deepEqual([...e.reply.cfgBytes], [...encodeCfg(DEFAULT_CFG)]);
  }
  // 落笔振动：默认不振；开了以后落笔振一下“轻点”
  tp.press = 0.5; g.step(30); assert.equal((await g.pen()).vibActive, false); tp.press = 0; g.step(50);
  t = (await g.client.tipMode(1, true)).tip; assert.deepEqual([t.mode, t.haptic, t.zeroed], [1, true, true], '只改模式不丢零点');
  tp.press = 0.5; g.step(20); assert.equal((await g.pen()).vibActive, true); g.step(40); assert.equal((await g.pen()).vibActive, false, '轻点只有 25 ms');
  tp.press = 0; g.step(50);
  // 保存
  assert.equal((await g.client.tipSave()).code, 0); assert.deepEqual(tp.saved, { mode: 1, haptic: true, down: 40, up: 25, fullScaleMv: 100 });
  // 饱和：读数到底；饱和时归零归不了
  tp.forceMv = 60; g.step(100); t = await tip(); assert.deepEqual([t.saturated, t.rawMv], [true, 60]);
  assert.equal((await g.client.tipZero()).tip.zeroed, false); g.step(600); assert.equal((await tip()).zeroed, false);
  tp.forceMv = null; g.step(500); t = await tip(); assert.deepEqual([t.saturated, t.zeroed, t.baselineMv], [false, true, 1650]);
  // 驱动异常：霍尔断电，开模式回 6；关模式仍然可以
  tp.setDriver(false); t = await tip(); assert.deepEqual([t.driverOk, t.powered, t.zeroed, t.mode], [false, false, false, 1]);
  await assert.rejects(g.client.tipMode(2), (e) => e.code === 6);
  assert.equal((await g.client.tipMode(0)).tip.mode, 0);
  tp.setDriver(true); t = (await g.client.tipMode(2)).tip; assert.deepEqual([t.driverOk, t.powered], [true, true]);
  await assert.rejects(g.client.vib(6, 100), /样式/); assert.equal((await g.client.vib(VIB_PATTERNS.tick, 100)).pen.vibActive, true, '第 5 种样式“轻点”可以单独试');
});
test('笔尖压感面板：轮询快慢、遥测优先、页面不可见暂停、操作回显、未保存标记', async () => {
  const dev = new SimDevice({ mount: null, pen: true, speed: 20 }), tp = dev.pen.tip; wire.session = dev.session; tp.noise = 0;
  const { client, sent } = wire((b, reply) => { dev.onReport = (id, o) => { if (id === 3) reply(o); }; dev.sendReport(3, b); });
  let hidden = false; const phases = [];
  const panel = new TipPanel({ client, onChange: (p) => { if (phases.at(-1) !== p.phase) phases.push(p.phase); }, isHidden: () => hidden, liveMs: 10, telMs: 60, idleMs: 100 });
  const reads = () => sent.filter((op) => op === OP.TIP).length;
  assert.equal(panel.live, null); assert.equal(panel.unsaved, false);
  await panel.start();
  assert.equal(panel.phase, 'ready'); assert.deepEqual([panel.tip.mode, panel.tip.powered, panel.unsaved], [0, false, false]);
  assert.deepEqual(panel.live, { pressure: 0, down: false, rawMv: 0, source: 'poll' });
  await nap(250); const idle = reads() - 1; assert.ok(idle >= 1 && idle <= 3, `模式关着 250 ms 读了 ${idle} 次`);
  assert.equal(await panel.zero(), false); assert.match(panel.error, /不可用/); assert.equal(panel.tip.powered, false);
  assert.equal(await panel.setMode(2, false), true); assert.deepEqual([panel.tip.mode, panel.tip.powered, panel.error, panel.unsaved], [2, true, '', true]);
  await nap(150); assert.equal(panel.tip.zeroed, true, '上电后勤读，自己看到归零完成');
  const n0 = reads(); await nap(150); const live = reads() - n0; assert.ok(live >= 6, `上电后 150 ms 读了 ${live} 次`);
  tp.press = 0.5; await nap(60);
  assert.deepEqual(panel.live, { pressure: 614, down: true, rawMv: 1530, source: 'poll' });
  // 遥测优先，过期后退回读状态
  panel.feed({ p: 700, pd: 1, pmv: 1513 }); assert.deepEqual(panel.live, { pressure: 700, down: true, rawMv: 1513, source: 'tel' });
  panel.feed({ h: 1, vv: 2 }); assert.equal(panel.live.pressure, 700, '没有 p 字段的行不理');
  const n1 = reads(); for (let i = 0; i < 12; i++) { panel.feed({ p: 700, pd: 1, pmv: 1513 }); await nap(20); }
  const slow = reads() - n1; assert.ok(slow >= 2 && slow <= 7, `有遥测的 240 ms 里读了 ${slow} 次（没有遥测时会是二十来次）`);
  panel.tel.at -= 600; assert.equal(panel.live.source, 'poll', '遥测 0.5 秒没来就不再信它');
  tp.press = 0; await nap(60); assert.equal(panel.live.down, false);
  // 阈值：不合格的不发；合格的以回显为准
  assert.equal(await panel.setLevels(25, 40, 200), false); assert.match(panel.error, /1 ≤ 抬笔 < 落笔 ≤ 1023/);
  assert.equal(await panel.setLevels(40, 25, 1501), false); assert.match(panel.error, /20–1500/);
  assert.equal(await panel.setLevels(300, 100, 400), true); assert.deepEqual([panel.tip.downThr, panel.tip.upThr, panel.tip.fullScaleMv, panel.error], [300, 100, 400, '']);
  // 连点只发一帧；保存后“未保存”消失；再改又出现
  const a = panel.setMode(1, true), b = panel.setMode(2, true); assert.deepEqual(await Promise.all([a, b]), [true, false]); assert.equal(panel.tip.mode, 1);
  assert.equal(panel.unsaved, true); assert.equal(await panel.save(), true); assert.equal(panel.unsaved, false);
  assert.equal(await panel.setLevels(301, 100, 400), true); assert.equal(panel.unsaved, true);
  assert.equal(await panel.setLevels(300, 100, 400), true); assert.equal(panel.unsaved, false, '改回去就不算未保存');
  // 归零：马上“未归零”，随后自己读到完成
  assert.equal(await panel.zero(), true); assert.equal(panel.tip.zeroed, false); await nap(150); assert.equal(panel.tip.zeroed, true);
  hidden = true; await nap(60); const n3 = reads(); await nap(100); assert.equal(reads(), n3, '页面不可见时不发帧'); assert.equal(panel.paused, true);
  hidden = false; panel.wake(); await nap(40); assert.ok(reads() > n3);
  assert.deepEqual((await client.get()).cfg, DEFAULT_CFG, '别的请求照常');
  panel.stop(); const n4 = reads(); await nap(80); assert.equal(reads(), n4); assert.deepEqual(phases, ['probing', 'ready', 'off']);
});
test('笔尖压感显示与笔迹：标志位文案、压力条、线宽', () => {
  const base = { rawMv: 1550, baselineMv: 1650, pressure: 512, powered: true, zeroed: true, down: true, saturated: false, haptic: false, driverOk: true, stable: true, mode: 2, downThr: 40, upThr: 25, fullScaleMv: 200, noiseMv: 3, rezeroCount: 0 };
  const flags = (t) => tipView(t).flags.map((f) => `${f.cls}:${f.text}`);
  let v = tipView(base);
  assert.deepEqual([v.state, v.stateCls, v.pressure, v.raw, v.baseline, v.offset, v.noise, v.ready], ['落笔', 'ok', 512, '1550 mV', '1650 mV', '-100 mV', '3 mV', true]);
  assert.ok(Math.abs(v.bar - 50.05) < 0.01 && Math.abs(v.downMark - 3.91) < 0.01 && Math.abs(v.upMark - 2.44) < 0.01);
  assert.deepEqual(flags(base), ['ok:读数稳定']);
  assert.deepEqual(tipView({ ...base, down: false, pressure: 3, rawMv: 1651 }).state, '抬笔'); assert.equal(tipView({ ...base, rawMv: 1700 }).offset, '+50 mV');
  // 实时值来自遥测时，压力 / 落笔 / 读数用实时的，其余用状态
  v = tipView(base, { pressure: 900, down: false, rawMv: 1474 }); assert.deepEqual([v.state, v.pressure, v.raw, v.offset, v.baseline], ['抬笔', 900, '1474 mV', '-176 mV', '1650 mV']);
  // 要醒目的四种
  const off = { ...base, powered: false, zeroed: false, down: false, pressure: 0, rawMv: 0, baselineMv: 0, stable: false, mode: 0 };
  assert.deepEqual(flags(off), ['warn:霍尔未上电（书写模式关）']);
  v = tipView(off); assert.deepEqual([v.state, v.stateCls, v.pressure, v.bar, v.raw, v.baseline, v.offset, v.noise], ['未上电', 'warn', 0, 0, '—', '—', '—', '—']);
  const zeroing = { ...base, zeroed: false, down: false, pressure: 0, baselineMv: 0 };
  assert.deepEqual(flags(zeroing), ['warn:未归零：让笔尖悬空别碰，约 0.3 秒', 'ok:读数稳定']); assert.deepEqual([tipView(zeroing).state, tipView(zeroing).baseline, tipView(zeroing).offset], ['归零中', '—', '—']);
  assert.deepEqual(flags({ ...base, saturated: true, stable: false }), ['bad:饱和：霍尔输出到头，查供电、焊接和磁铁位置', ':读数不稳定']);
  assert.deepEqual(flags({ ...off, driverOk: false, mode: 1 }), ['bad:驱动异常：压感 ADC 初始化失败', 'warn:霍尔未上电']);
  assert.deepEqual(flags({ ...base, haptic: true, rezeroCount: 2 }), ['ok:读数稳定', ':落笔振动开', 'warn:卡滞保护触发过 2 次']);
  assert.equal(tipView({ ...zeroing, saturated: true }).flags.filter((f) => f.cls === 'bad' || f.cls === 'warn').length, 2, '未归零和饱和可以同时出现');
  // 线宽随压力单调变粗，范围 0.6–8 像素
  assert.equal(inkWidth(0), 0.6); assert.equal(inkWidth(1023), 8); assert.equal(inkWidth(5000), 8); assert.ok(inkWidth(300) < inkWidth(600));
  const ink = new Ink(3);
  assert.equal(ink.point(0.1, 0.1, 500, false), null);
  assert.deepEqual(ink.point(0.1, 0.1, 1023, true), { x0: 0.1, y0: 0.1, x1: 0.1, y1: 0.1, w: 8 }, '落笔第一下是一个点');
  assert.equal(ink.point(0.1, 0.1, 1023, true), null, '原地不动不重复画');
  assert.deepEqual(ink.point(0.2, 0.1, 0, true), { x0: 0.1, y0: 0.1, x1: 0.2, y1: 0.1, w: 0.6 });
  ink.point(0.3, 0.1, 100, false); assert.equal(ink.last, null);
  assert.deepEqual(ink.point(0.5, 0.5, 512, true).x0, 0.5, '抬笔后再落笔不连到上一笔');
  ink.point(0.6, 0.5, 512, true); assert.equal(ink.segs.length, 3, '超过上限丢最早的'); ink.clear(); assert.deepEqual([ink.segs.length, ink.last], [0, null]);
});
