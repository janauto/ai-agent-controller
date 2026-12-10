// AI品胜手柄工作台本机服务：路由与业务。createApp 只返回请求处理函数，不监听端口，方便测试注入假 fetch / 钥匙串 / 投递。
import { readFileSync } from 'node:fs';
import { readFile, readdir, mkdir, chmod } from 'node:fs/promises';
import { homedir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { loadConfig, saveConfig, normalizeConfig, deepMerge, toolById, writeJsonAtomic, configFile } from './config.mjs';
import { createKeyStore, validateKey, scanKeySources, resolveKeySource, extractKeyFromText, last4 } from './secrets.mjs';
import { Store, decodeDataUrl, sniffImage, FILE_RE } from './store.mjs';
import { runTranslate, normalizeLasso, buildEditInstruction } from './translate.mjs';
import {
  chatStream, multimodalGenerate, downloadImage, transcribe, groupModels, createModelCache, DashscopeError,
} from './providers/dashscope.mjs';
import { openSSE } from './providers/sse.mjs';
import { deliver as realDeliver, isDryRun } from './deliver.mjs';
import { pcm16ToWav } from './wav.mjs';
import { HttpError, Logger, sendJson, sendError, readJson, sendFile, safeJoin, errorBody } from './http-util.mjs';

export const APP_NAME = 'daimao-studio';
const HERE = path.dirname(fileURLToPath(import.meta.url));
export const ROOT_DIR = path.resolve(HERE, '..');

function readVersion() {
  try {
    return JSON.parse(readFileSync(path.join(ROOT_DIR, 'package.json'), 'utf8')).version || '1.0.0';
  } catch {
    return '1.0.0';
  }
}
export const APP_VERSION = readVersion();

// 给模型看的路径把家目录写成 ~：提示词会逐字上屏（录屏时不该露出 macOS 用户名），Claude Code 和 shell 都认 ~
export function tildePath(p, home = homedir()) {
  const h = String(home || '').replace(/\/+$/, '');
  const s = String(p || '');
  if (!h) return s;
  if (s === h) return '~';
  return s.startsWith(h + '/') ? '~' + s.slice(h.length) : s;
}

export function defaultDataDir(env = process.env) {
  return env.DAIMAO_HOME ? path.resolve(env.DAIMAO_HOME) : path.join(homedir(), '.daimao-studio');
}

const SOURCE_LABEL = { keychain: '钥匙串', env: '环境变量', memory: '本次运行内存', missing: '没有' };

const str = (v, max = 4000) => (typeof v === 'string' ? v.trim().slice(0, max) : '');
export const PAGE_FRESH_MS = 4000;   // 页面每秒报一次，4 秒没报就当它不在（关了 / 卡了）
export const HELPER_FRESH_MS = 2500; // 助手每半秒报一次心跳

export async function createApp({
  dataDir = defaultDataDir(),
  rootDir = ROOT_DIR,
  publicDir = path.join(rootDir, 'public'),
  samplesDir = path.join(rootDir, 'samples'),
  deps = {},
} = {}) {
  const env = deps.env ?? process.env;
  const fetchImpl = deps.fetch ?? ((...a) => globalThis.fetch(...a));
  const now = deps.now ?? (() => Date.now());
  const home = deps.home ?? homedir();
  const keyStore = deps.keyStore ?? createKeyStore({ exec: deps.exec, env });
  const deliverFn = deps.deliver ?? realDeliver;
  let deliverQueue = Promise.resolve();
  const dryRun = deps.dryRun ?? isDryRun(env);
  const logger = deps.logger ?? new Logger({ dir: path.join(dataDir, 'logs'), echo: !!deps.echo, now });

  await mkdir(dataDir, { recursive: true, mode: 0o700 });
  try { await chmod(dataDir, 0o700); } catch { /* 改不了权限也能用 */ }

  const loaded = await loadConfig(dataDir);
  let config = loaded.config;
  let issues = loaded.issues;
  if (!loaded.existed) await writeJsonAtomic(configFile(dataDir), config);
  if (issues.length) logger.warn(`配置有 ${issues.length} 处问题，已用默认值顶上：${issues.map((i) => `${i.path} ${i.message}`).join('；')}`);

  const store = new Store({ dataDir, now });
  await store.init();
  const models = createModelCache({ fetchImpl, now });
  const inflight = new Set();
  let configQueue = Promise.resolve();

  logger.info(`AI品胜手柄工作台 ${APP_VERSION} 就绪，数据目录 ${dataDir}${dryRun ? '（投递演练模式）' : ''}`);

  // ---------- 小工具 ----------

  async function requireKey() {
    const { key } = await keyStore.read();
    if (!key) throw new DashscopeError('还没有百炼密钥，先在设置里导入', { kind: 'nokey' });
    return key;
  }

  async function keysStatus() {
    return { dashscope: await keyStore.status() };
  }

  // 客户端断开就中止上游请求
  function abortOnClose(res) {
    const ctrl = new AbortController();
    const onClose = () => { if (!res.writableFinished) ctrl.abort(); };
    res.on('close', onClose);
    inflight.add(ctrl);
    return {
      signal: ctrl.signal,
      done() { inflight.delete(ctrl); res.off('close', onClose); },
    };
  }

  function logFailure(what, err) {
    if (err?.kind === 'aborted') { logger.info(`${what}：已取消`); return; }
    const detail = err?.detail ? `（${String(err.detail).slice(0, 300)}）` : '';
    const level = ['empty', 'invalid', 'nokey', 'notfound'].includes(err?.kind) ? 'warn' : 'error';
    logger.log(level, `${what}失败 [${err?.kind || 'internal'}] ${err?.message || err}${detail}`);
  }

  async function tryKeyCheck(apiKey) {
    const t0 = now();
    try {
      const { ids } = await models.list({ baseUrl: config.provider.baseUrl, apiKey, force: true });
      return { ok: true, ms: now() - t0, models: ids.length };
    } catch (err) {
      return { ok: false, ms: now() - t0, error: { message: err.message, kind: err.kind || 'internal' } };
    }
  }

  async function saveKeyAndCheck(rawKey) {
    const v = validateKey(rawKey);
    if (!v.ok) throw new HttpError(400, v.message, { kind: 'invalid' });
    const { warning } = await keyStore.write(v.key);
    models.clear();
    const check = await tryKeyCheck(v.key);
    logger.info(`密钥已更新（尾号 ${last4(v.key)}），试连${check.ok ? `成功 ${check.ms} ms` : `失败：${check.error.message}`}`);
    const out = { ok: true, keys: await keysStatus(), check };
    if (warning) out.warning = warning;
    return out;
  }

  async function saveImageVersion({ sessionId, gen, kind, parentId, prompt, utterance, tag, model, started, lasso, signal }) {
    let img;
    try {
      img = await downloadImage(gen.imageUrl, { fetchImpl, signal });
    } catch (err) {
      // 已经付费的图没下下来：把请求号和（去掉签名的）链接留进日志，方便去控制台补救
      const bare = String(gen.imageUrl || '').split('?')[0];
      err.detail = `${err.detail ? `${err.detail}；` : ''}request_id=${gen.requestId || '无'} url=${bare}`;
      throw err;
    }
    return store.addVersion({ sessionId, buffer: img.buffer, kind, parentId, prompt, utterance, tag, model, ms: now() - started, lasso });
  }

  // ---------- 在场：工作台页面 / 菜单栏助手谁在管手柄 ----------
  // 页面每秒报一次「有没有焦点、有没有接管手柄」，助手每半秒报一次心跳。各自从回包里看对方：
  // 页面有焦点或接管了手柄 → 助手让路；助手在线且页面没焦点、没接管 → 页面让路。只在内存里，重启就清零。
  const presence = { page: null, helper: null };
  const presenceView = () => {
    const t = now();
    const page = presence.page;
    const helper = presence.helper;
    return {
      page: page && t - page.at < PAGE_FRESH_MS
        ? { fresh: true, focused: page.focused, claimed: page.claimed, connected: page.connected }
        : { fresh: false, focused: false, claimed: false, connected: false },
      helper: { online: !!helper && t - helper.at < HELPER_FRESH_MS, version: helper?.version || '' },
    };
  };

  // ---------- 路由 ----------

  const routes = {
    'GET /api/state': async () => ({
      ok: true,
      app: APP_NAME,
      version: APP_VERSION,
      config,
      issues,
      keys: await keysStatus(),
      session: store.session,
      platform: process.platform,
      dataDir,
      dryRun,
    }),

    'POST /api/presence': async (req) => {
      const body = await readJson(req);
      const who = body.who === 'helper' ? 'helper' : body.who === 'page' ? 'page' : '';
      if (!who) throw new HttpError(400, 'who 只能是 page 或 helper', { kind: 'invalid' });
      if (who === 'page') {
        presence.page = { at: now(), focused: body.focused === true, claimed: body.claimed === true, connected: body.connected === true };
      } else {
        const wasOnline = presenceView().helper.online;
        presence.helper = { at: now(), version: str(body.version, 40) };
        if (!wasOnline) logger.info(`菜单栏助手上线${presence.helper.version ? ` ${presence.helper.version}` : ''}`);
      }
      return { ok: true, ...presenceView() };
    },

    'GET /api/presence': async () => ({ ok: true, ...presenceView() }),

    'PUT /api/config': async (req) => {
      const patch = await readJson(req);
      const run = configQueue.then(async () => {
        const before = config.provider.baseUrl;
        const { config: next, issues: nextIssues } = normalizeConfig(deepMerge(config, patch));
        const saved = await saveConfig(dataDir, next);
        config = saved.config;
        issues = nextIssues;
        if (config.provider.baseUrl !== before) models.clear();
        if (issues.length) logger.warn(`配置有 ${issues.length} 处没采用：${issues.map((i) => `${i.path} ${i.message}`).join('；')}`);
        return { ok: true, config, issues };
      });
      configQueue = run.catch(() => {});
      return run;
    },

    'POST /api/keys': async (req) => {
      const body = await readJson(req);
      return saveKeyAndCheck(body.key);
    },

    'DELETE /api/keys': async () => {
      await keyStore.remove();
      models.clear();
      logger.info('已从钥匙串删掉百炼密钥');
      return { ok: true, keys: await keysStatus() };
    },

    'GET /api/keys/sources': async () => {
      const { sources } = await scanKeySources({ env, home, keyStore });
      return { ok: true, sources };
    },

    'POST /api/keys/import': async (req) => {
      const body = await readJson(req);
      let key = '';
      if (typeof body.text === 'string') {
        key = extractKeyFromText(body.text);
        if (!key) throw new HttpError(400, '没在这段文字里找到 DASHSCOPE_API_KEY=… 这一行', { kind: 'invalid' });
      } else if (typeof body.sourceId === 'string' && body.sourceId) {
        key = await resolveKeySource(body.sourceId, { env, home, keyStore });
        if (!key) throw new HttpError(404, '这个来源里没读到密钥（可能已经被删了），刷新列表再试', { kind: 'notfound' });
      } else {
        throw new HttpError(400, '要给 sourceId（选一个来源）或 text（粘贴 .env 内容）', { kind: 'invalid' });
      }
      return saveKeyAndCheck(key);
    },

    'POST /api/check': async () => {
      const { key, source } = await keyStore.read({ fresh: true }); // 自检时重新读一次钥匙串，别用缓存
      const m = config.models;
      const results = {
        key: { ok: !!key, ms: 0, model: '', detail: key ? `${SOURCE_LABEL[source] || source} · 尾号 ${last4(key)}` : '还没有百炼密钥' },
      };
      if (!key) {
        const skip = (model) => ({ ok: false, ms: 0, model, detail: '没有密钥，跳过' });
        Object.assign(results, { models: skip(''), translate: skip(m.translate), image: skip(m.image), edit: skip(m.edit), asr: skip(m.asr) });
        return { ok: false, results };
      }
      let ids = null;
      const t0 = now();
      try {
        ({ ids } = await models.list({ baseUrl: config.provider.baseUrl, apiKey: key, force: true }));
        results.models = { ok: true, ms: now() - t0, model: '', detail: `能用的模型 ${ids.length} 个` };
      } catch (err) {
        results.models = { ok: false, ms: now() - t0, model: '', detail: err.message, kind: err.kind };
      }
      // 翻译真跑一句（几分钱以内）
      const t1 = now();
      try {
        const r = await chatStream({
          baseUrl: config.provider.baseUrl, apiKey: key, model: m.translate, fetchImpl, now, maxTokens: 16, retries: 0,
          messages: [{ role: 'user', content: '只回复两个字：收到' }],
        });
        const reply = r.text.trim().slice(0, 20);
        results.translate = { ok: true, ms: now() - t1, model: m.translate, detail: `首字 ${r.firstMs} ms，回了「${reply}」`, firstMs: r.firstMs };
      } catch (err) {
        results.translate = { ok: false, ms: now() - t1, model: m.translate, detail: err.message, kind: err.kind };
      }
      // 生图 / 改图 / 识别：只核对模型在列表里，不花钱
      for (const [k, model] of [['image', m.image], ['edit', m.edit], ['asr', m.asr]]) {
        if (!ids) results[k] = { ok: false, ms: 0, model, detail: '模型列表没拿到，没法核对' };
        else if (ids.includes(model)) results[k] = { ok: true, ms: 0, model, detail: '模型列表里有' };
        else results[k] = { ok: false, ms: 0, model, level: 'warn', detail: '模型列表里没找到，可能名字写错了或者还没开通（有的模型不在列表里也能用）' };
      }
      // 总体是否可用只看硬条件：密钥、列表、翻译；模型核对只做提醒
      const ok = results.key.ok && results.models.ok && results.translate.ok;
      logger.info(`自检${ok ? '通过' : '没通过'}：${Object.entries(results).map(([k, v]) => `${k}${v.ok ? '✓' : '✗'}`).join(' ')}`);
      return { ok, results };
    },

    'GET /api/models': async () => {
      const key = await requireKey();
      const { ids, cached } = await models.list({ baseUrl: config.provider.baseUrl, apiKey: key });
      return { ok: true, ...groupModels(ids), cached };
    },

    'GET /api/samples': async () => {
      let names = [];
      try { names = (await readdir(samplesDir)).filter((n) => n.endsWith('.wav')).sort(); } catch { names = []; }
      return { ok: true, samples: names.map((name) => ({ name: name.replace(/\.wav$/, ''), url: `/samples/${encodeURIComponent(name)}` })) };
    },

    'POST /api/asr': async (req, res) => {
      const body = await readJson(req);
      let wav;
      try {
        if (typeof body.wavBase64 === 'string' && body.wavBase64) {
          wav = Buffer.from(body.wavBase64.replace(/^data:[^,]*,/, ''), 'base64');
        } else if (typeof body.pcmBase64 === 'string' && body.pcmBase64) {
          const rate = Number(body.sampleRate) || 16000;
          if (!Number.isInteger(rate) || rate < 8000 || rate > 48000) throw new Error('采样率不对');
          const pcm = Buffer.from(body.pcmBase64, 'base64');
          wav = Buffer.from(pcm16ToWav(new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.byteLength), { sampleRate: rate }));
        } else {
          throw new Error('要给 wavBase64 或 pcmBase64');
        }
      } catch (err) {
        throw new HttpError(400, `录音数据不对：${err.message}`, { kind: 'audio' });
      }
      const key = await requireKey();
      const ab = abortOnClose(res);
      try {
        const r = await transcribe({
          baseUrl: config.provider.baseUrl, apiKey: key, model: config.models.asr, wavBytes: wav,
          language: config.asr.language, hotwords: config.asr.hotwords, signal: ab.signal, fetchImpl, now,
        });
        logger.info(`${body.source === 'helper' ? '助手' : ''}听：「${r.text}」 ${r.ms} ms（录音 ${(r.audioMs / 1000).toFixed(1)} 秒）`);
        return { ok: true, text: r.text, ms: r.ms, audioMs: r.audioMs, model: r.model };
      } catch (err) {
        logFailure('语音识别', err);
        throw err;
      } finally {
        ab.done();
      }
    },

    'POST /api/translate': async (req, res) => {
      const body = await readJson(req);
      const utterance = str(body.utterance, 2000);
      if (!utterance) throw new HttpError(400, '没有要翻译的话', { kind: 'invalid' });
      const key = await requireKey();
      // 菜单栏助手在别的软件里说的话：不带工作台会话（作品图、上文），也不记进会话，固定按第 5 档（派给 AI 工具）翻
      const fromHelper = body.source === 'helper';
      const session = fromHelper ? null : store.session;
      const ab = abortOnClose(res);
      const sse = openSSE(res);
      try {
        const done = await runTranslate({
          config, session, apiKey: key, utterance, stage: fromHelper ? 5 : body.stage,
          lasso: fromHelper ? null : body.lasso, baseVersionId: fromHelper ? null : body.baseVersionId,
          imagesDir: fromHelper ? '' : tildePath(store.imagesDir, home), signal: ab.signal, emit: (event, data) => sse.send(event, data), fetchImpl, now,
        });
        const { userMessage, ...doneData } = done;
        if (!fromHelper) await store.addTurn({ sessionId: session.id, utterance, tag: done.tag, text: done.text });
        sse.send('done', doneData);
        logger.info(`${fromHelper ? '助手' : ''}译：「${utterance}」→ [${done.tag}] ${done.text.slice(0, 80)}${done.text.length > 80 ? '…' : ''}（首字 ${done.firstMs} ms，全文 ${done.ms} ms${done.target ? `，派给 ${done.target}` : ''}）`);
      } catch (err) {
        logFailure('翻译', err);
        if (err?.kind !== 'aborted') sse.send('error', errorBody(err).error);
      } finally {
        ab.done();
        sse.end();
      }
      return undefined; // 已经自己写完响应
    },

    'POST /api/generate': async (req, res) => {
      const body = await readJson(req);
      const prompt = str(body.prompt, 3000);
      if (!prompt) throw new HttpError(400, '提示词是空的，先说一句话', { kind: 'invalid' });
      const key = await requireKey();
      const session = store.session;
      const parentId = session.currentId;
      const ab = abortOnClose(res);
      const started = now();
      try {
        const gen = await multimodalGenerate({
          baseUrl: config.provider.baseUrl, apiKey: key, model: config.models.image, fetchImpl, now, signal: ab.signal,
          content: [{ text: prompt }],
          parameters: { n: 1, size: config.image.size, watermark: false, prompt_extend: false },
        });
        const version = await saveImageVersion({
          sessionId: session.id, gen, kind: 'generate', parentId, prompt, utterance: str(body.utterance, 2000),
          tag: str(body.tag, 10) || '生成', model: config.models.image, started, lasso: null, signal: ab.signal,
        });
        logger.info(`生图完成 ${version.id}（${version.width}×${version.height}，${version.ms} ms）`);
        return { ok: true, version };
      } catch (err) {
        logFailure('生图', err);
        throw err;
      } finally {
        ab.done();
      }
    },

    'POST /api/edit': async (req, res) => {
      const body = await readJson(req);
      const instruction = str(body.instruction, 3000);
      if (!instruction) throw new HttpError(400, '改图指令是空的', { kind: 'invalid' });
      const session = store.session;
      const base = session.versions.find((v) => v.id === body.baseVersionId);
      if (!base) throw new HttpError(404, '要改的那一版找不到了，先选一张作品图', { kind: 'notfound' });
      let inputImage;
      const marked = typeof body.markedImage === 'string' && body.markedImage ? decodeDataUrl(body.markedImage) : null;
      if (body.markedImage && !marked) throw new HttpError(400, '圈选标记图的格式不对', { kind: 'invalid' });
      if (marked) {
        inputImage = `data:${marked.mime};base64,${marked.buffer.toString('base64')}`;
      } else {
        const file = store.versionFile(base);
        let buf;
        try { buf = await readFile(file); } catch { throw new HttpError(404, '这一版的图片文件不见了', { kind: 'notfound' }); }
        const info = sniffImage(buf);
        if (!info) throw new HttpError(400, '这一版的图片格式认不出来', { kind: 'invalid' });
        inputImage = `data:${info.mime};base64,${buf.toString('base64')}`;
      }
      const lasso = normalizeLasso(body.lasso);
      const finalText = buildEditInstruction(instruction, { marked: !!marked && !!lasso, lasso });
      const key = await requireKey();
      const ab = abortOnClose(res);
      const started = now();
      try {
        const gen = await multimodalGenerate({
          baseUrl: config.provider.baseUrl, apiKey: key, model: config.models.edit, fetchImpl, now, signal: ab.signal,
          content: [{ image: inputImage }, { text: finalText }],
          parameters: { n: 1, watermark: false, prompt_extend: false },
        });
        const version = await saveImageVersion({
          sessionId: session.id, gen, kind: 'edit', parentId: base.id, prompt: instruction, utterance: str(body.utterance, 2000),
          tag: '修改', model: config.models.edit, started, lasso, signal: ab.signal,
        });
        logger.info(`改图完成 ${version.id}（基于 ${base.id}${marked ? '，带圈选标记' : lasso ? '，按圈选范围' : ''}，${version.ms} ms）`);
        return { ok: true, version };
      } catch (err) {
        logFailure('改图', err);
        throw err;
      } finally {
        ab.done();
      }
    },

    'POST /api/import-image': async (req) => {
      const body = await readJson(req);
      const decoded = typeof body.dataUrl === 'string' ? decodeDataUrl(body.dataUrl) : null;
      if (!decoded) throw new HttpError(400, '这张图认不出来（只认 PNG / JPEG / WebP / GIF）', { kind: 'invalid' });
      const session = store.session;
      const version = await store.addVersion({
        sessionId: session.id, buffer: decoded.buffer, kind: 'import', parentId: session.currentId, name: str(body.name, 120),
      });
      const updated = await store.setCurrent(version.id);
      logger.info(`导入作品图 ${version.id}（${version.width}×${version.height}）`);
      return { ok: true, version, session: updated };
    },

    'POST /api/session/current': async (req) => {
      const body = await readJson(req);
      const id = body.versionId === null || body.versionId === '' ? null : body.versionId;
      if (id !== null && typeof id !== 'string') throw new HttpError(400, 'versionId 不对', { kind: 'invalid' });
      const session = await store.setCurrent(id);
      if (!session) throw new HttpError(404, '这个版本找不到了', { kind: 'notfound' });
      return { ok: true, session };
    },

    'POST /api/session/new': async () => ({ ok: true, session: await store.newSession() }),

    'GET /api/sessions': async () => ({ ok: true, sessions: await store.listSessions(50) }),

    'POST /api/session/open': async (req) => {
      const body = await readJson(req);
      const session = await store.openSession(body.id);
      if (!session) throw new HttpError(404, '这个会话找不到了', { kind: 'notfound' });
      return { ok: true, session };
    },

    'POST /api/deliver': async (req, res) => {
      const body = await readJson(req);
      const tool = toolById(config, body.toolId);
      if (!tool) throw new HttpError(404, '找不到这个工具，去设置里看看', { kind: 'notfound' });
      if (!tool.enabled) throw new HttpError(400, `「${tool.name}」已经停用了`, { kind: 'invalid' });
      if (tool.kind !== 'desktop') throw new HttpError(400, `「${tool.name}」直接在工作台里出图，不用投递`, { kind: 'invalid' });
      const text = typeof body.text === 'string' ? body.text.slice(0, 20000) : '';
      if (!text.trim()) throw new HttpError(400, '没有要投递的文字', { kind: 'invalid' });
      // 前端取消（断开连接）就中止；同一时间只投一件，免得两次投递抢剪贴板和键盘
      const ab = abortOnClose(res);
      const run = deliverQueue.then(() => deliverFn(tool, text, {
        send: body.send, dryRun, signal: ab.signal, ...(deps.deliverExec ? { exec: deps.deliverExec } : {}),
      }));
      deliverQueue = run.catch(() => {});
      try {
        const r = await run;
        logger.info(`派给 ${tool.name}：${r.steps.join(' → ')}`);
        return { ok: true, steps: r.steps, dryRun: !!r.dryRun };
      } catch (err) {
        const e = err instanceof HttpError ? err : Object.assign(new Error(err.message), { kind: err.kind === 'aborted' ? 'aborted' : 'deliver', step: err.step || 'deliver', detail: err.detail });
        logFailure(`投递到 ${tool.name}`, e);
        throw e;
      } finally {
        ab.done();
      }
    },

    'GET /api/log': async (req, res, url) => ({ ok: true, entries: logger.after(url.searchParams.get('after')) }),
  };

  // ---------- 安全检查 ----------

  function checkHostAndOrigin(req) {
    const port = req.socket.localPort;
    const host = String(req.headers.host || '').toLowerCase();
    if (host !== `127.0.0.1:${port}` && host !== `localhost:${port}`) {
      throw new HttpError(403, '只接受本机地址访问（Host 不对）', { kind: 'forbidden' });
    }
    const origin = req.headers.origin;
    if (req.method !== 'GET' && req.method !== 'HEAD' && origin !== undefined) {
      if (String(origin).toLowerCase() !== `http://${host}`) {
        throw new HttpError(403, '别的网页不能调用AI品胜手柄工作台的接口', { kind: 'forbidden' });
      }
    }
  }

  // ---------- 总入口 ----------

  async function handler(req, res) {
    const started = now();
    let url;
    try {
      url = new URL(req.url || '/', 'http://127.0.0.1');
    } catch {
      sendError(res, new HttpError(400, '地址不对', { kind: 'invalid' }));
      return;
    }
    const p = url.pathname;
    const isApi = p.startsWith('/api/');
    if (isApi && p !== '/api/log') {
      res.on('finish', () => {
        if (res.statusCode >= 400) logger.warn(`${req.method} ${p} ${res.statusCode} ${now() - started} ms`);
      });
    }
    try {
      checkHostAndOrigin(req);
      if (isApi) {
        const route = routes[`${req.method} ${p}`];
        if (!route) {
          const exists = Object.keys(routes).some((k) => k.endsWith(` ${p}`));
          throw exists
            ? new HttpError(405, '这个接口不支持这种请求方式', { kind: 'method' })
            : new HttpError(404, '没有这个接口', { kind: 'notfound' });
        }
        const out = await route(req, res, url);
        if (out !== undefined && !res.headersSent) sendJson(res, 200, out);
        return;
      }
      if (req.method !== 'GET' && req.method !== 'HEAD') throw new HttpError(405, '只支持 GET', { kind: 'method' });
      if (p.startsWith('/files/')) {
        const name = decodeURIComponent(p.slice('/files/'.length));
        const file = FILE_RE.test(name) ? store.imagePath(name) : null;
        if (file && await sendFile(req, res, file, { cacheControl: 'private, max-age=31536000, immutable' })) return;
        throw new HttpError(404, '图片找不到了', { kind: 'notfound' });
      }
      if (p.startsWith('/samples/')) {
        const name = p.slice('/samples/'.length);
        const file = name.toLowerCase().endsWith('.wav') && !name.includes('/') ? safeJoin(samplesDir, name) : null;
        if (file && await sendFile(req, res, file, { contentType: 'audio/wav', cacheControl: 'no-cache' })) return;
        throw new HttpError(404, '示例语音找不到', { kind: 'notfound' });
      }
      const rel = p === '/' ? '/index.html' : p;
      const file = safeJoin(publicDir, rel);
      if (file && await sendFile(req, res, file, { cacheControl: 'no-cache' })) return;
      throw new HttpError(404, '页面找不到', { kind: 'notfound' });
    } catch (err) {
      if (!(err instanceof HttpError) && !err?.kind) {
        logger.error(`${req.method} ${p} 内部错误：${err?.stack || err}`);
        err = Object.assign(err instanceof Error ? err : new Error(String(err)), { kind: 'internal' });
      }
      if (res.headersSent) { if (!res.writableEnded) res.end(); return; }
      if (!isApi && err.status === 404) {
        res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8', 'X-Content-Type-Options': 'nosniff' });
        res.end('找不到');
        return;
      }
      sendError(res, err);
    }
  }

  return {
    handler,
    store,
    logger,
    keyStore,
    get config() { return config; },
    get issues() { return issues; },
    dataDir,
    // 退出前：中止所有进行中的上游请求，把日志写完
    async close() {
      for (const c of inflight) c.abort();
      inflight.clear();
      await logger.flush();
    },
  };
}

