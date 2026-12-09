// 会话与版本：每次改动原子写 sessions/<id>.json；图片落盘 images/<versionId>.<ext>。
// 启动时打开最近一次会话，没有就新建。
import { mkdir, readdir, readFile, writeFile, rename, unlink } from 'node:fs/promises';
import { randomBytes } from 'node:crypto';
import path from 'node:path';
import { writeJsonAtomic } from './config.mjs';

export const MAX_TURNS = 20;
export const ID_RE = /^[a-z0-9-]{4,64}$/;
export const FILE_RE = /^[a-z0-9-]{4,64}\.(png|jpg|webp|gif)$/;

// ---------- 图片头：只读宽高，不解码 ----------

const MIME_BY_EXT = { png: 'image/png', jpg: 'image/jpeg', webp: 'image/webp', gif: 'image/gif' };
export const mimeForExt = (ext) => MIME_BY_EXT[ext] || 'application/octet-stream';

export function sniffImage(buf) {
  if (!buf || buf.length < 12) return null;
  // PNG：8 字节签名 + IHDR，宽高在 16 / 20
  if (buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47) {
    if (buf.length < 24) return null;
    return { ext: 'png', mime: 'image/png', width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
  }
  // JPEG：扫 SOFn 段
  if (buf[0] === 0xff && buf[1] === 0xd8) {
    let off = 2;
    while (off + 9 < buf.length) {
      if (buf[off] !== 0xff) { off += 1; continue; }
      const marker = buf[off + 1];
      if (marker === 0xff) { off += 1; continue; }
      if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) { off += 2; continue; }
      const len = buf.readUInt16BE(off + 2);
      const isSof = marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc;
      if (isSof) {
        return { ext: 'jpg', mime: 'image/jpeg', width: buf.readUInt16BE(off + 7), height: buf.readUInt16BE(off + 5) };
      }
      if (marker === 0xd9 || marker === 0xda) break;
      off += 2 + len;
    }
    return { ext: 'jpg', mime: 'image/jpeg', width: 0, height: 0 };
  }
  // WebP：RIFF....WEBP + VP8 / VP8L / VP8X
  if (buf.toString('ascii', 0, 4) === 'RIFF' && buf.toString('ascii', 8, 12) === 'WEBP' && buf.length >= 30) {
    const chunk = buf.toString('ascii', 12, 16);
    if (chunk === 'VP8 ') return { ext: 'webp', mime: 'image/webp', width: buf.readUInt16LE(26) & 0x3fff, height: buf.readUInt16LE(28) & 0x3fff };
    if (chunk === 'VP8L') {
      const b = buf.readUInt32LE(21);
      return { ext: 'webp', mime: 'image/webp', width: (b & 0x3fff) + 1, height: ((b >> 14) & 0x3fff) + 1 };
    }
    if (chunk === 'VP8X') {
      return { ext: 'webp', mime: 'image/webp', width: buf.readUIntLE(24, 3) + 1, height: buf.readUIntLE(27, 3) + 1 };
    }
    return { ext: 'webp', mime: 'image/webp', width: 0, height: 0 };
  }
  // GIF
  if (buf.toString('ascii', 0, 4) === 'GIF8') {
    return { ext: 'gif', mime: 'image/gif', width: buf.readUInt16LE(6), height: buf.readUInt16LE(8) };
  }
  return null;
}

// data:image/png;base64,... → { buffer, ...sniff }
export function decodeDataUrl(dataUrl) {
  const m = /^data:([a-z0-9.+/-]+)?(;[^,]*)?,/i.exec(String(dataUrl || ''));
  if (!m) return null;
  const isBase64 = /;base64/i.test(m[2] || '');
  const payload = String(dataUrl).slice(m[0].length);
  const buffer = isBase64 ? Buffer.from(payload, 'base64') : Buffer.from(decodeURIComponent(payload), 'utf8');
  const info = sniffImage(buffer);
  if (!info) return null;
  return { buffer, ...info };
}

// ---------- id ----------

function stamp(d = new Date()) {
  const p = (n, w = 2) => String(n).padStart(w, '0');
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}
export function newId(prefix, now = Date.now()) {
  return `${prefix}-${stamp(new Date(now))}-${randomBytes(3).toString('hex')}`;
}

// ---------- Store ----------

export class Store {
  constructor({ dataDir, now = () => Date.now() }) {
    this.dataDir = dataDir;
    this.sessionsDir = path.join(dataDir, 'sessions');
    this.imagesDir = path.join(dataDir, 'images');
    this.now = now;
    this.session = null;
    this.queue = Promise.resolve();
  }

  async init() {
    await mkdir(this.sessionsDir, { recursive: true, mode: 0o700 });
    await mkdir(this.imagesDir, { recursive: true, mode: 0o700 });
    const list = await this.readAll();
    if (list.length) this.session = list[0];
    else this.session = await this.createSession();
    return this.session;
  }

  // 同一时间只写一次，避免两次改动交错把文件写坏
  serial(fn) {
    const run = this.queue.then(fn, fn);
    this.queue = run.catch(() => {});
    return run;
  }

  sessionFile(id) { return path.join(this.sessionsDir, `${id}.json`); }

  async save(session) {
    session.updatedAt = new Date(this.now()).toISOString();
    await writeJsonAtomic(this.sessionFile(session.id), session);
  }

  blankSession() {
    const iso = new Date(this.now()).toISOString();
    return { id: newId('s', this.now()), createdAt: iso, updatedAt: iso, currentId: null, versions: [], turns: [] };
  }

  async createSession() {
    const s = this.blankSession();
    await this.save(s);
    return s;
  }

  static sanitize(raw) {
    if (!raw || typeof raw !== 'object' || !ID_RE.test(String(raw.id || ''))) return null;
    const versions = Array.isArray(raw.versions) ? raw.versions.filter((v) => v && ID_RE.test(String(v.id || ''))) : [];
    const ids = new Set(versions.map((v) => v.id));
    return {
      id: raw.id,
      createdAt: String(raw.createdAt || ''),
      updatedAt: String(raw.updatedAt || raw.createdAt || ''),
      currentId: ids.has(raw.currentId) ? raw.currentId : null,
      versions,
      turns: Array.isArray(raw.turns) ? raw.turns.slice(-MAX_TURNS) : [],
    };
  }

  async readSession(id) {
    if (!ID_RE.test(String(id || ''))) return null;
    try {
      return Store.sanitize(JSON.parse(await readFile(this.sessionFile(id), 'utf8')));
    } catch {
      return null;
    }
  }

  // 全部会话，按最近改动倒序
  async readAll() {
    let names = [];
    try {
      names = (await readdir(this.sessionsDir)).filter((n) => n.endsWith('.json') && !n.startsWith('.'));
    } catch {
      return [];
    }
    const list = [];
    for (const n of names) {
      const s = await this.readSession(n.slice(0, -5));
      if (s) list.push(s);
    }
    list.sort((a, b) => String(b.updatedAt).localeCompare(String(a.updatedAt)));
    return list;
  }

  static isEmpty(s) {
    return !s.versions.length && !s.turns.length;
  }

  static summary(s) {
    const cover = s.versions.find((v) => v.id === s.currentId) || s.versions[s.versions.length - 1] || null;
    return { id: s.id, createdAt: s.createdAt, updatedAt: s.updatedAt, versions: s.versions.length, cover: cover ? cover.url : null };
  }

  async listSessions(limit = 50) {
    const all = await this.readAll();
    // 空会话不列出来（当前这个除外），免得历史里一堆空白
    return all.filter((s) => !Store.isEmpty(s) || s.id === this.session?.id).slice(0, limit).map(Store.summary);
  }

  newSession() {
    return this.serial(async () => {
      if (this.session && Store.isEmpty(this.session)) return this.session; // 已经是空白会话就不再新建
      this.session = await this.createSession();
      return this.session;
    });
  }

  openSession(id) {
    return this.serial(async () => {
      const s = await this.readSession(id);
      if (!s) return null;
      this.session = s;
      return s;
    });
  }

  getVersion(id) {
    return this.session?.versions.find((v) => v.id === id) || null;
  }

  versionIndex(id) {
    return this.session ? this.session.versions.findIndex((v) => v.id === id) : -1;
  }

  imagePath(fileName) {
    if (!FILE_RE.test(fileName)) return null;
    return path.join(this.imagesDir, fileName);
  }

  versionFile(version) {
    const name = String(version?.url || '').replace(/^\/files\//, '');
    return this.imagePath(name);
  }

  // 找到要改的会话：默认当前；请求过程中用户切了会话，就写回发起请求的那个
  async target(sessionId) {
    if (!sessionId || sessionId === this.session?.id) return this.session;
    const s = await this.readSession(sessionId);
    if (!s) {
      const err = new Error('这个会话已经不在了');
      err.kind = 'notfound';
      throw err;
    }
    return s;
  }

  // 写图片 + 记一版
  addVersion({ sessionId = null, buffer, kind, parentId = null, prompt = '', utterance = '', tag = '', model = '', ms = 0, lasso = null, name = '' }) {
    return this.serial(async () => {
      const info = sniffImage(buffer);
      if (!info) {
        const err = new Error('看不懂这张图的格式（只认 PNG / JPEG / WebP / GIF）');
        err.kind = 'invalid';
        throw err;
      }
      const session = await this.target(sessionId);
      const id = newId('v', this.now());
      const fileName = `${id}.${info.ext}`;
      const file = path.join(this.imagesDir, fileName);
      const tmp = `${file}.${process.pid}.tmp`;
      await writeFile(tmp, buffer, { mode: 0o600 });
      await rename(tmp, file);
      const version = {
        id,
        parentId: parentId && session.versions.some((v) => v.id === parentId) ? parentId : null,
        kind,
        prompt: String(prompt || ''),
        utterance: String(utterance || ''),
        tag: String(tag || ''),
        model: String(model || ''),
        ms: Math.max(0, Math.round(Number(ms) || 0)),
        createdAt: new Date(this.now()).toISOString(),
        url: `/files/${fileName}`,
        width: info.width,
        height: info.height,
        lasso: lasso || null,
      };
      if (name) version.name = String(name).slice(0, 120);
      session.versions.push(version);
      try {
        await this.save(session);
      } catch (err) {
        session.versions.pop();
        try { await unlink(file); } catch { /* 删不掉就留着 */ }
        throw err;
      }
      return version;
    });
  }

  // versionId 为 null 表示「没有作品图」（撤销到最开始）
  setCurrent(versionId) {
    return this.serial(async () => {
      const session = this.session;
      if (versionId !== null && !session.versions.some((v) => v.id === versionId)) return null;
      session.currentId = versionId;
      await this.save(session);
      return session;
    });
  }

  addTurn({ sessionId = null, ts, utterance, tag, text }) {
    return this.serial(async () => {
      const session = await this.target(sessionId);
      session.turns.push({
        ts: ts || new Date(this.now()).toISOString(),
        utterance: String(utterance || ''),
        tag: String(tag || ''),
        text: String(text || ''),
      });
      if (session.turns.length > MAX_TURNS) session.turns = session.turns.slice(-MAX_TURNS);
      await this.save(session);
      return session;
    });
  }
}
