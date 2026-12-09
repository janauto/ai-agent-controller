// 前端「界面侧」纯逻辑单测：cues 数据完整性、SSE 解析、api 封装、flow 决策函数与状态机（全部假依赖，不碰 DOM、不调真接口）。
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

import {
  STAGES, stageInfo, keyName, firstKeyName, keyHints, SAMPLES, sampleUrl, TAGS, TAG_NAMES, flowSteps,
  IMAGE_SIZES, ACTION_ORDER, ACTION_LABELS, HANDLE_ACTIONS,
} from '../public/js/cues.js';
import { SSEParser, createApi, ApiError, OFFLINE_MESSAGE, isAbort, arrayBufferToBase64 } from '../public/js/api.js';
import {
  needsConfirm, availableTargets, defaultTargetId, nextTargetId, afterTranslate, findLastPrompt, resolveTool,
  planDispatch, executeStep, cancelStep, compareTargetId, displayedVersionId, baseVersionId, undoTargetId,
  restPhase, stepOfError, lassoPayload, versionLabel, fmtSec, Flow, initialState,
} from '../public/js/flow.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

// ---------- 共用的假数据 ----------
const TOOLS = [
  { id: 'image-api', name: '我的生图软件', kind: 'image-api', enabled: true },
  { id: 'claude-code', name: 'Claude Code', kind: 'desktop', aliases: ['claude', '克劳德'], enabled: true },
  { id: 'cursor', name: 'Cursor', kind: 'desktop', enabled: true },
  { id: 'frontmost', name: '当前窗口', kind: 'desktop', enabled: false },
];
const CONFIG = {
  version: 1, stage: 1, tools: TOOLS, defaultImageTool: 'image-api', defaultCodeTool: 'claude-code',
  confirmApply: { 1: false, 2: false, 3: true, 4: true, 5: true },
  image: { size: '1024*1024', strictLasso: false },
  keys: { talk: ['Space', 'KeyV'], execute: ['Enter', 'NumpadEnter'], cancel: ['Escape'], lasso: ['KeyL'], cycle: ['KeyR'], compare: ['KeyC'] },
  ui: { recordingMode: false, showCues: true, fontScale: 1 },
  audio: { deviceId: '', preferBoardMic: true, boardMicNames: ['Held-key microphone'] },
};
const V1 = { id: 'a1', parentId: null, kind: 'generate', url: '/files/a1.png', prompt: 'p1' };
const V2 = { id: 'a2', parentId: 'a1', kind: 'edit', url: '/files/a2.png', prompt: 'p2' };
const V3 = { id: 'a3', parentId: 'a2', kind: 'edit', url: '/files/a3.png', prompt: 'p3' };

// =============================== cues ===============================
test('cues：五个档位齐全，能力开关和 DESIGN §4.4 一致', () => {
  assert.equal(STAGES.length, 5);
  STAGES.forEach((s, i) => {
    assert.equal(s.n, i + 1);
    assert.ok(s.name && s.segment && s.shots && s.intro, `第 ${s.n} 档缺说明`);
    assert.match(s.shots, /^镜\d/);
    assert.ok(s.cues.length >= 2, `第 ${s.n} 档提词卡太少`);
    for (const c of s.cues) {
      assert.ok(c.text && c.text.trim(), '提词卡没有台词');
      assert.match(c.shot, /镜\d/, `「${c.text}」缺镜号出处`);
    }
  });
  const [s1, s2, s3, s4, s5] = STAGES;
  assert.deepEqual([s1.canvas, s1.dispatch, s1.lasso], [false, false, false]);
  assert.deepEqual([s2.canvas, s2.dispatch, s2.autoDispatch, s2.lasso], [true, true, true, false]);
  assert.deepEqual([s3.dispatch, s3.autoDispatch, s3.lasso], [true, false, false]);
  assert.deepEqual([s4.lasso, s4.autoDispatch, s4.desktop], [true, false, false]);
  assert.deepEqual([s5.lasso, s5.handle, s5.desktop], [true, true, true]);
  // 关键台词都在
  const all = STAGES.flatMap((s) => s.cues.map((c) => c.text)).join('|');
  for (const line of ['帮我把背景改成五彩斑斓的黑', '把刚才的提示词交给我设置的生图软件，生成一张图', '低调地炸一下', '就这里啊', '把这个放大一点', '让 Claude Code 写个脚本']) {
    assert.ok(all.includes(line), '缺台词：' + line);
  }
  // 「先圈」的卡要标 needsLasso，且只出现在能圈的档位
  for (const s of STAGES) for (const c of s.cues) if (c.needsLasso) assert.ok(s.lasso, `第 ${s.n} 档不能圈却有「先圈」卡`);
});

test('cues：stageInfo 越界收回 1–5，flowSteps 随档位', () => {
  assert.equal(stageInfo(0).n, 1);
  assert.equal(stageInfo(9).n, 5);
  assert.equal(stageInfo('3').n, 3);
  assert.equal(stageInfo(undefined).n, 1);
  assert.deepEqual(flowSteps(1), ['listen', 'translate', 'copy']);
  assert.deepEqual(flowSteps(4), ['listen', 'translate', 'dispatch', 'make', 'adopt']);
});

test('cues：按键名、按键提示、标签、尺寸、动作名', () => {
  assert.equal(keyName('Space'), '空格');
  assert.equal(keyName('Enter'), '回车');
  assert.equal(keyName('Escape'), 'Esc');
  assert.equal(keyName('KeyV'), 'V');
  assert.equal(keyName('Digit3'), '3');
  assert.equal(keyName('F5'), 'F5');
  assert.equal(keyName('Numpad7'), '小键盘7');
  assert.equal(keyName(''), '');
  assert.equal(firstKeyName(CONFIG.keys, 'execute'), '回车');
  assert.equal(firstKeyName({}, 'execute'), '');
  for (let n = 1; n <= 5; n++) {
    const h = keyHints(n, CONFIG.keys);
    assert.ok(h.length >= 3);
    for (const x of h) assert.ok(x.text);
  }
  assert.equal(keyHints(1, CONFIG.keys)[1].keys[0], '回车');
  assert.deepEqual(TAG_NAMES, ['生成', '修改', '派活', '编程', '反问']);
  for (const t of TAG_NAMES) assert.ok(TAGS[t].tone);
  assert.equal(IMAGE_SIZES[0].value, '1024*1024');
  assert.deepEqual(IMAGE_SIZES.map((x) => x.value), ['1024*1024', '1328*1328', '1664*928', '928*1664']);
  for (const a of ACTION_ORDER) assert.ok(ACTION_LABELS[a]);
  assert.ok(HANDLE_ACTIONS.some((x) => x.value === 'execute-or-lasso'));
});

test('cues：示例语音文件都在，URL 做了编码', () => {
  assert.equal(SAMPLES.length, 4);
  for (const s of SAMPLES) {
    assert.ok(existsSync(path.join(ROOT, 'samples', s.file)), '缺示例语音 ' + s.file);
    assert.ok(TAG_NAMES.includes(s.expect));
    const u = sampleUrl(s.file);
    assert.match(u, /^\/samples\/[\w%.-]+$/);
    assert.equal(decodeURIComponent(u), '/samples/' + s.file);
  }
});

// =============================== SSE / api ===============================
test('SSEParser：跨块拼接、CRLF、多行 data、注释、flush', () => {
  const p = new SSEParser();
  let ev = p.push('event: tag\ndata: {"tag":"生');
  assert.deepEqual(ev, []);
  ev = p.push('成"}\n\nevent: delta\r\ndata: {"text":"深黑"}\r\n\r\n: 心跳\n\n');
  assert.deepEqual(ev, [{ event: 'tag', data: { tag: '生成' } }, { event: 'delta', data: { text: '深黑' } }]);
  ev = p.push('data: line1\ndata: line2\n\n');
  assert.deepEqual(ev, [{ event: 'message', data: 'line1\nline2' }]);
  p.push('event: done\ndata: {"ms":12}');
  assert.deepEqual(p.flush(), [{ event: 'done', data: { ms: 12 } }]);
  assert.deepEqual(p.flush(), []);
});

function sseResponse(chunks, { status = 200, delay = 0 } = {}) {
  const enc = new TextEncoder();
  const stream = new ReadableStream({
    async start(c) {
      for (const ch of chunks) { if (delay) await new Promise((r) => setTimeout(r, delay)); c.enqueue(enc.encode(ch)); }
      c.close();
    },
  });
  return new Response(stream, { status, headers: { 'Content-Type': 'text/event-stream; charset=utf-8' } });
}
const json = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json' } });

test('api.translate：POST + 流式读取，事件按顺序回调，返回 done', async () => {
  let seen = null;
  const api = createApi({
    fetchImpl: async (url, init) => {
      seen = { url, init };
      return sseResponse(['event: tag\ndata: {"tag":"生成"}\n\nevent: del', 'ta\ndata: {"text":"以深黑"}\n\n', 'event: delta\ndata: {"text":"为底"}\n\nevent: done\ndata: {"tag":"生成","text":"以深黑为底","ms":1500,"firstMs":670,"model":"qwen3.8-flash"}\n\n']);
    },
  });
  const order = [];
  const done = await api.translate({ utterance: '帮我把背景改成五彩斑斓的黑', stage: 1 }, {
    onTag: (t) => order.push('tag:' + t), onDelta: (t) => order.push('d:' + t),
  });
  assert.equal(seen.url, '/api/translate');
  assert.equal(seen.init.method, 'POST');
  assert.equal(JSON.parse(seen.init.body).stage, 1);
  assert.deepEqual(order, ['tag:生成', 'd:以深黑', 'd:为底']);
  assert.equal(done.text, '以深黑为底');
  assert.equal(done.firstMs, 670);
});

test('api.translate：error 事件、没收到 done、HTTP 错误都变成中文 ApiError', async () => {
  const a1 = createApi({ fetchImpl: async () => sseResponse(['event: error\ndata: {"message":"被限流了，等几秒再试","kind":"rate"}\n\n']) });
  await assert.rejects(a1.translate({}), (e) => e instanceof ApiError && e.kind === 'rate' && e.step === 'translate' && /限流/.test(e.message));
  const a2 = createApi({ fetchImpl: async () => sseResponse(['event: delta\ndata: {"text":"半句"}\n\n']) });
  await assert.rejects(a2.translate({}), (e) => e.kind === 'network' && /断/.test(e.message));
  const a3 = createApi({ fetchImpl: async () => json({ ok: false, error: { message: '百炼密钥无效或没有这个模型的权限', kind: 'auth', step: 'translate' } }, 401) });
  await assert.rejects(a3.translate({}), (e) => e.kind === 'auth' && e.status === 401 && /密钥/.test(e.message));
});

test('api：连不上 → 「本机服务没开」；中止 → abort；服务端错误透传 kind/step', async () => {
  const off = createApi({ fetchImpl: async () => { throw new TypeError('Failed to fetch'); } });
  await assert.rejects(off.state(), (e) => e.kind === 'offline' && e.message === OFFLINE_MESSAGE && /本机服务没开/.test(e.message));
  const ab = createApi({ fetchImpl: async (u, init) => new Promise((_, rej) => init.signal.addEventListener('abort', () => rej(Object.assign(new Error('aborted'), { name: 'AbortError' })))) });
  const ctrl = new AbortController();
  const p = ab.generate({ prompt: 'x' }, { signal: ctrl.signal });
  ctrl.abort();
  await assert.rejects(p, (e) => isAbort(e) && e.kind === 'abort');
  const bad = createApi({ fetchImpl: async () => json({ ok: false, error: { message: '内容被安全审核拦下，换个说法试试', kind: 'moderation', step: 'generate' } }, 400) });
  await assert.rejects(bad.generate({ prompt: 'x' }), (e) => e.kind === 'moderation' && e.step === 'generate');
  const html = createApi({ fetchImpl: async () => new Response('<html>', { status: 500 }) });
  await assert.rejects(html.state(), (e) => e.kind === 'server' && /HTTP 500/.test(e.message));
});

test('api：各接口的方法、路径、请求体', async () => {
  const calls = [];
  const api = createApi({ fetchImpl: async (url, init = {}) => { calls.push([init.method || 'GET', url, init.body ? JSON.parse(init.body) : undefined]); return json({ ok: true }); } });
  await api.putConfig({ stage: 3 });
  await api.setCurrent('v9');
  await api.importKey({ text: 'DASHSCOPE_API_KEY=sk-x' });
  await api.deleteKey();
  await api.deliver({ toolId: 'claude-code', text: 'hi' });
  await api.log(7);
  await api.openSession('s1');
  assert.deepEqual(calls, [
    ['PUT', '/api/config', { stage: 3 }],
    ['POST', '/api/session/current', { versionId: 'v9' }],
    ['POST', '/api/keys/import', { text: 'DASHSCOPE_API_KEY=sk-x' }],
    ['DELETE', '/api/keys', undefined],
    ['POST', '/api/deliver', { toolId: 'claude-code', text: 'hi' }],
    ['GET', '/api/log?after=7', undefined],
    ['POST', '/api/session/open', { id: 's1' }],
  ]);
  assert.equal(arrayBufferToBase64(new TextEncoder().encode('呆毛').buffer), Buffer.from('呆毛').toString('base64'));
});

// =============================== flow 纯函数 ===============================
test('flow：应用前确认默认值与配置', () => {
  assert.equal(needsConfirm(CONFIG, 2), false);
  assert.equal(needsConfirm(CONFIG, 3), true);
  assert.equal(needsConfirm({}, 2), false);
  assert.equal(needsConfirm({}, 4), true);
  assert.equal(needsConfirm({ confirmApply: { 4: false } }, 4), false);
});

test('flow：各档位可派目标（第 1 档不能派，第 2–4 档只有生图，第 5 档才有桌面工具）', () => {
  assert.deepEqual(availableTargets(TOOLS, 1), []);
  assert.deepEqual(availableTargets(TOOLS, 2).map((t) => t.id), ['image-api']);
  assert.deepEqual(availableTargets(TOOLS, 4).map((t) => t.id), ['image-api']);
  assert.deepEqual(availableTargets(TOOLS, 5).map((t) => t.id), ['image-api', 'claude-code', 'cursor']);
  assert.equal(defaultTargetId(CONFIG, 5), 'image-api');
  assert.equal(defaultTargetId(CONFIG, 1), null);
  const list = availableTargets(TOOLS, 5);
  assert.equal(nextTargetId(list, 'image-api'), 'claude-code');
  assert.equal(nextTargetId(list, 'cursor'), 'image-api');
  assert.equal(nextTargetId(list, 'nope'), 'image-api');
  assert.equal(nextTargetId([], 'x'), null);
});

test('flow：翻译完怎么办（afterTranslate）', () => {
  assert.equal(afterTranslate({ stage: 1, tag: '生成' }), 'wait');
  assert.equal(afterTranslate({ stage: 1, tag: '派活' }), 'no-dispatch');
  assert.equal(afterTranslate({ stage: 1, tag: '派活', force: true }), 'no-dispatch');
  assert.equal(afterTranslate({ stage: 2, tag: '生成' }), 'auto');
  assert.equal(afterTranslate({ stage: 2, tag: '反问' }), 'askback');
  assert.equal(afterTranslate({ stage: 3, tag: '修改' }), 'wait');
  assert.equal(afterTranslate({ stage: 3, tag: '派活' }), 'auto');
  assert.equal(afterTranslate({ stage: 4, tag: '修改', force: true }), 'auto');
  assert.equal(afterTranslate({ stage: 5, tag: '编程' }), 'wait');
  assert.equal(afterTranslate({ stage: 5, tag: '反问', force: true }), 'askback');
});

test('flow：选工具（resolveTool）', () => {
  const r = (o) => resolveTool({ tools: TOOLS, config: CONFIG, ...o });
  assert.equal(r({ tag: '生成', selectedId: 'image-api', stage: 2 }).tool.id, 'image-api');
  assert.equal(r({ tag: '生成', selectedId: 'cursor', stage: 2 }).tool.id, 'image-api'); // 第 2 档 cursor 不可用
  assert.equal(r({ tag: '生成', selectedId: 'cursor', stage: 5 }).tool.id, 'cursor');
  assert.equal(r({ tag: '编程', selectedId: 'image-api', stage: 5 }).tool.id, 'claude-code');
  assert.equal(r({ tag: '编程', selectedId: 'cursor', stage: 5 }).tool.id, 'cursor');
  assert.equal(r({ tag: '编程', serverTarget: 'cursor', selectedId: 'image-api', stage: 5 }).tool.id, 'cursor');
  const blocked = r({ tag: '编程', serverTarget: 'claude-code', selectedId: 'image-api', stage: 3 });
  assert.equal(blocked.tool, null);
  assert.equal(blocked.blocked.id, 'claude-code');
  assert.equal(r({ tag: '派活', serverTarget: 'image-api', selectedId: 'image-api', stage: 2 }).tool.id, 'image-api');
  assert.equal(r({ tag: '派活', serverTarget: 'claude-code', stage: 3 }).blocked.id, 'claude-code');
  assert.equal(r({ tag: '派活', serverTarget: 'claude-code', stage: 5 }).tool.id, 'claude-code');
});

test('flow：派活计划（planDispatch）', () => {
  const img = TOOLS[0]; const cc = TOOLS[1];
  assert.equal(planDispatch({ tag: '生成', prompt: 'p', tool: img }).kind, 'generate');
  assert.equal(planDispatch({ tag: '修改', prompt: 'p', tool: img, hasImage: false }).kind, 'generate'); // 没图改走生成
  const e = planDispatch({ tag: '修改', prompt: '放大', tool: img, hasImage: true });
  assert.deepEqual([e.kind, e.instruction, e.toolName], ['edit', '放大', '我的生图软件']);
  const d = planDispatch({ tag: '编程', prompt: '写脚本', tool: cc });
  assert.deepEqual([d.kind, d.toolId, d.text], ['deliver', 'claude-code', '写脚本']);
  assert.equal(planDispatch({ tag: '生成', prompt: 'p', tool: cc }).kind, 'deliver'); // 选了桌面工具就投文字
  assert.equal(planDispatch({ tag: '反问', prompt: '哪里？', tool: img }).kind, 'none');
  // 派活：用上一条提示词重走
  const re = planDispatch({ tag: '派活', prompt: '我的生图软件', tool: img, hasImage: false, lastPrompt: { tag: '生成', text: '深黑背景' } });
  assert.deepEqual([re.kind, re.prompt, re.reuse.text], ['generate', '深黑背景', '深黑背景']);
  const re2 = planDispatch({ tag: '派活', prompt: 'x', tool: img, hasImage: true, lastPrompt: { tag: '修改', text: '更高级' } });
  assert.equal(re2.kind, 'edit');
  assert.equal(planDispatch({ tag: '派活', prompt: 'x', tool: img, lastPrompt: null }).kind, 'error');
  assert.match(planDispatch({ tag: '编程', prompt: 'x', tool: null, blocked: cc }).message, /第 5 档/);
  assert.equal(planDispatch({ tag: '生成', prompt: 'x', tool: null }).kind, 'error');
  assert.deepEqual(findLastPrompt([{ tag: '生成', text: 'a' }, { tag: '修改', text: 'b' }, { tag: '派活', text: '软件' }]), { tag: '修改', text: 'b' });
  assert.equal(findLastPrompt([{ tag: '反问', text: 'x' }]), null);
});

test('flow：执行键按顺序找事做（executeStep）', () => {
  const base = { ...initialState(), stage: 3 };
  assert.equal(executeStep({ ...base, phase: 'listening' }), 'hint-listening');
  assert.equal(executeStep({ ...base, phase: 'translating' }), 'hint-translating');
  assert.equal(executeStep({ ...base, phase: 'dispatching' }), 'hint-busy');
  assert.equal(executeStep({ ...base, phase: 'ready', prompt: 'p', tag: '生成' }), 'dispatch');
  assert.equal(executeStep({ ...base, stage: 1, phase: 'ready', prompt: 'p', tag: '生成' }), 'copy');
  assert.equal(executeStep({ ...base, phase: 'ready', prompt: '哪里？', tag: '反问' }), 'hint-askback');
  assert.equal(executeStep({ ...base, phase: 'candidate', prompt: 'p', tag: '生成', dispatched: true, candidateId: 'a2' }), 'adopt');
  // 候选还没采用又说了新的一句：先派新的
  assert.equal(executeStep({ ...base, phase: 'ready', prompt: 'p2', tag: '修改', dispatched: false, candidateId: 'a2' }), 'dispatch');
  assert.equal(executeStep({ ...base, browseId: 'a1', candidateId: 'a2' }), 'adopt-browse');
  assert.equal(executeStep({ ...base, phase: 'idle', prompt: 'p', tag: '生成', dispatched: true }), 'hint-dispatched');
  assert.equal(executeStep({ ...base, phase: 'idle' }), 'hint-empty');
});

test('flow：取消键优先级（cancelStep，DESIGN §4.5）', () => {
  const b = { ...initialState(), stage: 4 };
  assert.equal(cancelStep({ ...b, phase: 'listening' }, { lassoHas: true }), 'discard-recording');
  assert.equal(cancelStep({ ...b, phase: 'translating' }, { lassoHas: true }), 'abort');
  assert.equal(cancelStep({ ...b, phase: 'dispatching', candidateId: 'x' }), 'abort');
  assert.equal(cancelStep({ ...b, browseId: 'a1', candidateId: 'a2' }, { lassoHas: true }), 'exit-browse');
  assert.equal(cancelStep({ ...b, candidateId: 'a2', prompt: 'p' }, { lassoHas: true }), 'clear-lasso');
  assert.equal(cancelStep({ ...b, candidateId: 'a2', prompt: 'p' }, { lassoDrawing: true }), 'clear-lasso');
  assert.equal(cancelStep({ ...b, candidateId: 'a2', prompt: 'p' }), 'reject');
  assert.equal(cancelStep({ ...b, prompt: 'p', dispatched: false }), 'clear-prompt');
  assert.equal(cancelStep({ ...b, prompt: 'p', dispatched: true }), 'undo');
  assert.equal(cancelStep({ ...b }), 'undo');
  assert.equal(cancelStep({ ...b, stage: 1 }), 'nothing');
  assert.equal(cancelStep({ ...b, preRun: { running: true } }), 'stop-prerun');
});

test('flow：底图、对比、撤销目标、相位', () => {
  const session = { id: 's', currentId: 'a2', versions: [V1, V2, V3], turns: [] };
  const s = { ...initialState(), session };
  assert.equal(baseVersionId(s), 'a2');
  assert.equal(baseVersionId({ ...s, candidateId: 'a3' }), 'a3');
  assert.equal(baseVersionId({ ...s, browseId: 'a1', candidateId: 'a3' }), 'a1');
  assert.equal(baseVersionId({ ...s, candidateId: 'gone' }), 'a2');
  assert.equal(compareTargetId(s), 'a1');
  assert.equal(compareTargetId({ ...s, candidateId: 'a3' }), 'a2'); // 候选时看当前版
  assert.equal(compareTargetId({ ...s, session: { ...session, currentId: 'a1' } }), null);
  assert.equal(displayedVersionId({ ...s, compare: true }), 'a1');
  assert.equal(displayedVersionId({ ...s, compare: false, candidateId: 'a3' }), 'a3');
  assert.equal(undoTargetId(session), 'a1');
  assert.equal(undoTargetId({ ...session, currentId: 'a1' }), null);
  assert.equal(undoTargetId({ versions: [{ id: 'x' }, { id: 'y', parentId: null }], currentId: 'y' }), 'x');
  assert.equal(versionLabel(session, 'a3'), 'v3');
  assert.equal(restPhase({ prompt: 'p', tag: '生成', dispatched: false }), 'ready');
  assert.equal(restPhase({ prompt: 'p', tag: '生成', dispatched: true, candidateId: 'a3' }), 'candidate');
  assert.equal(restPhase({ prompt: '', tag: '' }), 'idle');
  assert.equal(stepOfError('generate', 'x'), 'make');
  assert.equal(stepOfError('asr', 'x'), 'listen');
  assert.equal(stepOfError(undefined, 'dispatch'), 'dispatch');
  assert.deepEqual(lassoPayload({ x: 0.123456, y: -1, w: 2, h: 0.5 }, 0.0912345), { bbox: { x: 0.1235, y: 0, w: 1, h: 0.5 }, area: 0.0912 });
  assert.equal(lassoPayload(null, 0.1), null);
  assert.equal(fmtSec(670), '0.7 s');
  assert.equal(fmtSec(null), '');
});

// =============================== flow 状态机（假依赖） ===============================
function fakeTimers() {
  let seq = 0; const q = new Map();
  return {
    setTimeout: (fn) => { const id = ++seq; q.set(id, fn); return id; },
    clearTimeout: (id) => q.delete(id),
    setInterval: () => 0, clearInterval: () => {},
    runAll() { const fns = [...q.values()]; q.clear(); fns.forEach((f) => f()); },
  };
}

function fakeLasso() {
  return {
    enabled: false, drawing: false, hasShape: false, cleared: 0, follow: [],
    setEnabled(on) { this.enabled = on; if (!on) this.hasShape = false; },
    clear() { this.hasShape = false; this.cleared++; },
    bbox() { return { x: 0.3, y: 0.3, w: 0.4, h: 0.36 }; },
    area() { return 0.11; },
    markedImage() { return 'data:image/jpeg;base64,MARKED'; },
    maskCanvas() { return { mask: true }; },
    followPointer(on) { this.follow.push(on); },
    begin() { this.drawing = true; }, extend() {}, end() { this.drawing = false; this.hasShape = true; return true; },
  };
}

function makeFlow({ stage = 1, versions = [], currentId = null, turns = [], translate, overrides = {} } = {}) {
  const calls = [];
  let vSeq = 10;
  const session = { id: 's1', currentId, versions: [...versions], turns: [...turns] };
  const api = {
    state: async () => ({ ok: true, app: 'daimao-studio', version: '1.0.0', config: { ...CONFIG, stage }, issues: [], keys: { dashscope: { has: true, source: 'keychain', last4: 'abcd' } }, session }),
    translate: translate || (async (body, h) => { calls.push(['translate', body]); h.onTag('生成'); h.onDelta('以深黑'); h.onDelta('为底'); return { tag: '生成', text: '以深黑为底', ms: 1500, firstMs: 670 }; }),
    generate: async (body) => { calls.push(['generate', body]); const v = { id: 'g' + (++vSeq), parentId: session.currentId, kind: 'generate', url: `/files/g${vSeq}.png`, ms: 2100 }; session.versions.push(v); return { ok: true, version: v }; },
    edit: async (body) => { calls.push(['edit', body]); const v = { id: 'e' + (++vSeq), parentId: body.baseVersionId, kind: 'edit', url: `/files/e${vSeq}.png`, ms: 3900 }; session.versions.push(v); return { ok: true, version: v }; },
    setCurrent: async (id) => { calls.push(['current', id]); session.currentId = id; return { ok: true, session: { ...session, versions: [...session.versions] } }; },
    deliver: async (body) => { calls.push(['deliver', body]); return { ok: true, steps: [], dryRun: true }; },
    asr: async (body) => { calls.push(['asr', body]); return { ok: true, text: '帮我把背景改成五彩斑斓的黑', ms: 661 }; },
    putConfig: async (p) => { calls.push(['config', p]); return { ok: true, config: { ...CONFIG, ...p }, issues: [] }; },
    sampleBase64: async (url) => { calls.push(['sample', url]); return 'UklGRg=='; },
    ...overrides,
  };
  const timers = fakeTimers();
  const lasso = fakeLasso();
  const copied = [];
  const recorder = {
    running: false,
    async start() { this.running = true; return { label: 'MacBook 麦克风', sampleRate: 16000 }; },
    async stop() { this.running = false; return { wavBase64: 'AAAA', durationMs: 1200, sampleRate: 16000 }; },
    async cancel() { this.running = false; },
  };
  const flow = new Flow({
    api, lasso, recorder, timers, ...timers,
    clipboard: { writeText: async (t) => { copied.push(t); } },
    loadImage: async (url) => ({ url, naturalWidth: 1024, naturalHeight: 1024 }),
    composite: async () => 'data:image/jpeg;base64,COMPOSITE',
    now: (() => { let t = 1000; return () => (t += 10); })(),
  });
  return { flow, api, calls, timers, lasso, copied, recorder, session };
}

test('Flow：第 1 档 翻译 → 复制；「派活」只提示不派', async () => {
  const { flow, calls, copied } = makeFlow({ stage: 1 });
  await flow.boot();
  assert.equal(flow.state.stage, 1);
  assert.equal(flow.state.target, null);
  await flow.runUtterance('帮我把背景改成五彩斑斓的黑', { source: 'cue' });
  assert.equal(flow.state.phase, 'ready');
  assert.equal(flow.state.prompt, '以深黑为底');
  assert.equal(flow.state.steps.listen.status, 'skip');
  assert.equal(flow.state.steps.translate.status, 'done');
  assert.equal(flow.state.session.turns.at(-1).tag, '生成');
  assert.equal(calls[0][1].baseVersionId, undefined);
  await flow.execute();
  assert.deepEqual(copied, ['以深黑为底']);
  assert.equal(flow.state.steps.copy.status, 'done');
  assert.ok(!calls.some((c) => c[0] === 'generate'));
  // 派活标签：第一次造物还不会派活
  const f2 = makeFlow({ stage: 1, translate: async (b, h) => { h.onTag('派活'); return { tag: '派活', text: '我的生图软件', target: 'image-api' }; } });
  await f2.flow.boot();
  await f2.flow.runUtterance('把刚才的提示词交给我设置的生图软件');
  assert.match(f2.flow.state.notice.text, /第一次造物还不会派活/);
  assert.ok(!f2.calls.some((c) => c[0] === 'generate'));
});

test('Flow：第 2 档 翻译完自动派活 → 直接采用；「派活」用上一条提示词', async () => {
  const { flow, calls } = makeFlow({ stage: 2 });
  await flow.boot();
  await flow.runUtterance('帮我把背景改成五彩斑斓的黑');
  assert.deepEqual(calls.map((c) => c[0]), ['translate', 'generate', 'current']);
  assert.equal(calls[1][1].prompt, '以深黑为底');
  const st = flow.state;
  assert.equal(st.phase, 'idle');
  assert.equal(st.candidateId, null);
  assert.equal(st.session.currentId, 'g11');
  for (const k of ['translate', 'dispatch', 'make', 'adopt']) assert.equal(st.steps[k].status, 'done', k);
  assert.equal(st.steps.make.ms, 2100);
  assert.match(st.notice.text, /已更新到 v1/);
  // 第二句：派活
  flow.d.api.translate = async (b, h) => { calls.push(['translate', b]); h.onTag('派活'); h.onDelta('我的生图软件'); return { tag: '派活', text: '我的生图软件', target: 'image-api' }; };
  await flow.runUtterance('把刚才的提示词交给我设置的生图软件，生成一张图');
  const gen = calls.filter((c) => c[0] === 'generate');
  assert.equal(gen.length, 2);
  assert.equal(gen[1][1].prompt, '以深黑为底');
  assert.equal(flow.state.plan.reuse.text, '以深黑为底');
  assert.equal(calls.filter((c) => c[0] === 'translate')[1][1].baseVersionId, 'g11');
});

test('Flow：第 3 档 等执行键派活，结果成候选，执行键采用；取消键退回再撤销', async () => {
  const { flow, calls } = makeFlow({ stage: 3, versions: [V1], currentId: 'a1' });
  await flow.boot();
  flow.d.api.translate = async (b, h) => { h.onTag('修改'); return { tag: '修改', text: '整体更高级', ms: 900 }; };
  await flow.runUtterance('再高级一点');
  assert.equal(flow.state.phase, 'ready');
  assert.ok(!calls.some((c) => c[0] === 'edit'));
  await flow.execute();
  const ed = calls.find((c) => c[0] === 'edit');
  assert.equal(ed[1].baseVersionId, 'a1');
  assert.equal(ed[1].instruction, '整体更高级');
  assert.equal(ed[1].markedImage, undefined);
  assert.equal(flow.state.phase, 'candidate');
  assert.equal(flow.state.candidateId, 'e11');
  assert.equal(flow.state.session.currentId, 'a1');
  assert.equal(flow.state.steps.adopt.status, 'active');
  await flow.execute();
  assert.equal(flow.state.session.currentId, 'e11');
  assert.equal(flow.state.candidateId, null);
  assert.equal(flow.state.phase, 'idle');
  // 再来一版，然后退回
  flow.state.dispatched = false;
  await flow.dispatch();
  assert.equal(flow.state.candidateId, 'e12');
  await flow.cancel();
  assert.equal(flow.state.candidateId, null);
  assert.deepEqual(flow.state.rejected, ['e12']);
  // 再取消：撤销到 parent
  await flow.cancel();
  assert.equal(flow.state.session.currentId, 'a1');
});

test('Flow：第 4 档 圈选改图带 markedImage，改完清圈；说话时正在圈 → 提示「圈完再说」', async () => {
  const { flow, calls, lasso } = makeFlow({ stage: 4, versions: [V1], currentId: 'a1' });
  await flow.boot();
  assert.equal(lasso.enabled, true);
  lasso.drawing = true;
  await flow.talkDown();
  assert.equal(flow.state.phase, 'idle');
  assert.equal(flow.state.notice.text, '圈完再说');
  lasso.drawing = false; lasso.hasShape = true;
  flow.d.api.translate = async (b, h) => { calls.push(['translate', b]); h.onTag('修改'); return { tag: '修改', text: '把圈选区域内的手柄放大', ms: 800 }; };
  await flow.runUtterance('把这个放大一点');
  const tb = calls.find((c) => c[0] === 'translate')[1];
  assert.deepEqual(tb.lasso, { bbox: { x: 0.3, y: 0.3, w: 0.4, h: 0.36 }, area: 0.11 });
  await flow.execute();
  const ed = calls.find((c) => c[0] === 'edit')[1];
  assert.equal(ed.markedImage, 'data:image/jpeg;base64,MARKED');
  assert.equal(ed.lasso.area, 0.11);
  assert.equal(lasso.hasShape, false);
  assert.ok(lasso.cleared >= 1);
});

test('Flow：严格圈选开着 → 结果做合成并记在 composites', async () => {
  const { flow, lasso } = makeFlow({ stage: 4, versions: [V1], currentId: 'a1' });
  await flow.boot();
  flow.state.config = { ...flow.state.config, image: { size: '1024*1024', strictLasso: true } };
  lasso.hasShape = true;
  flow.d.api.translate = async (b, h) => { h.onTag('修改'); return { tag: '修改', text: '放大', ms: 1 }; };
  await flow.runUtterance('把这个放大一点');
  await flow.execute();
  assert.equal(flow.state.composites[flow.state.candidateId], 'data:image/jpeg;base64,COMPOSITE');
});

test('Flow：第 5 档 编程 → 投递 Claude Code；第 3 档说 Claude Code → 提示要第 5 档', async () => {
  const prog = async (b, h) => { h.onTag('编程'); return { tag: '编程', text: '写一个批量导出脚本', target: 'claude-code' }; };
  const a = makeFlow({ stage: 5, translate: prog });
  await a.flow.boot();
  await a.flow.runUtterance('让 Claude Code 写个脚本');
  assert.equal(a.flow.state.phase, 'ready');
  await a.flow.execute();
  const d = a.calls.find((c) => c[0] === 'deliver');
  assert.deepEqual(d[1], { toolId: 'claude-code', text: '写一个批量导出脚本' });
  assert.equal(a.flow.state.steps.make.note, '演练：只算了步骤');
  assert.equal(a.flow.state.steps.adopt.status, 'skip');
  assert.equal(a.flow.state.phase, 'idle');
  const b = makeFlow({ stage: 3, translate: prog });
  await b.flow.boot();
  await b.flow.runUtterance('让 Claude Code 写个脚本');
  await b.flow.execute();
  assert.equal(b.flow.state.phase, 'error');
  assert.equal(b.flow.state.error.step, 'dispatch');
  assert.match(b.flow.state.error.message, /第 5 档/);
  assert.ok(!b.calls.some((c) => c[0] === 'deliver'));
});

test('Flow：反问只显示不派；切目标在可用工具间轮换', async () => {
  const { flow, calls } = makeFlow({ stage: 2, translate: async (b, h) => { h.onTag('反问'); return { tag: '反问', text: '请问您说的「这里」具体是哪里？' }; } });
  await flow.boot();
  await flow.runUtterance('就这里啊');
  assert.equal(flow.state.tag, '反问');
  assert.equal(flow.state.steps.dispatch.status, 'skip');
  assert.ok(!calls.some((c) => c[0] === 'generate'));
  await flow.execute();
  assert.match(flow.state.notice.text, /圈出来/);
  const f5 = makeFlow({ stage: 5 });
  await f5.flow.boot();
  assert.equal(f5.flow.state.target, 'image-api');
  f5.flow.cycleTarget();
  assert.equal(f5.flow.state.target, 'claude-code');
  f5.flow.cycleTarget(); f5.flow.cycleTarget();
  assert.equal(f5.flow.state.target, 'image-api');
});

test('Flow：生图失败落到「做」节点 + 3 秒后回 ready；执行键可重试', async () => {
  const { flow, timers, calls } = makeFlow({ stage: 3, overrides: {
    generate: async () => { throw new ApiError('被限流了，等几秒再试', { kind: 'rate', step: 'generate' }); },
  } });
  await flow.boot();
  await flow.runUtterance('来一张发布会主视觉');
  await flow.execute();
  assert.equal(flow.state.phase, 'error');
  assert.equal(flow.state.error.step, 'make');
  assert.equal(flow.state.steps.make.status, 'error');
  assert.match(flow.state.steps.make.note, /限流/);
  timers.runAll();
  assert.equal(flow.state.phase, 'ready');
  flow.d.api.generate = async (b) => { calls.push(['generate', b]); return { version: { id: 'ok1', url: '/files/ok1.png', ms: 1 } }; };
  await flow.execute();
  assert.equal(flow.state.candidateId, 'ok1');
});

test('Flow：本机服务连不上 → online=false，错误写「本机服务没开」', async () => {
  const { flow } = makeFlow({ stage: 2, overrides: { translate: async () => { throw new ApiError(OFFLINE_MESSAGE, { kind: 'offline' }); } } });
  await flow.boot();
  await flow.runUtterance('随便一句');
  assert.equal(flow.state.online, false);
  assert.equal(flow.state.error.step, 'translate');
  assert.match(flow.state.error.message, /本机服务没开/);
  const off = makeFlow({ overrides: { state: async () => { throw new ApiError(OFFLINE_MESSAGE, { kind: 'offline' }); } } });
  await off.flow.boot();
  assert.equal(off.flow.state.boot, 'offline');
});

test('Flow：按住说话 → 识别 → 翻译；太短不发识别；取消丢弃录音', async () => {
  const { flow, calls, recorder } = makeFlow({ stage: 1 });
  await flow.boot();
  await flow.talkDown();
  assert.equal(flow.state.phase, 'listening');
  assert.equal(flow.state.mic.ok, true);
  await flow.talkUp();
  assert.deepEqual(calls.slice(0, 2).map((c) => c[0]), ['asr', 'translate']);
  assert.equal(calls[0][1].wavBase64, 'AAAA');
  assert.equal(flow.state.utterance, '帮我把背景改成五彩斑斓的黑');
  assert.equal(flow.state.steps.listen.ms, 661);
  assert.equal(flow.state.phase, 'ready');
  recorder.stop = async () => null;
  await flow.talkDown();
  await flow.talkUp();
  assert.match(flow.state.notice.text, /太短/);
  assert.equal(calls.filter((c) => c[0] === 'asr').length, 1);
  await flow.talkDown();
  await flow.cancel();
  assert.equal(recorder.running, false);
  assert.match(flow.state.notice.text, /丢掉/);
});

test('Flow：取消正在翻译的请求会真的中止', async () => {
  let aborted = false;
  const { flow } = makeFlow({ stage: 3, translate: (b, h) => new Promise((_, rej) => h.signal.addEventListener('abort', () => { aborted = true; rej(new ApiError('已取消', { kind: 'abort' })); })) });
  await flow.boot();
  const p = flow.runUtterance('一句很长的话');
  assert.equal(flow.state.phase, 'translating');
  await flow.cancel();
  await p;
  assert.equal(aborted, true);
  assert.equal(flow.state.phase, 'idle');
  assert.equal(flow.state.steps.translate.status, 'skip');
});

test('Flow：切档位会存配置并换掉不可用的目标', async () => {
  const { flow, calls } = makeFlow({ stage: 5 });
  await flow.boot();
  flow.selectTarget('cursor');
  assert.equal(flow.state.target, 'cursor');
  await flow.setStage(3);
  assert.equal(flow.state.stage, 3);
  assert.equal(flow.state.target, 'image-api');
  assert.deepEqual(calls.at(-1), ['config', { stage: 3 }]);
});

test('Flow：预跑整条链路（示例语音 → 识别 → 翻译 → 派活 → 自动采用）', async () => {
  const tags = ['生成', '派活', '修改', '修改'];
  let i = 0;
  const { flow, calls, lasso } = makeFlow({ stage: 4, translate: async (b, h) => { const t = tags[i++]; h.onTag(t); return { tag: t, text: t === '派活' ? '我的生图软件' : '提示词' + i, ms: 1000, firstMs: 500, target: t === '派活' ? 'image-api' : undefined }; } });
  await flow.boot();
  await flow.runAllSamples();
  const r = flow.state.preRun.results;
  assert.equal(r.length, 4);
  assert.ok(r.every((x) => x.ok), JSON.stringify(r));
  assert.equal(r[0].asrMs, 661);
  assert.equal(r[0].makeMs, 2100);
  assert.equal(r[2].note, '自动圈了画面中央');
  assert.equal(calls.filter((c) => c[0] === 'sample').length, 4);
  assert.ok(calls.filter((c) => c[0] === 'sample').every((c) => c[1].startsWith('/samples/')));
  assert.equal(calls.filter((c) => c[0] === 'current').length, 4); // 预跑不停下来等确认
  assert.equal(flow.state.candidateId, null);
  assert.ok(lasso.cleared >= 1);
  assert.ok(r.every((x) => x.tagMatch), '标签都和期望一致');
});

test('Flow：预跑标签和期望不一样只提醒、不算失败', async () => {
  // 第一句正常「生成」，后面全被判成「派活」：第 3、4 句期望「修改」，对不上
  let n = 0;
  const { flow } = makeFlow({ stage: 4, translate: async (b, h) => { const t = n++ === 0 ? '生成' : '派活'; h.onTag(t); return t === '派活' ? { tag: t, text: '我的生图软件', ms: 900, firstMs: 400, target: 'image-api' } : { tag: t, text: '提示词', ms: 900, firstMs: 400 }; } });
  await flow.boot();
  await flow.runAllSamples();
  const r = flow.state.preRun.results;
  assert.equal(r.length, 4, JSON.stringify(r));
  assert.ok(r.every((x) => x.ok));
  assert.deepEqual(r.map((x) => x.tagMatch), [true, true, false, false]);
  assert.match(flow.state.notice.text, /标签和预期不一样/);
  assert.equal(flow.state.notice.tone, 'warn');
});
