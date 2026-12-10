// 和本机服务说话的唯一出口：fetch 封装 + POST 流式（SSE）读取。
// 不碰 DOM；fetch 可注入，Node 下能直接测。所有请求都能传 signal 中止。

export const OFFLINE_MESSAGE = '本机服务没开：双击「启动AI品胜手柄工作台」，再刷新这个页面';

export class ApiError extends Error {
  constructor(message, { kind = 'request', step, status = 0, cause } = {}) {
    super(message || '出错了');
    this.name = 'ApiError';
    this.kind = kind;
    this.step = step;
    this.status = status;
    if (cause) this.cause = cause;
  }
}

export function isAbort(err) {
  return !!err && (err.name === 'AbortError' || err.kind === 'abort' || err.kind === 'aborted');
}

// fetch 自己抛错（连不上、被中止）→ 统一成 ApiError
function wrapFetchError(err) {
  if (isAbort(err)) return new ApiError('已取消', { kind: 'abort', cause: err });
  return new ApiError(OFFLINE_MESSAGE, { kind: 'offline', cause: err });
}

// 服务端错误统一是 {ok:false, error:{message, kind, step?}}
async function errorFromResponse(res) {
  let body = null;
  try { body = await res.json(); } catch { /* 不是 JSON */ }
  const e = body && body.error;
  if (e && e.message) return new ApiError(e.message, { kind: e.kind || 'request', step: e.step, status: res.status });
  if (res.status === 403) return new ApiError('本机服务拒绝了这个请求（只接受本页面发的请求）', { kind: 'forbidden', status: 403 });
  if (res.status === 404) return new ApiError('本机服务没有这个接口，可能版本对不上，重启一下服务试试', { kind: 'request', status: 404 });
  return new ApiError(`本机服务返回了看不懂的内容（HTTP ${res.status}）`, { kind: res.status >= 500 ? 'server' : 'request', status: res.status });
}

// ---------- SSE 解析（纯逻辑） ----------
// 规则：事件之间空一行；行首 event: / data: / 冒号开头是注释；多行 data 用换行拼接；data 尽量按 JSON 解析。
export class SSEParser {
  constructor() { this.buf = ''; }
  push(chunk) {
    this.buf += chunk;
    const out = [];
    // 兼容 \r\n
    this.buf = this.buf.replace(/\r\n?/g, '\n');
    let idx;
    while ((idx = this.buf.indexOf('\n\n')) >= 0) {
      const block = this.buf.slice(0, idx);
      this.buf = this.buf.slice(idx + 2);
      const ev = parseBlock(block);
      if (ev) out.push(ev);
    }
    return out;
  }
  // 流结束时把最后一块不完整的也吐出来
  flush() {
    const rest = this.buf.trim();
    this.buf = '';
    if (!rest) return [];
    const ev = parseBlock(rest);
    return ev ? [ev] : [];
  }
}

function parseBlock(block) {
  let event = 'message';
  const data = [];
  for (const line of block.split('\n')) {
    if (!line || line.startsWith(':')) continue;
    const i = line.indexOf(':');
    const field = i < 0 ? line : line.slice(0, i);
    let value = i < 0 ? '' : line.slice(i + 1);
    if (value.startsWith(' ')) value = value.slice(1);
    if (field === 'event') event = value;
    else if (field === 'data') data.push(value);
  }
  if (!data.length && event === 'message') return null;
  const raw = data.join('\n');
  let parsed = raw;
  try { parsed = raw ? JSON.parse(raw) : {}; } catch { /* 保留原文 */ }
  return { event, data: parsed };
}

// 读一个 ReadableStream<Uint8Array>，每个事件回调一次
export async function readSSE(body, onEvent) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  const parser = new SSEParser();
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      for (const ev of parser.push(decoder.decode(value, { stream: true }))) onEvent(ev);
    }
    const tail = decoder.decode();
    if (tail) for (const ev of parser.push(tail)) onEvent(ev);
    for (const ev of parser.flush()) onEvent(ev);
  } finally {
    try { reader.releaseLock(); } catch { /* 已释放 */ }
  }
}

// ---------- 小工具 ----------
export function arrayBufferToBase64(buf) {
  const bytes = new Uint8Array(buf);
  if (typeof Buffer !== 'undefined' && typeof window === 'undefined') return Buffer.from(bytes).toString('base64');
  let s = '';
  const step = 0x8000;
  for (let i = 0; i < bytes.length; i += step) s += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
  return btoa(s);
}

// ---------- 接口 ----------
export function createApi({ fetchImpl, base = '' } = {}) {
  const doFetch = fetchImpl || ((...a) => globalThis.fetch(...a));

  async function request(method, path, body, { signal } = {}) {
    const init = { method, headers: {}, signal };
    if (body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(body);
    }
    let res;
    try { res = await doFetch(base + path, init); } catch (err) { throw wrapFetchError(err); }
    if (!res.ok) throw await errorFromResponse(res);
    let data;
    try { data = await res.json(); } catch (err) {
      if (isAbort(err)) throw wrapFetchError(err);
      throw new ApiError('本机服务返回的不是 JSON', { kind: 'server', status: res.status });
    }
    if (data && data.ok === false) {
      const e = data.error || {};
      throw new ApiError(e.message || '出错了', { kind: e.kind || 'request', step: e.step, status: res.status });
    }
    return data;
  }

  const get = (p, o) => request('GET', p, undefined, o);
  const post = (p, b = {}, o) => request('POST', p, b, o);

  // 翻译：POST + SSE。handlers: {onTag, onDelta, onEvent}；正常结束返回 done 的 data。
  async function translate(body, { signal, onTag, onDelta, onEvent } = {}) {
    let res;
    try {
      res = await doFetch(base + '/api/translate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
        body: JSON.stringify(body),
        signal,
      });
    } catch (err) { throw wrapFetchError(err); }
    if (!res.ok) throw await errorFromResponse(res);
    const ct = (res.headers && res.headers.get && res.headers.get('content-type')) || '';
    if (!ct.includes('text/event-stream')) {
      // 服务端可能直接回了一个 JSON（比如错误）
      let data = null;
      try { data = await res.json(); } catch { /* ignore */ }
      if (data && data.ok === false && data.error) throw new ApiError(data.error.message, { kind: data.error.kind, step: data.error.step || 'translate' });
      if (data && data.text != null) return data;
      throw new ApiError('翻译接口没有返回流式结果', { kind: 'server', step: 'translate' });
    }
    if (!res.body) throw new ApiError('翻译接口没有返回内容', { kind: 'server', step: 'translate' });
    let done = null;
    let failure = null;
    try {
      await readSSE(res.body, (ev) => {
        if (onEvent) onEvent(ev);
        const d = ev.data || {};
        if (ev.event === 'tag') onTag && onTag(d.tag);
        else if (ev.event === 'delta') onDelta && onDelta(d.text || '');
        else if (ev.event === 'done') done = d;
        else if (ev.event === 'error') failure = new ApiError(d.message || '翻译出错了', { kind: d.kind || 'server', step: 'translate' });
      });
    } catch (err) {
      if (isAbort(err) || (signal && signal.aborted)) throw new ApiError('已取消', { kind: 'abort' });
      throw new ApiError('翻译连接断了：' + (err.message || err), { kind: 'network', step: 'translate' });
    }
    if (failure) throw failure;
    if (signal && signal.aborted) throw new ApiError('已取消', { kind: 'abort' });
    if (!done) throw new ApiError('翻译中途断了，没收到结尾，再说一遍试试', { kind: 'network', step: 'translate' });
    return done;
  }

  return {
    state: (o) => get('/api/state', o),
    // 菜单栏助手协作：页面每秒报一次自己在不在前台、是否接管手柄；回来的 helper.online 决定后台按键归谁
    presence: (body, o) => post('/api/presence', { who: 'page', ...body }, o),
    putConfig: (partial, o) => request('PUT', '/api/config', partial, o),
    saveKey: (key, o) => post('/api/keys', { key }, o),
    deleteKey: (o) => request('DELETE', '/api/keys', undefined, o),
    keySources: (o) => get('/api/keys/sources', o),
    importKey: (body, o) => post('/api/keys/import', body, o),
    check: (o) => post('/api/check', {}, o),
    models: (o) => get('/api/models', o),
    asr: (body, o) => post('/api/asr', body, o),
    translate,
    generate: (body, o) => post('/api/generate', body, o),
    edit: (body, o) => post('/api/edit', body, o),
    importImage: (body, o) => post('/api/import-image', body, o),
    setCurrent: (versionId, o) => post('/api/session/current', { versionId }, o),
    newSession: (o) => post('/api/session/new', {}, o),
    sessions: (o) => get('/api/sessions', o),
    openSession: (id, o) => post('/api/session/open', { id }, o),
    deliver: (body, o) => post('/api/deliver', body, o),
    log: (after = 0, o) => get('/api/log?after=' + encodeURIComponent(after), o),
    // 示例语音：取回 WAV 转 base64
    async sampleBase64(url, o = {}) {
      let res;
      try { res = await doFetch(base + url, { signal: o.signal }); } catch (err) { throw wrapFetchError(err); }
      if (!res.ok) throw new ApiError(`示例语音取不到（HTTP ${res.status}）`, { kind: 'request', step: 'listen', status: res.status });
      return arrayBufferToBase64(await res.arrayBuffer());
    },
  };
}
