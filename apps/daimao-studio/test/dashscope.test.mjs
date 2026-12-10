// 百炼接口封装：错误映射、流式对话、生图、下载、识别、模型列表缓存（全部 mock fetch）
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  mapHttpError, chatStream, multimodalGenerate, downloadImage, transcribe, listModels, createModelCache, groupModels,
  buildAsrBody, extractImageUrl,
} from '../server/providers/dashscope.mjs';
import { parseSSE } from '../server/providers/sse.mjs';
import { pcm16ToWav } from '../server/wav.mjs';

const KEY = 'sk-test0000000000abcd';
const json = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json' } });
function stream(chunks, { status = 200 } = {}) {
  const enc = new TextEncoder();
  return new Response(new ReadableStream({
    start(ctrl) { for (const c of chunks) ctrl.enqueue(enc.encode(c)); ctrl.close(); },
  }), { status, headers: { 'Content-Type': 'text/event-stream' } });
}
const sse = (obj) => `data: ${JSON.stringify(obj)}\n\n`;

test('错误映射（DESIGN §3.6）', () => {
  assert.equal(mapHttpError(401, '{"code":"InvalidApiKey","message":"Invalid API-key provided."}').kind, 'auth');
  assert.equal(mapHttpError(401, '').message, '百炼密钥无效或没有这个模型的权限');
  assert.equal(mapHttpError(403, '{"code":"AccessDenied"}').kind, 'auth');
  const rate = mapHttpError(429, '{"code":"Throttling.RateQuota","message":"Requests rate limit exceeded"}');
  assert.equal(rate.kind, 'rate');
  assert.equal(rate.message, '被限流了，等几秒再试');
  const mod = mapHttpError(400, '{"code":"DataInspectionFailed","message":"Input data may contain inappropriate content."}');
  assert.equal(mod.kind, 'moderation');
  assert.equal(mod.message, '内容被安全审核拦下，换个说法试试');
  assert.equal(mapHttpError(400, '{"error":{"code":"data_inspection_failed","message":"x"}}').kind, 'moderation');
  const req = mapHttpError(400, '{"code":"InvalidParameter","message":"size is invalid","request_id":"r1"}');
  assert.equal(req.kind, 'request');
  assert.match(req.message, /InvalidParameter/);
  assert.equal(req.requestId, 'r1');
  assert.equal(mapHttpError(500, 'oops').kind, 'server');
  assert.equal(mapHttpError(503, '').kind, 'server');
  assert.equal(mapHttpError(404, '{"code":"ModelNotFound"}').kind, 'request');
  // detail 里出现密钥也要打码
  assert.equal(mapHttpError(400, `bad ${KEY}`).detail.includes(KEY), false);
});

test('parseSSE：CRLF、跨块切开、多行 data、注释、末尾没空行', async () => {
  async function* gen() {
    yield ': ping\r\n\r\n';
    yield 'event: tag\r\ndata: {"tag":"生';
    yield '成"}\r';
    yield '\n\r\ndata: a\ndata: b\n\n';
    yield 'data: tail';
  }
  const out = [];
  for await (const e of parseSSE(gen())) out.push(e);
  assert.deepEqual(out.map((e) => [e.event, e.data]), [['tag', '{"tag":"生成"}'], ['message', 'a\nb'], ['message', 'tail']]);
});

test('parseSSE：UTF-8 多字节字符被切在两块之间', async () => {
  const bytes = new TextEncoder().encode('data: 五彩斑斓的黑\n\n');
  async function* gen() { yield bytes.slice(0, 8); yield bytes.slice(8); }
  const out = [];
  for await (const e of parseSSE(gen())) out.push(e.data);
  assert.deepEqual(out, ['五彩斑斓的黑']);
});

test('chatStream：逐字回调、忽略思考内容、首字时间', async () => {
  let t = 1000;
  const now = () => t;
  const fetchImpl = async (url, init) => {
    const body = JSON.parse(init.body);
    assert.equal(body.enable_thinking, false);
    assert.equal(body.stream, true);
    t += 600;
    return stream([
      sse({ choices: [{ delta: { reasoning_content: '思考' } }] }),
      sse({ choices: [{ delta: { content: '你' } }] }),
      sse({ choices: [{ delta: { content: '好' } }] }),
      'data: [DONE]\n\n',
      sse({ choices: [{ delta: { content: '不该收到' } }] }),
    ]);
  };
  const pieces = [];
  const r = await chatStream({ baseUrl: 'https://x.test/', apiKey: KEY, model: 'm', messages: [], fetchImpl, now, onDelta: (p) => pieces.push(p) });
  assert.deepEqual(pieces, ['你', '好']);
  assert.equal(r.text, '你好');
  assert.equal(r.firstMs, 600);
});

test('chatStream：5xx 重试一次，401 不重试', async () => {
  let n = 0;
  const flaky = async () => (++n === 1 ? json({ code: 'InternalError' }, 500) : stream([sse({ choices: [{ delta: { content: 'ok' } }] })]));
  const r = await chatStream({ apiKey: KEY, model: 'm', messages: [], fetchImpl: flaky });
  assert.equal(r.text, 'ok');
  assert.equal(n, 2);

  let m = 0;
  const denied = async () => { m += 1; return json({ code: 'InvalidApiKey' }, 401); };
  await assert.rejects(chatStream({ apiKey: KEY, model: 'm', messages: [], fetchImpl: denied }), (e) => e.kind === 'auth');
  assert.equal(m, 1);
});

test('chatStream：流里带错误对象 → 映射成错误', async () => {
  const fetchImpl = async () => stream([sse({ error: { code: 'data_inspection_failed', message: 'inappropriate' } })]);
  await assert.rejects(chatStream({ apiKey: KEY, model: 'm', messages: [], fetchImpl, retries: 0 }), (e) => e.kind === 'moderation');
});

test('chatStream：首字超时 → timeout；外部中止 → aborted；连不上 → network', async () => {
  const hang = (url, init) => new Promise((_, reject) => {
    init.signal.addEventListener('abort', () => reject(Object.assign(new Error('aborted'), { name: 'AbortError' })));
  });
  await assert.rejects(
    chatStream({ apiKey: KEY, model: 'm', messages: [], fetchImpl: hang, firstTokenTimeoutMs: 30, retries: 0 }),
    (e) => e.kind === 'timeout' && /超时/.test(e.message),
  );
  const ctrl = new AbortController();
  setTimeout(() => ctrl.abort(), 20);
  await assert.rejects(chatStream({ apiKey: KEY, model: 'm', messages: [], fetchImpl: hang, signal: ctrl.signal }), (e) => e.kind === 'aborted');
  const down = async () => { throw new TypeError('fetch failed'); };
  await assert.rejects(chatStream({ apiKey: KEY, model: 'm', messages: [], fetchImpl: down, retries: 0 }), (e) => e.kind === 'network');
  await assert.rejects(chatStream({ apiKey: '', model: 'm', messages: [], fetchImpl: down }), (e) => e.kind === 'nokey');
});

test('multimodalGenerate：请求格式与取图', async () => {
  let seen;
  const fetchImpl = async (url, init) => {
    seen = { url, body: JSON.parse(init.body) };
    return json({ request_id: 'rid', output: { choices: [{ message: { content: [{ image: 'https://oss.test/a.png?sig=1' }] } }] }, usage: { image_count: 1 } });
  };
  const r = await multimodalGenerate({
    baseUrl: 'https://dashscope.aliyuncs.com', apiKey: KEY, model: 'qwen-image-2.0', fetchImpl,
    content: [{ text: '一只猫' }], parameters: { n: 1, size: '1024*1024', watermark: false, prompt_extend: false },
  });
  assert.equal(seen.url, 'https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation');
  assert.deepEqual(seen.body, {
    model: 'qwen-image-2.0',
    input: { messages: [{ role: 'user', content: [{ text: '一只猫' }] }] },
    parameters: { n: 1, size: '1024*1024', watermark: false, prompt_extend: false },
  });
  assert.equal(r.imageUrl, 'https://oss.test/a.png?sig=1');
  assert.equal(r.requestId, 'rid');
});

test('multimodalGenerate：没出图 → response 错误；审核 → moderation；5xx 重试', async () => {
  const textOnly = async () => json({ output: { choices: [{ message: { content: [{ text: '我不能画这个' }] } }] } });
  await assert.rejects(multimodalGenerate({ apiKey: KEY, model: 'm', content: [], fetchImpl: textOnly }), (e) => e.kind === 'response' && /我不能画这个/.test(e.message));
  const blocked = async () => json({ code: 'DataInspectionFailed', message: 'Output data may contain inappropriate content.' }, 400);
  await assert.rejects(multimodalGenerate({ apiKey: KEY, model: 'm', content: [], fetchImpl: blocked }), (e) => e.kind === 'moderation');
  let n = 0;
  const flaky = async () => (++n === 1 ? json({}, 502) : json({ output: { choices: [{ message: { content: [{ image: 'u' }] } }] } }));
  assert.equal((await multimodalGenerate({ apiKey: KEY, model: 'm', content: [], fetchImpl: flaky })).imageUrl, 'u');
  assert.equal(n, 2);
});

test('extractImageUrl 兼容旧格式', () => {
  assert.equal(extractImageUrl({ output: { results: [{ url: 'x' }] } }), 'x');
  assert.equal(extractImageUrl({}), '');
});

test('downloadImage：成功、过期链接、data URL', async () => {
  const png = Buffer.from([0x89, 0x50, 0x4e, 0x47, 1, 2, 3]);
  const ok = await downloadImage('https://oss.test/a.png', { fetchImpl: async () => new Response(png, { status: 200, headers: { 'Content-Type': 'image/png' } }) });
  assert.deepEqual(ok.buffer, png);
  await assert.rejects(downloadImage('https://oss.test/a.png', { fetchImpl: async () => new Response('', { status: 403 }) }), (e) => e.kind === 'download');
  const d = await downloadImage(`data:image/png;base64,${png.toString('base64')}`);
  assert.deepEqual(d.buffer, png);
});

function tinyWav(ms = 500) {
  const samples = Math.round(16000 * ms / 1000);
  return pcm16ToWav(new Uint8Array(samples * 2), { sampleRate: 16000 });
}

test('transcribe：请求格式（热词放 system、asr_options）与结果', async () => {
  let body;
  const fetchImpl = async (url, init) => {
    body = JSON.parse(init.body);
    return json({ request_id: 'r', output: { choices: [{ message: { content: [{ text: '帮我把背景改成五彩斑斓的黑。' }] } }] } });
  };
  const r = await transcribe({ apiKey: KEY, model: 'qwen3-asr-flash', wavBytes: tinyWav(500), language: 'zh', hotwords: 'AI品胜手柄', fetchImpl });
  assert.equal(r.text, '帮我把背景改成五彩斑斓的黑。');
  assert.equal(r.audioMs, 500);
  assert.equal(body.model, 'qwen3-asr-flash');
  assert.deepEqual(body.parameters, { asr_options: { enable_itn: true, language: 'zh' } });
  assert.deepEqual(body.input.messages[0], { role: 'system', content: [{ text: 'AI品胜手柄' }] });
  assert.match(body.input.messages[1].content[0].audio, /^data:audio\/wav;base64,UklGR/);
  // 不给热词就只有一条 user 消息
  assert.equal(buildAsrBody(tinyWav(100), { model: 'm', language: 'zh', hotwords: '' }).input.messages.length, 1);
});

test('transcribe：空识别 → empty；热词被拒时去掉热词重试；坏录音 → audio', async () => {
  const empty = async () => json({ output: { choices: [{ message: { content: [] } }] } });
  await assert.rejects(transcribe({ apiKey: KEY, model: 'm', wavBytes: tinyWav(), fetchImpl: empty }), (e) => e.kind === 'empty');
  const bodies = [];
  const picky = async (url, init) => {
    const b = JSON.parse(init.body);
    bodies.push(b);
    if (b.input.messages.length > 1) return json({ code: 'InvalidParameter', message: 'system not allowed' }, 400);
    return json({ output: { choices: [{ message: { content: [{ text: '好' }] } }] } });
  };
  const r = await transcribe({ apiKey: KEY, model: 'm', wavBytes: tinyWav(), hotwords: '热词', fetchImpl: picky });
  assert.equal(r.text, '好');
  assert.equal(bodies.length, 2);
  await assert.rejects(transcribe({ apiKey: KEY, model: 'm', wavBytes: Buffer.from('not a wav at all, definitely not a wav file!!'), fetchImpl: empty }), (e) => e.kind === 'audio');
});

test('listModels 与 10 分钟缓存；换密钥失效；force 刷新', async () => {
  let n = 0;
  const fetchImpl = async (url, init) => {
    n += 1;
    assert.equal(init.method, 'GET');
    assert.match(url, /\/compatible-mode\/v1\/models$/);
    return json({ data: [{ id: 'qwen-flash' }, { id: 'qwen-image-2.0' }, { id: 'qwen3-asr-flash' }] });
  };
  assert.deepEqual(await listModels({ apiKey: KEY, fetchImpl }), ['qwen-flash', 'qwen-image-2.0', 'qwen3-asr-flash']);
  let t = 0;
  const cache = createModelCache({ fetchImpl, now: () => t });
  n = 0;
  await cache.list({ baseUrl: 'https://a', apiKey: KEY });
  t += 9 * 60 * 1000;
  const second = await cache.list({ baseUrl: 'https://a', apiKey: KEY });
  assert.equal(second.cached, true);
  assert.equal(n, 1);
  t += 2 * 60 * 1000;
  await cache.list({ baseUrl: 'https://a', apiKey: KEY });
  assert.equal(n, 2);
  await cache.list({ baseUrl: 'https://a', apiKey: 'sk-other000000000zzzz' });
  assert.equal(n, 3);
  await cache.list({ baseUrl: 'https://a', apiKey: 'sk-other000000000zzzz', force: true });
  assert.equal(n, 4);
});

test('groupModels 按名字分组', () => {
  const g = groupModels(['qwen-plus', 'qwen3.8-flash', 'qwen-image-2.0', 'wan2.7-image', 'wanx2.1-t2i-turbo', 'z-image-turbo',
    'qwen3-asr-flash', 'paraformer-v2', 'text-embedding-v4', 'qwen-vl-max', 'cosyvoice-v2', 'wan2.2-t2v-plus', 'deepseek-v4.1-flash']);
  assert.deepEqual(g.image, ['qwen-image-2.0', 'wan2.7-image', 'wanx2.1-t2i-turbo', 'z-image-turbo']);
  assert.deepEqual(g.asr, ['paraformer-v2', 'qwen3-asr-flash']);
  assert.deepEqual(g.chat, ['deepseek-v4.1-flash', 'qwen-plus', 'qwen-vl-max', 'qwen3.8-flash']);
});

test('chatStream：200 但一个字正文都没有 → 报 empty 错误，不当成功', async () => {
  const { chatStream } = await import('../server/providers/dashscope.mjs');
  const enc = new TextEncoder();
  const fetchImpl = async () => new Response(new ReadableStream({ start(c) {
    c.enqueue(enc.encode('data: {"choices":[{"delta":{"reasoning_content":"想想"},"finish_reason":"length"}]}\n\n'));
    c.enqueue(enc.encode('data: [DONE]\n\n')); c.close();
  } }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
  await assert.rejects(chatStream({ baseUrl: 'https://x', apiKey: 'k', model: 'm', messages: [], fetchImpl }), (e) => e.kind === 'empty');
});

test('downloadImage：网络抖一下会重试；404 不重试', async () => {
  const { downloadImage } = await import('../server/providers/dashscope.mjs');
  let n = 0;
  const flaky = async () => { n++; if (n === 1) throw new TypeError('fetch failed'); return new Response(new Uint8Array([1, 2, 3]), { status: 200, headers: { 'content-type': 'image/png' } }); };
  const r = await downloadImage('https://oss/x.png', { fetchImpl: flaky, retryDelayMs: 1 });
  assert.equal(r.buffer.length, 3);
  assert.equal(n, 2);
  let m = 0;
  const gone = async () => { m++; return new Response('no', { status: 404 }); };
  await assert.rejects(downloadImage('https://oss/x.png', { fetchImpl: gone, retryDelayMs: 1 }), (e) => e.kind === 'download');
  assert.equal(m, 1);
});
