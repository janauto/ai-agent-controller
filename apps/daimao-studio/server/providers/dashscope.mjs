// 百炼（DashScope）接口：流式对话（翻译）、多模态生成（生图 / 改图）、语音识别、模型列表。
// 所有函数都接受 fetchImpl，测试里一律注入假的 fetch，不碰真实接口。
import { parseSSE } from './sse.mjs';
import { parseWav } from '../wav.mjs';
import { redact } from '../secrets.mjs';

export const DEFAULT_BASE_URL = 'https://dashscope.aliyuncs.com';
export const TIMEOUTS = { image: 120000, asr: 45000, chatFirst: 15000, chatTotal: 90000, models: 15000, download: 60000 };
const MAX_IMAGE_BYTES = 40 * 1024 * 1024;
const MAX_AUDIO_MS = 180000;

export class DashscopeError extends Error {
  constructor(message, { kind = 'unknown', status = 0, code = '', detail = '', requestId = '' } = {}) {
    super(message);
    this.name = 'DashscopeError';
    this.kind = kind;
    this.status = status || undefined;
    this.code = code;
    this.detail = redact(detail);
    this.requestId = requestId;
  }
}

const trimBase = (baseUrl) => String(baseUrl || DEFAULT_BASE_URL).replace(/\/+$/, '');

// ---------- 错误映射（DESIGN §3.6） ----------

function parseErrorBody(text) {
  try {
    const json = JSON.parse(text);
    const err = json.error && typeof json.error === 'object' ? json.error : json;
    return {
      code: String(err.code || json.code || ''),
      message: String(err.message || json.message || ''),
      requestId: String(json.request_id || json.requestId || json.id || ''),
    };
  } catch {
    return { code: '', message: '', requestId: '' };
  }
}

const MODERATION = /DataInspectionFailed|data_inspection_failed|inappropriate|IPInfringementSuspect|inspection/i;

export function mapHttpError(status, text = '', { what = '百炼' } = {}) {
  const { code, message, requestId } = parseErrorBody(text);
  const detail = `${status} ${code} ${message || String(text).slice(0, 300)}`.trim();
  const base = { status, code, detail, requestId };
  if (MODERATION.test(code) || MODERATION.test(message)) {
    return new DashscopeError('内容被安全审核拦下，换个说法试试', { ...base, kind: 'moderation' });
  }
  if (status === 401 || status === 403 || /InvalidApiKey|invalid_api_key/i.test(code)) {
    return new DashscopeError('百炼密钥无效或没有这个模型的权限', { ...base, kind: 'auth' });
  }
  if (status === 429 || /Throttling|rate_limit/i.test(code)) {
    return new DashscopeError('被限流了，等几秒再试', { ...base, kind: 'rate' });
  }
  if (status >= 500) {
    return new DashscopeError(`${what}服务端出错了，稍后再试（HTTP ${status}）`, { ...base, kind: 'server' });
  }
  if (/Arrearage/i.test(code)) {
    return new DashscopeError('百炼账户欠费或余额不足，充值后再试', { ...base, kind: 'request' });
  }
  if (status === 404 || /ModelNotFound|model_not_found|ModelNotExist/i.test(code)) {
    return new DashscopeError(`模型不存在或没开通（${code || status}），去设置里换个模型`, { ...base, kind: 'request' });
  }
  const hint = message ? `：${message.slice(0, 80)}` : '';
  return new DashscopeError(`${what}说请求不对（${code || `HTTP ${status}`}）${hint}`, { ...base, kind: 'request' });
}

// 把 fetch 抛出的异常翻译成 DashscopeError
function mapThrown(err, { timedOut, aborted, what, timeoutMs }) {
  if (err instanceof DashscopeError) return err;
  if (timedOut) return new DashscopeError(`${what}超时了（${Math.round(timeoutMs / 1000)} 秒没回）`, { kind: 'timeout', detail: err?.message || '' });
  if (aborted || err?.name === 'AbortError') return new DashscopeError('已取消', { kind: 'aborted', detail: err?.message || '' });
  const cause = err?.cause?.code || err?.cause?.message || err?.message || '';
  return new DashscopeError(`连不上${what}，检查一下网络`, { kind: 'network', detail: String(cause) });
}

// 外部 signal + 超时 合成一个控制器；timedOut / aborted 区分谁先触发
function linkAbort(signal, timeoutMs) {
  const ctrl = new AbortController();
  const state = { timedOut: false, aborted: false };
  let timer = null;
  const arm = (ms) => {
    if (timer) clearTimeout(timer);
    if (ms > 0) timer = setTimeout(() => { state.timedOut = true; ctrl.abort(); }, ms);
  };
  arm(timeoutMs);
  const onAbort = () => { state.aborted = true; ctrl.abort(); };
  if (signal) {
    if (signal.aborted) onAbort();
    else signal.addEventListener('abort', onAbort, { once: true });
  }
  return {
    signal: ctrl.signal,
    state,
    arm,
    done() {
      if (timer) clearTimeout(timer);
      signal?.removeEventListener?.('abort', onAbort);
    },
  };
}

const sleep = (ms, signal) => new Promise((resolve) => {
  const t = setTimeout(resolve, ms);
  signal?.addEventListener?.('abort', () => { clearTimeout(t); resolve(); }, { once: true });
});

// 普通 JSON 请求；5xx 重试 retries 次
async function requestJson({ url, apiKey, body, method = 'POST', timeoutMs, signal, fetchImpl, what, retries = 1, headers = {} }) {
  let lastErr = null;
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    const link = linkAbort(signal, timeoutMs);
    try {
      const res = await fetchImpl(url, {
        method,
        headers: {
          Authorization: `Bearer ${apiKey}`,
          ...(body ? { 'Content-Type': 'application/json' } : {}),
          ...headers,
        },
        body: body ? JSON.stringify(body) : undefined,
        signal: link.signal,
      });
      const text = await res.text();
      if (!res.ok) {
        const err = mapHttpError(res.status, text, { what });
        if (err.kind === 'server' && attempt < retries) { lastErr = err; await sleep(600, signal); continue; }
        throw err;
      }
      try {
        return JSON.parse(text);
      } catch {
        throw new DashscopeError(`${what}返回的不是 JSON`, { kind: 'response', detail: text.slice(0, 200) });
      }
    } catch (err) {
      const mapped = mapThrown(err, { ...link.state, what, timeoutMs });
      if (mapped.kind === 'network' && attempt < retries && !signal?.aborted) { lastErr = mapped; await sleep(600, signal); continue; }
      throw mapped;
    } finally {
      link.done();
    }
  }
  throw lastErr ?? new DashscopeError(`${what}失败`, { kind: 'unknown' });
}

// ---------- 流式对话 ----------

// 返回 { text, ms, firstMs, model, usage, requestId }；onDelta(text) 收到正文增量就回调
export async function chatStream({
  baseUrl, apiKey, model, messages, signal, onDelta = () => {},
  firstTokenTimeoutMs = TIMEOUTS.chatFirst, totalTimeoutMs = TIMEOUTS.chatTotal,
  fetchImpl = globalThis.fetch, now = () => Date.now(), maxTokens, retries = 1,
}) {
  if (!apiKey) throw new DashscopeError('还没有百炼密钥，先在设置里导入', { kind: 'nokey' });
  const url = `${trimBase(baseUrl)}/compatible-mode/v1/chat/completions`;
  const body = { model, messages, stream: true, enable_thinking: false, stream_options: { include_usage: true } };
  if (maxTokens) body.max_tokens = maxTokens;
  const started = now();
  let lastErr = null;

  for (let attempt = 0; attempt <= retries; attempt += 1) {
    // 先用首字超时；收到第一个字后换成总超时
    const link = linkAbort(signal, firstTokenTimeoutMs);
    let gotAny = false;
    let firstMs = null;
    let text = '';
    let usage = null;
    let requestId = '';
    try {
      const res = await fetchImpl(url, {
        method: 'POST',
        headers: { Authorization: `Bearer ${apiKey}`, 'Content-Type': 'application/json', Accept: 'text/event-stream' },
        body: JSON.stringify(body),
        signal: link.signal,
      });
      if (!res.ok) {
        const err = mapHttpError(res.status, await res.text(), { what: '翻译模型' });
        if (err.kind === 'server' && attempt < retries) { lastErr = err; link.done(); await sleep(500, signal); continue; }
        throw err;
      }
      // 200 但不是事件流（比如网关返回的 JSON 错误）：按错误处理，不当成「空回复」
      const ctype = String(res.headers?.get?.('content-type') || '');
      if (ctype && !ctype.includes('event-stream')) {
        throw mapHttpError(res.status >= 400 ? res.status : 502, await res.text(), { what: '翻译模型' });
      }
      let finishReason = '';
      for await (const evt of parseSSE(res.body)) {
        const raw = evt.data.trim();
        if (!raw) continue;
        if (raw === '[DONE]') break;
        let json;
        try { json = JSON.parse(raw); } catch { continue; }
        if (json.error || (json.code && !json.choices)) {
          throw mapHttpError(Number(json.status_code) || 400, raw, { what: '翻译模型' });
        }
        if (json.id && !requestId) requestId = json.id;
        if (json.usage) usage = json.usage;
        if (json.choices?.[0]?.finish_reason) finishReason = json.choices[0].finish_reason;
        const delta = json.choices?.[0]?.delta;
        // 只要正文；reasoning_content（思考过程）一律忽略
        const piece = typeof delta?.content === 'string' ? delta.content : '';
        if (!piece) continue;
        if (!gotAny) {
          gotAny = true;
          firstMs = now() - started;
          link.arm(Math.max(1000, totalTimeoutMs - firstMs));
        }
        text += piece;
        onDelta(piece);
      }
      if (!text) {
        // 一个字正文都没有（模型只输出思考过程、或被截断）：报错，不让上层拿空文本当翻译结果
        throw new DashscopeError('翻译模型没回正文，换个翻译模型试试', { kind: 'empty', detail: finishReason || 'no content', requestId });
      }
      return { text, ms: now() - started, firstMs: firstMs ?? now() - started, model, usage, requestId };
    } catch (err) {
      const mapped = mapThrown(err, { ...link.state, what: '翻译模型', timeoutMs: gotAny ? totalTimeoutMs : firstTokenTimeoutMs });
      if (!gotAny && (mapped.kind === 'network' || mapped.kind === 'server') && attempt < retries && !signal?.aborted) {
        lastErr = mapped;
        await sleep(500, signal);
        continue;
      }
      throw mapped;
    } finally {
      link.done();
    }
  }
  throw lastErr ?? new DashscopeError('翻译失败', { kind: 'unknown' });
}

// ---------- 多模态生成（生图 / 改图 / ASR 共用一个原生接口） ----------

export function multimodalUrl(baseUrl) {
  return `${trimBase(baseUrl)}/api/v1/services/aigc/multimodal-generation/generation`;
}

export function extractImageUrl(payload) {
  const content = payload?.output?.choices?.[0]?.message?.content;
  if (Array.isArray(content)) {
    for (const part of content) if (part && typeof part.image === 'string' && part.image) return part.image;
  }
  // 兼容旧格式 output.results[].url
  const results = payload?.output?.results;
  if (Array.isArray(results)) for (const r of results) if (r?.url) return r.url;
  return '';
}

function extractTextPart(payload) {
  const content = payload?.output?.choices?.[0]?.message?.content;
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) return content.map((p) => (typeof p === 'string' ? p : (typeof p?.text === 'string' ? p.text : ''))).join('').trim();
  return '';
}

// 返回 { imageUrl, usage, requestId, ms }
export async function multimodalGenerate({
  baseUrl, apiKey, model, content, parameters = {}, timeoutMs = TIMEOUTS.image, signal,
  fetchImpl = globalThis.fetch, now = () => Date.now(), retries = 1,
}) {
  if (!apiKey) throw new DashscopeError('还没有百炼密钥，先在设置里导入', { kind: 'nokey' });
  const started = now();
  const payload = await requestJson({
    url: multimodalUrl(baseUrl), apiKey, timeoutMs, signal, fetchImpl, retries, what: '生图模型',
    body: { model, input: { messages: [{ role: 'user', content }] }, parameters },
  });
  const imageUrl = extractImageUrl(payload);
  if (!imageUrl) {
    const said = extractTextPart(payload);
    const reason = payload?.output?.choices?.[0]?.finish_reason || payload?.code || '';
    throw new DashscopeError(said ? `模型没出图，只回了一句：${said.slice(0, 60)}` : '模型没返回图片，换个说法再试一次', {
      kind: 'response', detail: `${reason} ${JSON.stringify(payload).slice(0, 300)}`, requestId: payload?.request_id || '',
    });
  }
  return { imageUrl, usage: payload?.usage ?? null, requestId: payload?.request_id || '', ms: now() - started };
}

// 结果图是 OSS 临时链接，必须马上下载；这张图已经付过钱，网络抖一下就重试，别直接丢掉。返回 { buffer, contentType }
export async function downloadImage(url, { fetchImpl = globalThis.fetch, signal, timeoutMs = TIMEOUTS.download, retries = 2, retryDelayMs = 600 } = {}) {
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await downloadOnce(url, { fetchImpl, signal, timeoutMs });
    } catch (err) {
      const retryable = err.kind === 'network' || err.kind === 'timeout' || (err.kind === 'download' && Number(err.status) >= 500);
      if (!retryable || attempt >= retries || signal?.aborted) throw err;
      await sleep(retryDelayMs, signal);
    }
  }
}

async function downloadOnce(url, { fetchImpl, signal, timeoutMs }) {
  if (typeof url === 'string' && url.startsWith('data:')) {
    const m = url.match(/^data:([^;,]+)?(;base64)?,(.*)$/s);
    if (!m) throw new DashscopeError('模型返回的图片格式不对', { kind: 'response' });
    const buffer = m[2] ? Buffer.from(m[3], 'base64') : Buffer.from(decodeURIComponent(m[3]));
    return { buffer, contentType: m[1] || '' };
  }
  const link = linkAbort(signal, timeoutMs);
  try {
    const res = await fetchImpl(url, { signal: link.signal });
    if (!res.ok) throw new DashscopeError(`结果图下载失败（HTTP ${res.status}），链接可能过期了`, { kind: 'download', status: res.status });
    const len = Number(res.headers?.get?.('content-length') || 0);
    if (len > MAX_IMAGE_BYTES) throw new DashscopeError('结果图太大了', { kind: 'download' });
    const buffer = Buffer.from(await res.arrayBuffer());
    if (!buffer.length) throw new DashscopeError('结果图是空的', { kind: 'download' });
    if (buffer.length > MAX_IMAGE_BYTES) throw new DashscopeError('结果图太大了', { kind: 'download' });
    return { buffer, contentType: res.headers?.get?.('content-type') || '' };
  } catch (err) {
    throw mapThrown(err, { ...link.state, what: '结果图下载', timeoutMs });
  } finally {
    link.done();
  }
}

// ---------- 语音识别（改编自 11-18 版网页上位机 asr.mjs） ----------

export function buildAsrBody(wavBytes, { model, language, hotwords }) {
  const audio = `data:audio/wav;base64,${Buffer.from(wavBytes).toString('base64')}`;
  const messages = [];
  // 热词按官方做法放在 system 消息的 text 里（定制化识别的 Context）
  if (hotwords) messages.push({ role: 'system', content: [{ text: hotwords }] });
  messages.push({ role: 'user', content: [{ audio }] });
  const asrOptions = { enable_itn: true };
  if (language) asrOptions.language = language;
  return { model, input: { messages }, parameters: { asr_options: asrOptions } };
}

// 返回 { text, ms, audioMs, model, requestId }
export async function transcribe({
  baseUrl, apiKey, model, wavBytes, language = 'zh', hotwords = '', timeoutMs = TIMEOUTS.asr, signal,
  fetchImpl = globalThis.fetch, now = () => Date.now(), retries = 1,
}) {
  if (!apiKey) throw new DashscopeError('还没有百炼密钥，先在设置里导入', { kind: 'nokey' });
  let wav;
  try {
    wav = parseWav(wavBytes);
  } catch (err) {
    throw new DashscopeError(`录音格式不对：${err.message}`, { kind: 'audio' });
  }
  if (wav.durationMs > MAX_AUDIO_MS) {
    throw new DashscopeError(`这段录音 ${(wav.durationMs / 1000).toFixed(0)} 秒，太长了（最多 ${MAX_AUDIO_MS / 1000} 秒）`, { kind: 'audio' });
  }
  const started = now();
  const call = (withHotwords) => requestJson({
    url: multimodalUrl(baseUrl), apiKey, timeoutMs, signal, fetchImpl, retries, what: '语音识别',
    body: buildAsrBody(wavBytes, { model, language, hotwords: withHotwords ? hotwords : '' }),
  });
  let payload;
  try {
    payload = await call(!!hotwords);
  } catch (err) {
    // 热词上下文万一不被接受（参数错误），去掉热词再试一次，别让整条链路断掉
    if (hotwords && err.kind === 'request' && err.status === 400) payload = await call(false);
    else throw err;
  }
  const text = extractTextPart(payload);
  if (!text) throw new DashscopeError('没听清，再说一遍？（是不是没说话，或者麦克风没开）', { kind: 'empty' });
  return { text, ms: now() - started, audioMs: wav.durationMs, model, requestId: payload?.request_id || '' };
}

// ---------- 模型列表 ----------

const ASR_RE = /asr|paraformer|sensevoice|transcri|fun-audio/i;
const IMAGE_RE = /image|wanx|t2i|flux|stable-diffusion|z-image|imagen|seedream/i;
const NOT_CHAT_RE = /embed|rerank|tts|cosyvoice|sambert|realtime|t2v|i2v|kf2v|r2v|video|vace|animate|s2v|emoji|livetranslate|gte-|opennlu/i;

export function groupModels(ids) {
  const out = { chat: [], image: [], asr: [] };
  for (const id of [...new Set(ids)].sort()) {
    if (ASR_RE.test(id)) out.asr.push(id);
    else if (IMAGE_RE.test(id) && !/-vl|vl-|qvq/i.test(id)) out.image.push(id);
    else if (!NOT_CHAT_RE.test(id)) out.chat.push(id);
  }
  return out;
}

export async function listModels({ baseUrl, apiKey, signal, fetchImpl = globalThis.fetch, timeoutMs = TIMEOUTS.models }) {
  if (!apiKey) throw new DashscopeError('还没有百炼密钥，先在设置里导入', { kind: 'nokey' });
  const payload = await requestJson({
    url: `${trimBase(baseUrl)}/compatible-mode/v1/models`, method: 'GET', apiKey, timeoutMs, signal, fetchImpl, what: '模型列表', retries: 1,
  });
  const list = Array.isArray(payload?.data) ? payload.data : [];
  return list.map((m) => (typeof m === 'string' ? m : m?.id)).filter((id) => typeof id === 'string' && id);
}

// 带 10 分钟缓存的模型列表。缓存按「地址 + 密钥尾号」区分，换了密钥自动失效
export function createModelCache({ fetchImpl = globalThis.fetch, now = () => Date.now(), ttlMs = 10 * 60 * 1000 } = {}) {
  let entry = null; // { cacheKey, at, ids }
  let pending = null;
  return {
    async list({ baseUrl, apiKey, force = false, signal }) {
      const cacheKey = `${trimBase(baseUrl)}|${String(apiKey || '').slice(-6)}|${String(apiKey || '').length}`;
      if (!force && entry && entry.cacheKey === cacheKey && now() - entry.at < ttlMs) {
        return { ids: entry.ids, cached: true, ms: 0 };
      }
      if (pending && pending.cacheKey === cacheKey && !force) return pending.promise;
      const started = now();
      const promise = listModels({ baseUrl, apiKey, signal, fetchImpl }).then((ids) => {
        entry = { cacheKey, at: now(), ids };
        return { ids, cached: false, ms: now() - started };
      }).finally(() => { if (pending?.promise === promise) pending = null; });
      pending = { cacheKey, promise };
      return promise;
    },
    clear() { entry = null; pending = null; },
  };
}
