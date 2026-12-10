// 服务路由：起一个随机端口的真 HTTP 服务，上游百炼全部用假 fetch；钥匙串用内存模式。
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { mkdtemp, mkdir, readFile, writeFile, rm, stat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { createApp, APP_NAME } from '../server/app.mjs';
import { createKeyStore } from '../server/secrets.mjs';
import { pcm16ToWav } from '../server/wav.mjs';

const SECRET = 'sk-testSECRETvalue000000wxyz';
const SECRET_BODY = 'SECRETvalue000000';

function fakePng(width, height) {
  const buf = Buffer.alloc(40);
  Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]).copy(buf, 0);
  buf.writeUInt32BE(13, 8);
  buf.write('IHDR', 12, 'ascii');
  buf.writeUInt32BE(width, 16);
  buf.writeUInt32BE(height, 20);
  return buf;
}
const PNG_OUT = fakePng(1024, 1024);
const PNG_EDIT = fakePng(1024, 1024);
PNG_EDIT[39] = 7; // 和生图结果区分开

// ---------- 假的百炼 ----------
const upstream = {
  calls: [],
  chatChunks: null, // 每次翻译回的 delta 列表
  hang: false, // 翻译挂起直到被中止
  lastSignal: null,
  imageStatus: 200,
};
function sse(chunks) {
  const enc = new TextEncoder();
  return new Response(new ReadableStream({
    start(ctrl) {
      for (const c of chunks) ctrl.enqueue(enc.encode(`data: ${JSON.stringify({ choices: [{ delta: { content: c } }] })}\n\n`));
      ctrl.enqueue(enc.encode('data: [DONE]\n\n'));
      ctrl.close();
    },
  }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
}
const json = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json' } });

async function fakeFetch(url, init = {}) {
  const body = init.body ? JSON.parse(init.body) : null;
  upstream.calls.push({ url: String(url), body, auth: init.headers?.Authorization });
  const u = String(url);
  if (u.endsWith('/compatible-mode/v1/models')) {
    if (init.headers?.Authorization !== `Bearer ${SECRET}`) return json({ code: 'InvalidApiKey', message: 'Invalid API-key provided.' }, 401);
    return json({ data: [{ id: 'qwen3.8-flash' }, { id: 'qwen-image-2.0' }, { id: 'qwen3-asr-flash' }] });
  }
  if (u.endsWith('/compatible-mode/v1/chat/completions')) {
    if (upstream.hang) {
      upstream.lastSignal = init.signal;
      return new Promise((_, reject) => {
        init.signal.addEventListener('abort', () => reject(Object.assign(new Error('aborted'), { name: 'AbortError' })));
      });
    }
    return sse(upstream.chatChunks || ['[生成]\n', '黑色背景上漂浮着彩色光斑']);
  }
  if (u.endsWith('/multimodal-generation/generation')) {
    const content = body.input.messages.at(-1).content;
    if (content[0].audio) return json({ output: { choices: [{ message: { content: [{ text: '帮我把背景改成五彩斑斓的黑。' }] } }] } });
    if (upstream.imageStatus !== 200) return json({ code: 'DataInspectionFailed', message: 'inappropriate' }, upstream.imageStatus);
    const isEdit = content.some((c) => c.image);
    return json({ request_id: 'r1', output: { choices: [{ message: { content: [{ image: `https://oss.test/${isEdit ? 'edit' : 'gen'}.png?Expires=1` }] } }] } });
  }
  if (u.startsWith('https://oss.test/')) {
    return new Response(u.includes('edit') ? PNG_EDIT : PNG_OUT, { status: 200, headers: { 'Content-Type': 'image/png' } });
  }
  throw new TypeError(`fetch failed: unexpected ${u}`);
}

// ---------- 起服务 ----------
let server;
let port;
let app;
let dataDir;
let home;
const delivered = [];

before(async () => {
  dataDir = await mkdtemp(path.join(tmpdir(), 'daimao-app-'));
  home = await mkdtemp(path.join(tmpdir(), 'daimao-apphome-'));
  await mkdir(path.join(home, '.config', 'bailian'), { recursive: true });
  await writeFile(path.join(home, '.config', 'bailian', 'dashscope.env'), `export DASHSCOPE_API_KEY="${SECRET}"\n`);
  app = await createApp({
    dataDir,
    deps: {
      fetch: fakeFetch,
      env: {},
      home,
      keyStore: createKeyStore({ env: {}, mode: 'memory' }),
      dryRun: true,
      deliver: async (tool, text, opts) => { delivered.push({ tool: tool.id, text, opts }); return { ok: true, dryRun: opts.dryRun, steps: ['（演练）粘贴'] }; },
    },
  });
  server = http.createServer(app.handler);
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  port = server.address().port;
});

after(async () => {
  await app.close();
  server.closeAllConnections?.();
  await new Promise((r) => server.close(r));
  await rm(dataDir, { recursive: true, force: true });
  await rm(home, { recursive: true, force: true });
});

const base = () => `http://127.0.0.1:${port}`;
async function api(method, p, body, headers = {}) {
  const res = await fetch(base() + p, {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json', ...headers } : headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  let data = null;
  try { data = JSON.parse(text); } catch { data = text; }
  return { status: res.status, data, text, headers: res.headers };
}

// 原始 http 请求：可以随便写 Host / Origin
function raw({ method = 'GET', path: p = '/api/state', headers = {}, body }) {
  return new Promise((resolve, reject) => {
    const req = http.request({ host: '127.0.0.1', port, method, path: p, headers, setHost: !('Host' in headers) }, (res) => {
      const chunks = [];
      res.on('data', (c) => chunks.push(c));
      res.on('end', () => resolve({ status: res.statusCode, text: Buffer.concat(chunks).toString('utf8') }));
    });
    req.on('error', reject);
    if (body) req.end(body); else req.end();
  });
}

// 读 SSE 全部事件
async function translate(body, { signal } = {}) {
  const res = await fetch(`${base()}/api/translate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal });
  if (!res.headers.get('content-type')?.includes('text/event-stream')) return { status: res.status, json: await res.json(), events: [] };
  const text = await res.text();
  const events = text.split('\n\n').filter((b) => b.trim() && !b.startsWith(':')).map((b) => {
    const ev = /^event: (.*)$/m.exec(b)?.[1];
    const data = JSON.parse(/^data: (.*)$/m.exec(b)?.[1] || 'null');
    return [ev, data];
  });
  return { status: res.status, events };
}

// ---------- 测试（按顺序跑，共享同一个服务和数据目录） ----------

test('GET /api/state：基本信息，没有密钥', async () => {
  const r = await api('GET', '/api/state');
  assert.equal(r.status, 200);
  assert.equal(r.data.ok, true);
  assert.equal(r.data.app, APP_NAME);
  assert.equal(r.data.version, '1.0.0');
  assert.equal(r.data.config.stage, 1);
  assert.deepEqual(r.data.keys.dashscope, { has: false, source: 'missing', last4: '' });
  assert.equal(r.data.session.versions.length, 0);
  assert.equal(r.data.dataDir, dataDir);
  assert.equal(r.headers.get('cache-control'), 'no-store');
  // 数据目录权限
  assert.equal((await stat(dataDir)).mode & 0o777, 0o700);
  assert.equal((await stat(path.join(dataDir, 'config.json'))).mode & 0o777, 0o600);
});

test('没有密钥时：翻译 / 生图返回 nokey 错误（JSON，不开 SSE）', async () => {
  const t = await translate({ utterance: '你好', stage: 1 });
  assert.equal(t.status, 401);
  assert.equal(t.json.ok, false);
  assert.equal(t.json.error.kind, 'nokey');
  assert.match(t.json.error.message, /密钥/);
  const g = await api('POST', '/api/generate', { prompt: 'x' });
  assert.equal(g.data.error.kind, 'nokey');
  const c = await api('POST', '/api/check', {});
  assert.equal(c.data.ok, false);
  assert.equal(c.data.results.key.ok, false);
});

test('Host / Origin 校验', async () => {
  const evilHost = await raw({ headers: { Host: `evil.example:${port}` } });
  assert.equal(evilHost.status, 403);
  assert.match(JSON.parse(evilHost.text).error.message, /本机/);
  const okLocalhost = await raw({ headers: { Host: `localhost:${port}` } });
  assert.equal(okLocalhost.status, 200);
  const wrongPort = await raw({ headers: { Host: `127.0.0.1:1` } });
  assert.equal(wrongPort.status, 403);
  const crossPost = await raw({ method: 'POST', path: '/api/session/new', headers: { Host: `127.0.0.1:${port}`, Origin: 'http://evil.example', 'Content-Type': 'application/json' }, body: '{}' });
  assert.equal(crossPost.status, 403);
  const nullOrigin = await raw({ method: 'POST', path: '/api/deliver', headers: { Host: `127.0.0.1:${port}`, Origin: 'null', 'Content-Type': 'application/json' }, body: '{"toolId":"frontmost","text":"x"}' });
  assert.equal(nullOrigin.status, 403);
  const sameOrigin = await raw({ method: 'POST', path: '/api/session/new', headers: { Host: `127.0.0.1:${port}`, Origin: `http://127.0.0.1:${port}`, 'Content-Type': 'application/json' }, body: '{}' });
  assert.equal(sameOrigin.status, 200);
  // GET 带别的 Origin 不拦（浏览器读不到跨源响应）；静态文件也要校验 Host
  const evilStatic = await raw({ path: '/', headers: { Host: 'evil.example' } });
  assert.equal(evilStatic.status, 403);
});

test('来源扫描：只给 last4，不给值；从来源导入', async () => {
  const s = await api('GET', '/api/keys/sources');
  assert.equal(s.data.ok, true);
  assert.equal(s.text.includes(SECRET_BODY), false);
  const src = s.data.sources.find((x) => x.id.startsWith('file:'));
  assert.equal(src.path, '~/.config/bailian/dashscope.env');
  assert.equal(src.last4, 'wxyz');
  const bad = await api('POST', '/api/keys/import', { sourceId: 'file:/etc/hosts' });
  assert.equal(bad.status, 404);
  const r = await api('POST', '/api/keys/import', { sourceId: src.id });
  assert.equal(r.data.ok, true);
  assert.equal(r.data.check.ok, true);
  assert.deepEqual(r.data.keys.dashscope, { has: true, source: 'memory', last4: 'wxyz' });
  assert.equal(r.text.includes(SECRET_BODY), false);
});

test('POST /api/keys：错密钥试连失败但给出原因；粘贴 .env 文本导入', async () => {
  const wrong = await api('POST', '/api/keys', { key: 'sk-wrongwrongwrong0000' });
  assert.equal(wrong.data.ok, true);
  assert.equal(wrong.data.check.ok, false);
  assert.equal(wrong.data.check.error.kind, 'auth');
  const empty = await api('POST', '/api/keys', { key: '  ' });
  assert.equal(empty.status, 400);
  const noKeyText = await api('POST', '/api/keys/import', { text: 'OTHER=1' });
  assert.equal(noKeyText.status, 400);
  const pasted = await api('POST', '/api/keys/import', { text: `# 百炼\nexport DASHSCOPE_API_KEY='${SECRET}'\n` });
  assert.equal(pasted.data.check.ok, true);
  assert.equal(pasted.text.includes(SECRET_BODY), false);
});

test('密钥不出现在任何响应和日志里', async () => {
  for (const p of ['/api/state', '/api/keys/sources', '/api/log?after=0', '/api/sessions']) {
    const r = await api('GET', p);
    assert.equal(r.text.includes(SECRET_BODY), false, `${p} 泄露了密钥`);
  }
  const logs = await api('GET', '/api/log?after=0');
  assert.ok(logs.data.entries.length > 0);
  assert.ok(logs.data.entries.every((e) => Number.isInteger(e.seq) && e.ts && e.level && typeof e.text === 'string'));
  const lastSeq = logs.data.entries.at(-1).seq;
  const after = await api('GET', `/api/log?after=${lastSeq}`);
  assert.deepEqual(after.data.entries, []);
  await app.logger.flush();
  const day = new Date();
  const p2 = (n) => String(n).padStart(2, '0');
  const logFile = path.join(dataDir, 'logs', `${day.getFullYear()}-${p2(day.getMonth() + 1)}-${p2(day.getDate())}.log`);
  const disk = await readFile(logFile, 'utf8');
  assert.ok(disk.length > 0);
  assert.equal(disk.includes(SECRET_BODY), false);
});

test('POST /api/check：逐项结果', async () => {
  const r = await api('POST', '/api/check', {});
  assert.equal(r.data.ok, true);
  const res = r.data.results;
  for (const k of ['key', 'models', 'translate', 'image', 'edit', 'asr']) {
    assert.equal(typeof res[k].ok, 'boolean', k);
    assert.ok('ms' in res[k] && 'model' in res[k] && 'detail' in res[k], k);
  }
  assert.equal(res.key.ok, true);
  assert.match(res.key.detail, /wxyz/);
  assert.equal(res.translate.ok, true);
  assert.equal(res.image.ok, true);
  assert.equal(res.asr.ok, true);
  const chat = upstream.calls.filter((c) => c.url.endsWith('/chat/completions')).at(-1);
  assert.equal(chat.body.max_tokens, 16);
});

test('GET /api/models：分组', async () => {
  const r = await api('GET', '/api/models');
  assert.deepEqual(r.data.image, ['qwen-image-2.0']);
  assert.deepEqual(r.data.asr, ['qwen3-asr-flash']);
  assert.deepEqual(r.data.chat, ['qwen3.8-flash']);
});

test('POST /api/asr：WAV 和 PCM 两种输入', async () => {
  const wav = Buffer.from(pcm16ToWav(new Uint8Array(16000), { sampleRate: 16000 }));
  const r = await api('POST', '/api/asr', { wavBase64: wav.toString('base64') });
  assert.equal(r.data.ok, true);
  assert.equal(r.data.text, '帮我把背景改成五彩斑斓的黑。');
  assert.equal(r.data.audioMs, 500);
  assert.equal(r.data.model, 'qwen3-asr-flash');
  const pcm = await api('POST', '/api/asr', { pcmBase64: Buffer.alloc(32000).toString('base64'), sampleRate: 16000 });
  assert.equal(pcm.data.audioMs, 1000);
  const bad = await api('POST', '/api/asr', {});
  assert.equal(bad.status, 400);
  assert.equal(bad.data.error.kind, 'audio');
  const call = upstream.calls.filter((c) => c.url.endsWith('/generation')).at(-1);
  assert.equal(call.body.parameters.asr_options.language, 'zh');
  assert.match(call.body.input.messages[0].content[0].text, /AI品胜手柄/);
});

let v1;
let v2;

test('POST /api/translate：SSE 事件顺序 tag → delta… → done，并记进会话', async () => {
  upstream.chatChunks = ['[生', '成]\n黑色', '背景上漂浮着', '彩色光斑'];
  const r = await translate({ utterance: '帮我把背景改成五彩斑斓的黑', stage: 1 });
  assert.equal(r.status, 200);
  const names = r.events.map((e) => e[0]);
  assert.equal(names[0], 'tag');
  assert.equal(names.at(-1), 'done');
  assert.ok(names.slice(1, -1).every((n) => n === 'delta'));
  assert.deepEqual(r.events[0][1], { tag: '生成' });
  const text = r.events.filter((e) => e[0] === 'delta').map((e) => e[1].text).join('');
  assert.equal(text, '黑色背景上漂浮着彩色光斑');
  const done = r.events.at(-1)[1];
  assert.equal(done.tag, '生成');
  assert.equal(done.text, '黑色背景上漂浮着彩色光斑');
  assert.equal(done.model, 'qwen3.8-flash');
  assert.ok(Number.isFinite(done.ms) && Number.isFinite(done.firstMs));
  assert.equal('target' in done, false);
  const state = await api('GET', '/api/state');
  assert.equal(state.data.session.turns.at(-1).utterance, '帮我把背景改成五彩斑斓的黑');
  assert.equal(state.data.session.turns.at(-1).tag, '生成');
  // 空话 → 400
  const empty = await translate({ utterance: '   ' });
  assert.equal(empty.status, 400);
});

test('POST /api/translate：派活带 target；上游审核错误走 error 事件', async () => {
  upstream.chatChunks = ['【派活】', '\n默认生图工具'];
  const r = await translate({ utterance: '把刚才的提示词交给我设置的生图软件，生成一张图', stage: 2 });
  const done = r.events.at(-1)[1];
  assert.equal(done.tag, '派活');
  assert.equal(done.target, 'image-api');
  upstream.chatChunks = ['[编程]\n写一个批量导出脚本'];
  const code = await translate({ utterance: '让 Claude Code 写个脚本，把这些版本图批量导出成 1080p', stage: 5 });
  assert.equal(code.events.at(-1)[1].target, 'claude-code');
  upstream.chatChunks = null;
});

test('POST /api/translate：助手来源不带会话上下文、不记进会话，固定按第 5 档', async () => {
  const before = (await api('GET', '/api/state')).data.session.turns.length;
  upstream.calls.length = 0;
  upstream.chatChunks = ['[编程]\n把这段函数抽出来'];
  const r = await translate({ utterance: '让 Cursor 把这段抽成函数', stage: 1, source: 'helper', lasso: { bbox: { x: 0, y: 0, w: 1, h: 1 }, area: 1 } });
  const done = r.events.at(-1)[1];
  assert.equal(done.tag, '编程');
  assert.equal(done.target, 'cursor');
  assert.equal(done.targetSaid, true);
  const sent = upstream.calls.find((c) => c.url.endsWith('/chat/completions'));
  const user = sent.body.messages.at(-1).content;
  assert.match(user, /第 5 档/);
  assert.doesNotMatch(user, /【作品文件】/);
  const after = (await api('GET', '/api/state')).data.session.turns.length;
  assert.equal(after, before);
  upstream.chatChunks = null;
});

test('POST /api/translate：客户端断开 → 中止上游请求', async () => {
  upstream.hang = true;
  upstream.lastSignal = null;
  const ctrl = new AbortController();
  const p = translate({ utterance: '低调地炸一下' }, { signal: ctrl.signal }).catch((e) => e);
  for (let i = 0; i < 100 && !upstream.lastSignal; i += 1) await new Promise((r) => setTimeout(r, 10));
  assert.ok(upstream.lastSignal, '上游应该收到了请求');
  assert.equal(upstream.lastSignal.aborted, false);
  ctrl.abort();
  await p;
  for (let i = 0; i < 100 && !upstream.lastSignal.aborted; i += 1) await new Promise((r) => setTimeout(r, 10));
  assert.equal(upstream.lastSignal.aborted, true);
  upstream.hang = false;
});

test('POST /api/generate：版本落盘、读宽高、不改 currentId', async () => {
  const r = await api('POST', '/api/generate', { prompt: '黑色背景上漂浮着彩色光斑', utterance: '五彩斑斓的黑', tag: '生成' });
  assert.equal(r.status, 200);
  v1 = r.data.version;
  assert.equal(v1.kind, 'generate');
  assert.equal(v1.width, 1024);
  assert.equal(v1.height, 1024);
  assert.equal(v1.parentId, null);
  assert.equal(v1.model, 'qwen-image-2.0');
  assert.equal(v1.url, `/files/${v1.id}.png`);
  const call = upstream.calls.filter((c) => c.url.endsWith('/generation')).at(-1);
  assert.deepEqual(call.body.parameters, { n: 1, size: '1024*1024', watermark: false, prompt_extend: false });
  assert.deepEqual(call.body.input.messages[0].content, [{ text: '黑色背景上漂浮着彩色光斑' }]);
  const state = await api('GET', '/api/state');
  assert.equal(state.data.session.currentId, null);
  assert.equal(state.data.session.versions.length, 1);
  // 图片能取回来，带长缓存
  const img = await fetch(base() + v1.url);
  assert.equal(img.status, 200);
  assert.equal(img.headers.get('content-type'), 'image/png');
  assert.match(img.headers.get('cache-control'), /immutable/);
  assert.deepEqual(Buffer.from(await img.arrayBuffer()), PNG_OUT);
});

test('POST /api/session/current：采用', async () => {
  const r = await api('POST', '/api/session/current', { versionId: v1.id });
  assert.equal(r.data.session.currentId, v1.id);
  const missing = await api('POST', '/api/session/current', { versionId: 'v-nope-0000' });
  assert.equal(missing.status, 404);
});

test('POST /api/edit：无圈选用原图；带标记图用标记图；指令按规则拼', async () => {
  const r = await api('POST', '/api/edit', { baseVersionId: v1.id, instruction: '整体再高级一点', utterance: '我再简单补充两句' });
  assert.equal(r.status, 200);
  v2 = r.data.version;
  assert.equal(v2.kind, 'edit');
  assert.equal(v2.parentId, v1.id);
  assert.equal(v2.prompt, '整体再高级一点');
  const call = upstream.calls.filter((c) => c.url.endsWith('/generation')).at(-1);
  const [imgPart, textPart] = call.body.input.messages[0].content;
  assert.equal(imgPart.image, `data:image/png;base64,${PNG_OUT.toString('base64')}`);
  assert.equal(textPart.text, '整体再高级一点。没提到的部分保持原样。');
  assert.deepEqual(call.body.parameters, { n: 1, watermark: false, prompt_extend: false });

  const marked = `data:image/png;base64,${fakePng(1024, 1024).toString('base64')}`;
  const lasso = { bbox: { x: 0.4, y: 0.4, w: 0.2, h: 0.2 }, area: 0.03 };
  const r2 = await api('POST', '/api/edit', { baseVersionId: v2.id, instruction: '把圈选区域内的东西放大一点', markedImage: marked, lasso });
  const call2 = upstream.calls.filter((c) => c.url.endsWith('/generation')).at(-1);
  assert.equal(call2.body.input.messages[0].content[0].image, marked);
  assert.match(call2.body.input.messages[0].content[1].text, /^图中红色线圈出的区域就是要修改的位置。把圈选区域内的东西放大一点。只改动红圈内的对象/);
  assert.deepEqual(r2.data.version.lasso, lasso);

  const missing = await api('POST', '/api/edit', { baseVersionId: 'v-nope-0000', instruction: 'x' });
  assert.equal(missing.status, 404);
  const badMark = await api('POST', '/api/edit', { baseVersionId: v1.id, instruction: 'x', markedImage: 'data:text/plain,hi' });
  assert.equal(badMark.status, 400);
});

test('上游审核拦截 → 422 moderation，中文提示', async () => {
  upstream.imageStatus = 400;
  const r = await api('POST', '/api/generate', { prompt: '不该画的东西' });
  assert.equal(r.status, 422);
  assert.equal(r.data.ok, false);
  assert.equal(r.data.error.kind, 'moderation');
  assert.equal(r.data.error.message, '内容被安全审核拦下，换个说法试试');
  upstream.imageStatus = 200;
});

test('撤销：current 指回 parent，再撤到没有作品', async () => {
  await api('POST', '/api/session/current', { versionId: v2.id });
  const undo = await api('POST', '/api/session/current', { versionId: v2.parentId });
  assert.equal(undo.data.session.currentId, v1.id);
  const none = await api('POST', '/api/session/current', { versionId: null });
  assert.equal(none.data.session.currentId, null);
});

test('POST /api/import-image：存成一版并设为当前', async () => {
  const dataUrl = `data:image/png;base64,${fakePng(640, 480).toString('base64')}`;
  const r = await api('POST', '/api/import-image', { dataUrl, name: '草图.png' });
  assert.equal(r.data.ok, true);
  assert.equal(r.data.version.kind, 'import');
  assert.equal(r.data.version.width, 640);
  assert.equal(r.data.session.currentId, r.data.version.id);
  const bad = await api('POST', '/api/import-image', { dataUrl: 'data:image/png;base64,AAAA' });
  assert.equal(bad.status, 400);
});

test('会话：新建、列表、打开', async () => {
  const before = (await api('GET', '/api/state')).data.session.id;
  const created = await api('POST', '/api/session/new', {});
  assert.notEqual(created.data.session.id, before);
  assert.equal(created.data.session.versions.length, 0);
  const list = await api('GET', '/api/sessions');
  assert.ok(list.data.sessions.some((s) => s.id === before && s.versions === 4));
  const opened = await api('POST', '/api/session/open', { id: before });
  assert.equal(opened.data.session.id, before);
  assert.equal(opened.data.session.versions.length, 4);
  const missing = await api('POST', '/api/session/open', { id: 's-nope' });
  assert.equal(missing.status, 404);
});

test('PUT /api/config：部分更新、坏值报 issues、写盘', async () => {
  const r = await api('PUT', '/api/config', { stage: 4, image: { size: '999*1' }, ui: { recordingMode: true } });
  assert.equal(r.data.ok, true);
  assert.equal(r.data.config.stage, 4);
  assert.equal(r.data.config.image.size, '1024*1024');
  assert.equal(r.data.config.ui.recordingMode, true);
  assert.equal(r.data.config.ui.showCues, true);
  assert.ok(r.data.issues.some((i) => i.path === 'image.size'));
  const disk = JSON.parse(await readFile(path.join(dataDir, 'config.json'), 'utf8'));
  assert.equal(disk.stage, 4);
  const badJson = await raw({ method: 'PUT', path: '/api/config', headers: { 'Content-Type': 'application/json' }, body: '{坏' });
  assert.equal(badJson.status, 400);
});

test('POST /api/deliver：演练模式；生图工具不能投递；找不到工具', async () => {
  const r = await api('POST', '/api/deliver', { toolId: 'claude-code', text: '写个脚本', send: 'none' });
  assert.equal(r.data.ok, true);
  assert.equal(r.data.dryRun, true);
  assert.deepEqual(r.data.steps, ['（演练）粘贴']);
  assert.equal(delivered.at(-1).tool, 'claude-code');
  assert.equal(delivered.at(-1).opts.send, 'none');
  assert.equal(delivered.at(-1).opts.dryRun, true);
  const img = await api('POST', '/api/deliver', { toolId: 'image-api', text: 'x' });
  assert.equal(img.status, 400);
  const missing = await api('POST', '/api/deliver', { toolId: 'nope', text: 'x' });
  assert.equal(missing.status, 404);
});

test('静态文件、示例语音、越界路径、未知接口', async () => {
  const sample = await fetch(`${base()}/samples/${encodeURIComponent('01-五彩斑斓的黑.wav')}`);
  assert.equal(sample.status, 200);
  assert.equal(sample.headers.get('content-type'), 'audio/wav');
  assert.equal(Buffer.from(await sample.arrayBuffer()).toString('ascii', 0, 4), 'RIFF');
  const list = await api('GET', '/api/samples');
  assert.ok(list.data.samples.some((s) => s.name === '01-五彩斑斓的黑'));
  for (const p of ['/files/..%2Fconfig.json', '/samples/..%2F..%2Fpackage.json', '/%2e%2e/%2e%2e/etc/passwd', '/..%2f..%2fpackage.json']) {
    const r = await raw({ path: p });
    assert.equal(r.status, 404, p);
    assert.equal(r.text.includes('daimao-studio'), false, p);
  }
  const unknown = await api('GET', '/api/nope');
  assert.equal(unknown.status, 404);
  assert.equal(unknown.data.error.kind, 'notfound');
  const wrongMethod = await api('DELETE', '/api/state');
  assert.equal(wrongMethod.status, 405);
  const post = await raw({ method: 'POST', path: '/index.html', headers: { 'Content-Type': 'text/plain' }, body: 'x' });
  assert.equal(post.status, 405);
});

test('DELETE /api/keys', async () => {
  const r = await api('DELETE', '/api/keys');
  assert.deepEqual(r.data.keys.dashscope, { has: false, source: 'missing', last4: '' });
});
