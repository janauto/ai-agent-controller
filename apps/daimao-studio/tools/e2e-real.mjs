#!/usr/bin/env node
// 真实接口端到端（会花钱，只在人手动运行时调用；单测不会跑它）：
//   node tools/e2e-real.mjs --env-file ~/.config/xxx/dashscope.env [--keychain] [--clean]
// 做的事：用临时数据目录起服务（随机端口，投递只演练）→ 把 --env-file 的文本原样 POST 给 /api/keys/import →
// 自检 → 示例语音识别 → 翻译 → 生图 → 补充一句 → 改图 → 圈选改图 → 投递演练 → 会话核对。
// 每步打印耗时与摘要，最后打印汇总表；有失败就以非 0 退出。输出里绝不出现密钥。
import { spawn } from 'node:child_process';
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseSSE } from '../server/providers/sse.mjs';
import { extractKeyFromText, redact as redactSk } from '../server/secrets.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SAMPLES = path.join(ROOT, 'samples');

const USAGE = `用法：node tools/e2e-real.mjs --env-file <含 DASHSCOPE_API_KEY= 的文件> [选项]
  --keychain   真的写进钥匙串（会覆盖本应用已存的密钥）；默认只放服务内存，不碰钥匙串
  --clean      跑完删掉临时数据目录（默认保留，方便看生成的图）
  --port <n>   指定端口（默认随机）
  --base-url <网址>  百炼接口地址（默认 https://dashscope.aliyuncs.com；专属域名或本地假服务用）
注意：这个脚本会真实调用百炼接口（几毛钱以内），只在你想验证整条链路时运行。`;

function parseArgs(argv) {
  const o = { envFile: '', keychain: false, clean: false, port: 0, baseUrl: '', help: false, errors: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === '--env-file') o.envFile = argv[++i] || '';
    else if (a.startsWith('--env-file=')) o.envFile = a.slice('--env-file='.length);
    else if (a === '--keychain') o.keychain = true;
    else if (a === '--clean') o.clean = true;
    else if (a === '--port') o.port = Number(argv[++i]);
    else if (a === '--base-url') o.baseUrl = argv[++i] || '';
    else if (a === '-h' || a === '--help') o.help = true;
    else o.errors.push(`不认识的参数：${a}`);
  }
  if (!o.help && !o.envFile) o.errors.push('缺少 --env-file <路径>');
  if (!Number.isInteger(o.port) || o.port < 0 || o.port > 65535) o.errors.push('--port 不对');
  return o;
}

// ---------- 输出脱敏 ----------
let secret = '';
const redact = (s) => {
  let out = redactSk(String(s ?? ''));
  if (secret && out.includes(secret)) out = out.split(secret).join('***');
  return out;
};
const say = (...parts) => console.log(redact(parts.join(' ')));
const short = (s, n = 48) => {
  const t = String(s ?? '').replace(/\s+/g, ' ').trim();
  return t.length > n ? `${t.slice(0, n)}…` : t;
};

// ---------- 起服务 ----------
async function startServer({ dataDir, port, keychain }) {
  const env = { ...process.env, DAIMAO_HOME: dataDir, DAIMAO_DRY_RUN: '1' };
  delete env.DASHSCOPE_API_KEY; // 只用 --env-file 导入的那把钥匙
  delete env.DAIMAO_PORT;
  if (keychain) delete env.DAIMAO_KEYSTORE; else env.DAIMAO_KEYSTORE = 'memory';
  const child = spawn(process.execPath, [path.join(ROOT, 'server', 'main.mjs'), '--port', String(port), '--data-dir', dataDir], {
    env, stdio: ['ignore', 'pipe', 'pipe'],
  });
  const lines = [];
  const url = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('服务 15 秒内没起来')), 15000);
    let buf = '';
    const onData = (c) => {
      buf += c.toString('utf8');
      let i;
      while ((i = buf.indexOf('\n')) !== -1) {
        const line = buf.slice(0, i);
        buf = buf.slice(i + 1);
        lines.push(line);
        if (lines.length > 400) lines.shift();
        const m = /(http:\/\/127\.0\.0\.1:\d+)\//.exec(line);
        if (m && /已启动/.test(line)) { clearTimeout(timer); resolve(m[1]); }
      }
    };
    child.stdout.on('data', onData);
    child.stderr.on('data', onData);
    child.on('exit', (code) => { clearTimeout(timer); reject(new Error(`服务提前退出了（退出码 ${code}）`)); });
  });
  child.removeAllListeners('exit');
  return { child, url, lines };
}

async function stopServer(child) {
  if (!child || child.exitCode !== null) return;
  child.kill('SIGTERM');
  await new Promise((resolve) => {
    const t = setTimeout(() => { child.kill('SIGKILL'); resolve(); }, 4000);
    child.on('exit', () => { clearTimeout(t); resolve(); });
  });
}

// ---------- 调接口 ----------
let BASE = '';
async function call(method, p, body, { timeoutMs = 200000 } = {}) {
  const res = await fetch(BASE + p, {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(timeoutMs),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || !data || data.ok === false) {
    const e = data?.error;
    throw new Error(e ? `[${e.kind}] ${e.message}` : `HTTP ${res.status}`);
  }
  return data;
}

async function translate(body) {
  const res = await fetch(`${BASE}/api/translate`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(60000),
  });
  if (!(res.headers.get('content-type') || '').includes('text/event-stream')) {
    const data = await res.json().catch(() => null);
    throw new Error(data?.error ? `[${data.error.kind}] ${data.error.message}` : `HTTP ${res.status}`);
  }
  const order = [];
  let done = null;
  let failure = null;
  for await (const evt of parseSSE(res.body)) {
    order.push(evt.event);
    const d = JSON.parse(evt.data || 'null');
    if (evt.event === 'done') done = d;
    if (evt.event === 'error') failure = d;
  }
  if (failure) throw new Error(`[${failure.kind}] ${failure.message}`);
  if (!done) throw new Error('没收到 done 事件');
  if (order[0] !== 'tag') throw new Error(`第一个事件应该是 tag，实际是 ${order[0]}`);
  return { ...done, deltas: order.filter((e) => e === 'delta').length };
}

async function wavBase64(name) {
  return (await readFile(path.join(SAMPLES, name))).toString('base64');
}

// ---------- 步骤框架 ----------
const results = [];
async function step(name, fn, { critical = false } = {}) {
  const idx = results.length + 1;
  const started = Date.now();
  const r = { idx, name, status: 'ok', ms: 0, summary: '', warn: '' };
  try {
    const out = await fn(r);
    r.summary = typeof out === 'string' ? out : (out?.summary ?? '');
  } catch (err) {
    r.status = 'fail';
    r.summary = err.message;
  }
  r.ms = Date.now() - started;
  if (r.status === 'ok' && r.warn) r.status = 'warn';
  results.push(r);
  const mark = { ok: '✓', warn: '!', fail: '✗' }[r.status];
  say(`${mark} ${String(idx).padStart(2)}. ${name} · ${r.ms} ms · ${r.summary}${r.warn ? `（注意：${r.warn}）` : ''}`);
  if (r.status === 'fail' && critical) throw new Error(`关键步骤「${name}」失败，后面的不跑了`);
  return r;
}

function printTable() {
  const width = (s) => [...String(s)].reduce((n, ch) => n + (/[⺀-￿]/.test(ch) ? 2 : 1), 0);
  const pad = (s, w) => `${s}${' '.repeat(Math.max(0, w - width(s)))}`;
  const rows = results.map((r) => [String(r.idx), r.name, { ok: '通过', warn: '注意', fail: '失败' }[r.status], `${r.ms} ms`, short(r.summary, 70)]);
  const head = ['#', '步骤', '结果', '耗时', '摘要'];
  const widths = head.map((h, i) => Math.max(width(h), ...rows.map((row) => width(row[i]))));
  const line = (cells) => cells.map((c, i) => pad(c, widths[i])).join(' │ ');
  say('');
  say(line(head));
  say(widths.map((w) => '─'.repeat(w)).join('─┼─'));
  for (const row of rows) say(line(row));
}

// ---------- 主流程 ----------
async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help) { console.log(USAGE); return 0; }
  if (opts.errors.length) { console.error(`${opts.errors.join('\n')}\n\n${USAGE}`); return 2; }

  let envText;
  try {
    envText = await readFile(path.resolve(opts.envFile.replace(/^~(?=\/)/, process.env.HOME || '~')), 'utf8');
  } catch (err) {
    console.error(`读不了 --env-file：${err.code || err.message}`);
    return 2;
  }
  secret = extractKeyFromText(envText); // 只用来给输出打码，绝不打印
  if (!secret) { console.error('这个文件里没找到 DASHSCOPE_API_KEY=… 这一行'); return 2; }

  const dataDir = await mkdtemp(path.join(tmpdir(), 'daimao-e2e-'));
  say(`临时数据目录：${dataDir}`);
  say(`密钥存放：${opts.keychain ? '钥匙串（daimao-studio）' : '只放服务内存（不碰钥匙串）'}；投递：只演练`);
  if (opts.baseUrl) {
    await writeFile(path.join(dataDir, 'config.json'), JSON.stringify({ provider: { baseUrl: opts.baseUrl } }), { mode: 0o600 });
    say(`接口地址：${opts.baseUrl}`);
  }
  let server = null;
  let startError = '';
  const ctx = {};
  try {
    server = await startServer({ dataDir, port: opts.port, keychain: opts.keychain });
    BASE = server.url;
    say(`服务地址：${BASE}/`);
    say('');

    await step('导入密钥', async () => {
      const r = await call('POST', '/api/keys/import', { text: envText });
      if (!r.check?.ok) throw new Error(`试连失败：${r.check?.error?.message || '未知原因'}`);
      return `来源：${r.keys.dashscope.source}，试连 ${r.check.ms} ms，能用的模型 ${r.check.models} 个`;
    }, { critical: true });

    await step('自检 /api/check', async (s) => {
      const r = await call('POST', '/api/check', {}, { timeoutMs: 60000 });
      const items = Object.entries(r.results).map(([k, v]) => `${k}${v.ok ? '✓' : (v.level === 'warn' ? '!' : '✗')}`).join(' ');
      const warns = Object.entries(r.results).filter(([, v]) => !v.ok).map(([k, v]) => `${k}：${v.detail}`);
      if (!r.ok) throw new Error(`${items}；${warns.join('；')}`);
      if (warns.length) s.warn = warns.join('；');
      return `${items}；翻译${r.results.translate.detail}`;
    });

    const asr = async (file) => {
      const r = await call('POST', '/api/asr', { wavBase64: await wavBase64(file) }, { timeoutMs: 60000 });
      ctx.lastAsr = r.text;
      return `「${r.text}」 识别 ${r.ms} ms（录音 ${(r.audioMs / 1000).toFixed(1)} 秒）`;
    };
    const utter = (fallback) => ctx.lastAsr || fallback;

    // 档 1：第一次造物
    ctx.lastAsr = '';
    await step('识别 samples/01', () => asr('01-五彩斑斓的黑.wav'));
    await step('翻译（档 1）', async (s) => {
      const t = await translate({ utterance: utter('帮我把背景改成五彩斑斓的黑'), stage: 1 });
      ctx.t1 = t;
      if (t.tag !== '生成') s.warn = `期望标签「生成」，实际「${t.tag}」`;
      return `[${t.tag}] ${short(t.text, 40)}（首字 ${t.firstMs} ms，全文 ${t.ms} ms，${t.deltas} 段）`;
    }, { critical: true });

    await step('生图 /api/generate', async () => {
      const r = await call('POST', '/api/generate', { prompt: ctx.t1.text, utterance: utter(''), tag: ctx.t1.tag });
      ctx.v1 = r.version;
      await call('POST', '/api/session/current', { versionId: r.version.id });
      return `v1 ${r.version.width}×${r.version.height}，${r.version.ms} ms → ${path.join(dataDir, 'images', path.basename(r.version.url))}`;
    }, { critical: true });

    // 档 2：派活（只翻译，验证标签与目标）
    ctx.lastAsr = '';
    await step('识别 samples/02', () => asr('02-派活.wav'));
    await step('翻译（档 2，派活）', async (s) => {
      const t = await translate({ utterance: utter('把刚才的提示词交给我设置的生图软件，生成一张图'), stage: 2, baseVersionId: ctx.v1.id });
      if (t.tag !== '派活') s.warn = `期望标签「派活」，实际「${t.tag}」`;
      else if (t.target !== 'image-api') s.warn = `期望派给 image-api，实际 ${t.target}`;
      return `[${t.tag}] ${short(t.text, 30)} → 派给 ${t.target || '（无）'}（${t.ms} ms）`;
    });

    // 档 4：补充两句 → 在上一版上改
    ctx.lastAsr = '';
    await step('识别 samples/04', () => asr('04-补充两句.wav'));
    await step('翻译（档 4，补充）', async (s) => {
      const t = await translate({ utterance: utter('我再简单补充两句，整体不错，再高级一点就好了'), stage: 4, baseVersionId: ctx.v1.id });
      ctx.t4 = t;
      if (t.tag !== '修改') s.warn = `期望标签「修改」，实际「${t.tag}」`;
      return `[${t.tag}] ${short(t.text, 40)}（首字 ${t.firstMs} ms，全文 ${t.ms} ms）`;
    }, { critical: true });

    await step('改图（无圈选）/api/edit', async () => {
      const r = await call('POST', '/api/edit', { baseVersionId: ctx.v1.id, instruction: ctx.t4.text, utterance: utter('') });
      ctx.v2 = r.version;
      await call('POST', '/api/session/current', { versionId: r.version.id });
      return `v2 ${r.version.width}×${r.version.height}，${r.version.ms} ms → ${path.join(dataDir, 'images', path.basename(r.version.url))}`;
    }, { critical: true });

    // 档 4：圈选放大（没有图像库，不画红圈，只给 bbox，验证接口通）
    const lasso = { bbox: { x: 0.35, y: 0.35, w: 0.3, h: 0.3 }, area: 0.07 };
    ctx.lastAsr = '';
    await step('识别 samples/03', () => asr('03-圈选放大.wav'));
    await step('翻译（档 4，带圈选）', async (s) => {
      const t = await translate({ utterance: utter('把这个放大一点'), stage: 4, lasso, baseVersionId: ctx.v2.id });
      ctx.t5 = t;
      if (t.tag !== '修改') s.warn = `期望标签「修改」，实际「${t.tag}」`;
      return `[${t.tag}] ${short(t.text, 40)}（${t.ms} ms）`;
    });
    await step('圈选改图（只给范围）/api/edit', async () => {
      const instruction = ctx.t5?.tag === '修改' && ctx.t5.text ? ctx.t5.text : '把圈选区域内的主体放大一点';
      const r = await call('POST', '/api/edit', { baseVersionId: ctx.v2.id, instruction, utterance: utter(''), lasso });
      ctx.v3 = r.version;
      return `v3 ${r.version.width}×${r.version.height}，${r.version.ms} ms → ${path.join(dataDir, 'images', path.basename(r.version.url))}`;
    });

    await step('投递演练 /api/deliver', async () => {
      const r = await call('POST', '/api/deliver', { toolId: 'claude-code', text: '演练：把这些版本图批量导出成 1080p' });
      if (!r.dryRun) throw new Error('应该是演练模式，却真的投递了');
      return r.steps.join(' → ');
    });

    await step('会话核对 /api/state', async () => {
      const r = await call('GET', '/api/state');
      const s = r.session;
      if (s.currentId !== ctx.v2.id) throw new Error(`currentId 应该是 v2，实际 ${s.currentId}`);
      if (s.versions.length < 2) throw new Error(`版本数不对：${s.versions.length}`);
      if (JSON.stringify(r).includes(secret)) throw new Error('state 里出现了密钥！');
      return `${s.versions.length} 个版本，${s.turns.length} 轮对话，当前 v2；密钥状态 ${r.keys.dashscope.source}`;
    });
  } catch (err) {
    if (!server) startError = err.message;
    say(`\n中止：${err.message}`);
    if (server && !results.some((r) => r.status === 'fail')) {
      results.push({ idx: results.length + 1, name: '启动 / 流程', status: 'fail', ms: 0, summary: err.message });
    }
    if (server) {
      say('服务最后几行输出：');
      for (const l of server.lines.slice(-20)) say(`  ${l}`);
    }
  } finally {
    await stopServer(server?.child);
  }

  if (!server) results.push({ idx: 1, name: '启动服务', status: 'fail', ms: 0, summary: startError || '服务没起来' });
  printTable();
  const fails = results.filter((r) => r.status === 'fail').length;
  const warns = results.filter((r) => r.status === 'warn').length;
  say('');
  say(`合计 ${results.length} 步：通过 ${results.length - fails - warns}，注意 ${warns}，失败 ${fails}`);
  if (opts.clean) {
    await rm(dataDir, { recursive: true, force: true });
    say('临时数据目录已删除');
  } else {
    say(`生成的图在：${path.join(dataDir, 'images')}`);
  }
  return fails ? 1 : 0;
}

main().then((code) => { process.exitCode = code; }).catch((err) => {
  console.error(redact(`脚本出错：${err.stack || err.message}`));
  process.exitCode = 1;
});
