// HTTP 小工具：JSON 收发、统一错误、静态文件、日志。全部零依赖。
import { createReadStream } from 'node:fs';
import { stat, mkdir, appendFile } from 'node:fs/promises';
import path from 'node:path';
import { redact } from './secrets.mjs';

export const BODY_LIMIT = 32 * 1024 * 1024;

export class HttpError extends Error {
  constructor(status, message, { kind = 'invalid', step } = {}) {
    super(message);
    this.name = 'HttpError';
    this.status = status;
    this.kind = kind;
    if (step) this.step = step;
  }
}

// 错误种类 → HTTP 状态码（前端只看 kind 和 message，状态码给日志和调试用）
const STATUS_BY_KIND = {
  invalid: 400, audio: 400, nokey: 401, auth: 401, forbidden: 403, notfound: 404, method: 405,
  'too-large': 413, empty: 422, moderation: 422, rate: 429, aborted: 499,
  request: 502, server: 502, network: 502, response: 502, download: 502, timeout: 504,
  deliver: 500, keychain: 500, internal: 500,
};

export function statusForError(err) {
  if (err instanceof HttpError) return err.status;
  return STATUS_BY_KIND[err?.kind] || 500;
}

// 对外错误体：{ ok:false, error:{ message, kind, step? } }。message 一律脱敏
export function errorBody(err) {
  const kind = err?.kind || 'internal';
  const message = kind === 'internal' && !(err instanceof HttpError)
    ? `服务内部出错了：${redact(err?.message || '未知错误').slice(0, 200)}`
    : redact(err?.message || '出错了');
  const error = { message, kind };
  if (err?.step) error.step = err.step;
  if (err?.code && typeof err.code === 'string' && /^[A-Za-z0-9_.-]{1,60}$/.test(err.code)) error.code = err.code;
  return { ok: false, error };
}

const SECURITY_HEADERS = {
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'X-Frame-Options': 'DENY',
};

export function sendJson(res, status, data) {
  if (res.headersSent) { if (!res.writableEnded) res.end(); return; }
  const body = JSON.stringify(data);
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'Content-Length': Buffer.byteLength(body),
    ...SECURITY_HEADERS,
  });
  res.end(body);
}

export function sendError(res, err) {
  sendJson(res, statusForError(err), errorBody(err));
}

export async function readBody(req, limit = BODY_LIMIT) {
  const declared = Number(req.headers['content-length'] || 0);
  if (declared > limit) throw new HttpError(413, `请求太大了（上限 ${Math.round(limit / 1024 / 1024)} MB）`, { kind: 'too-large' });
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > limit) throw new HttpError(413, `请求太大了（上限 ${Math.round(limit / 1024 / 1024)} MB）`, { kind: 'too-large' });
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}

export async function readJson(req, limit = BODY_LIMIT) {
  const buf = await readBody(req, limit);
  if (!buf.length) return {};
  try {
    const data = JSON.parse(buf.toString('utf8'));
    if (data === null || typeof data !== 'object' || Array.isArray(data)) throw new Error('不是对象');
    return data;
  } catch {
    throw new HttpError(400, '请求内容不是有效的 JSON 对象', { kind: 'invalid' });
  }
}

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif',
  '.ico': 'image/x-icon', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.woff2': 'font/woff2', '.woff': 'font/woff',
  '.txt': 'text/plain; charset=utf-8', '.md': 'text/plain; charset=utf-8', '.map': 'application/json; charset=utf-8',
};
export const mimeFor = (file) => MIME[path.extname(file).toLowerCase()] || 'application/octet-stream';

// 把 URL 路径安全地落到 root 下；越界返回 null
export function safeJoin(root, urlPath) {
  let decoded;
  try {
    decoded = decodeURIComponent(urlPath);
  } catch {
    return null;
  }
  if (decoded.includes('\0')) return null;
  const rel = path.normalize(decoded).replace(/^([/\\])+/, '');
  if (rel.split(/[/\\]/).includes('..')) return null;
  const full = path.resolve(root, rel);
  const rootResolved = path.resolve(root);
  if (full !== rootResolved && !full.startsWith(rootResolved + path.sep)) return null;
  return full;
}

// 发文件；不存在返回 false 交给调用方 404
export async function sendFile(req, res, file, { cacheControl = 'no-cache', contentType } = {}) {
  let st;
  try {
    st = await stat(file);
  } catch {
    return false;
  }
  if (!st.isFile()) return false;
  res.writeHead(200, {
    'Content-Type': contentType || mimeFor(file),
    'Content-Length': st.size,
    'Cache-Control': cacheControl,
    'Last-Modified': st.mtime.toUTCString(),
    ...SECURITY_HEADERS,
  });
  if (req.method === 'HEAD') { res.end(); return true; }
  await new Promise((resolve) => {
    const stream = createReadStream(file);
    stream.on('error', () => { res.destroy(); resolve(); });
    stream.on('end', resolve);
    res.on('close', () => { stream.destroy(); resolve(); });
    stream.pipe(res);
  });
  return true;
}

// ---------- 日志：内存环形缓冲（给 /api/log）+ 按天写盘 logs/YYYY-MM-DD.log；写之前一律脱敏 ----------

export class Logger {
  constructor({ dir = '', max = 500, echo = false, now = () => Date.now() } = {}) {
    this.dir = dir;
    this.max = max;
    this.echo = echo;
    this.now = now;
    this.seq = 0;
    this.entries = [];
    this.writing = Promise.resolve();
    this.dirReady = null;
  }

  log(level, ...parts) {
    const text = redact(parts.map((p) => (typeof p === 'string' ? p : (p instanceof Error ? p.message : JSON.stringify(p)))).join(' '));
    const ts = new Date(this.now()).toISOString();
    const entry = { seq: ++this.seq, ts, level, text };
    this.entries.push(entry);
    if (this.entries.length > this.max) this.entries.splice(0, this.entries.length - this.max);
    if (this.echo) {
      const t = new Date(this.now()).toTimeString().slice(0, 8); // 本地时间 HH:MM:SS
      (level === 'error' ? console.error : console.log)(`[${t}] ${level === 'info' ? '' : `${level} `}${text}`);
    }
    if (this.dir) {
      const d = new Date(this.now());
      const p = (n) => String(n).padStart(2, '0');
      const file = path.join(this.dir, `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}.log`);
      if (!this.dirReady) this.dirReady = mkdir(this.dir, { recursive: true, mode: 0o700 }).catch(() => {});
      this.writing = this.writing
        .then(() => this.dirReady)
        .then(() => appendFile(file, `${ts} ${level.toUpperCase()} ${text}\n`, { mode: 0o600 }))
        .catch(() => {});
    }
    return entry;
  }

  info(...p) { return this.log('info', ...p); }
  warn(...p) { return this.log('warn', ...p); }
  error(...p) { return this.log('error', ...p); }

  after(seq = 0) {
    const n = Number(seq) || 0;
    return this.entries.filter((e) => e.seq > n);
  }

  flush() { return this.writing; }
}
