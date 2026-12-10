#!/usr/bin/env node
// AI品胜手柄工作台启动入口：node server/main.mjs [--port 8930] [--open] [--data-dir <dir>]
// 只监听 127.0.0.1。环境变量 DAIMAO_PORT、DAIMAO_HOME 同效。
import http from 'node:http';
import { execFile } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApp, APP_NAME, APP_VERSION, defaultDataDir } from './app.mjs';

export const DEFAULT_PORT = 8930;

const USAGE = `AI品胜手柄工作台 ${APP_VERSION}

用法：node server/main.mjs [选项]
  --port <端口>       监听端口，默认 ${DEFAULT_PORT}（0 表示随便挑一个空闲端口）
  --open              起来后用 Chrome 应用模式全屏打开（没有 Chrome 就用默认浏览器）
  --data-dir <目录>   数据目录，默认 ~/.daimao-studio
  -h, --help          显示这段说明

环境变量：DAIMAO_PORT、DAIMAO_HOME 同上；DAIMAO_DRY_RUN=1 投递只演练不动键盘。`;

export function parseArgs(argv, env = process.env) {
  const opts = { port: DEFAULT_PORT, open: false, dataDir: defaultDataDir(env), help: false, errors: [] };
  if (env.DAIMAO_PORT !== undefined && env.DAIMAO_PORT !== '') opts.port = Number(env.DAIMAO_PORT);
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    const [flag, inline] = arg.includes('=') ? [arg.slice(0, arg.indexOf('=')), arg.slice(arg.indexOf('=') + 1)] : [arg, undefined];
    const value = () => (inline !== undefined ? inline : argv[++i]);
    if (flag === '--port' || flag === '-p') opts.port = Number(value());
    else if (flag === '--open' || flag === '-o') opts.open = true;
    else if (flag === '--data-dir') {
      const v = value();
      if (v) opts.dataDir = path.resolve(v);
      else opts.errors.push('--data-dir 后面要跟一个目录');
    } else if (flag === '--help' || flag === '-h') opts.help = true;
    else opts.errors.push(`不认识的参数：${arg}`);
  }
  if (!Number.isInteger(opts.port) || opts.port < 0 || opts.port > 65535) {
    opts.errors.push('端口要是 0–65535 的整数');
    opts.port = DEFAULT_PORT;
  }
  return opts;
}

function run(file, args, timeoutMs = 8000) {
  return new Promise((resolve, reject) => {
    execFile(file, args, { timeout: timeoutMs }, (err, stdout) => (err ? reject(err) : resolve(String(stdout))));
  });
}

// Chrome 应用模式全屏打开；没有 Chrome 就交给默认浏览器
export async function openInBrowser(url, { exec = run, platform = process.platform } = {}) {
  if (platform !== 'darwin') {
    console.log(`请用浏览器打开：${url}`);
    return 'manual';
  }
  // 不先用 open -R 探测 Chrome：-R 会在 Finder 里把 Chrome.app 亮出来，桌面上多一个窗口。直接开，没装就会失败
  try {
    await exec('/usr/bin/open', ['-na', 'Google Chrome', '--args', `--app=${url}`, '--start-fullscreen']);
    return 'chrome';
  } catch {
    await exec('/usr/bin/open', [url]);
    return 'default';
  }
}

// 端口上跑的是不是本应用
export async function probe(port) {
  try {
    const res = await fetch(`http://127.0.0.1:${port}/api/state`, { signal: AbortSignal.timeout(1500) });
    const data = await res.json();
    return data?.app === APP_NAME;
  } catch {
    return false;
  }
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help) { console.log(USAGE); return; }
  if (opts.errors.length) {
    console.error(opts.errors.join('\n'));
    console.error('\n' + USAGE);
    process.exitCode = 2;
    return;
  }

  // 端口已经是本应用在跑：直接打开，不再起第二个
  if (opts.port !== 0 && await probe(opts.port)) {
    const url = `http://127.0.0.1:${opts.port}/`;
    console.log(`AI品胜手柄工作台已经在运行：${url}`);
    if (opts.open) await openInBrowser(url).catch((err) => console.error(`打不开浏览器：${err.message}`));
    return;
  }

  // 先占端口再装配应用：端口被占时不会白白初始化数据目录；装配完成前的请求回 503
  let handler = (req, res) => {
    res.writeHead(503, { 'Content-Type': 'application/json; charset=utf-8', 'Retry-After': '1' });
    res.end(JSON.stringify({ ok: false, error: { message: '正在启动，稍等一下', kind: 'starting' } }));
  };
  const server = http.createServer((req, res) => handler(req, res));
  server.requestTimeout = 10 * 60 * 1000; // 生图 + 下载可能超过默认的 5 分钟上限
  server.headersTimeout = 60 * 1000;

  try {
    await new Promise((resolve, reject) => {
      server.once('error', reject);
      server.listen(opts.port, '127.0.0.1', () => { server.off('error', reject); resolve(); });
    });
  } catch (err) {
    if (err.code === 'EADDRINUSE') {
      if (await probe(opts.port)) {
        const url = `http://127.0.0.1:${opts.port}/`;
        console.log(`AI品胜手柄工作台已经在运行：${url}`);
        if (opts.open) await openInBrowser(url).catch(() => {});
        return;
      }
      console.error(`端口 ${opts.port} 被别的程序占用了。换一个端口：node server/main.mjs --port ${opts.port + 1}`);
      process.exitCode = 1;
      return;
    }
    throw err;
  }
  server.on('error', (err) => console.error(`服务出错：${err.message}`));

  const app = await createApp({ dataDir: opts.dataDir, deps: { echo: true } });
  handler = app.handler;
  const { port } = server.address();
  const url = `http://127.0.0.1:${port}/`;
  console.log(`AI品胜手柄工作台已启动：${url}`);
  console.log(`数据目录：${opts.dataDir}`);
  console.log('按 Ctrl+C 退出');
  if (opts.open) {
    try { await openInBrowser(url); } catch (err) { console.error(`打不开浏览器，请手动打开 ${url}（${err.message}）`); }
  }

  let stopping = false;
  const shutdown = async (signal) => {
    if (stopping) return;
    stopping = true;
    console.log(`\n收到 ${signal}，正在退出…`);
    const force = setTimeout(() => process.exit(0), 3000);
    force.unref();
    await app.close();
    server.close(() => process.exit(0));
    server.closeIdleConnections?.();
    setTimeout(() => server.closeAllConnections?.(), 500).unref();
  };
  process.on('SIGINT', () => shutdown('SIGINT'));
  process.on('SIGTERM', () => shutdown('SIGTERM'));
}

// 被 import（测试）时不自动启动
const isMain = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
if (isMain) {
  main().catch((err) => {
    console.error(`启动失败：${err.stack || err.message}`);
    process.exit(1);
  });
}
