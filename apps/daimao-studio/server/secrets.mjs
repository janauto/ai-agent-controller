// 密钥：只存 macOS 钥匙串（service daimao-studio / account DASHSCOPE_API_KEY），读不到再退回环境变量。
// 任何接口、日志、错误信息都不回显密钥本身；对外只给 { has, source, last4 }。
import { execFile } from 'node:child_process';
import { readdir, readFile, stat } from 'node:fs/promises';
import { homedir } from 'node:os';
import path from 'node:path';

export const KEYCHAIN_SERVICE = 'daimao-studio';
export const KEYCHAIN_ACCOUNT = 'DASHSCOPE_API_KEY';
export const LEGACY_SERVICE = 'voice-coding-bailian';
export const ENV_NAME = 'DASHSCOPE_API_KEY';
const SECURITY = '/usr/bin/security';

// 跑命令，失败时把 stderr 和退出码挂在错误上（不带任何参数原文，参数里可能有密钥）
export function runCommand(file, args, { timeoutMs = 5000, input } = {}) {
  return new Promise((resolve, reject) => {
    const child = execFile(file, args, { timeout: timeoutMs }, (err, stdout, stderr) => {
      if (err) {
        const e = new Error(String(stderr || '').trim() || `命令退出码 ${err.code ?? '未知'}`);
        e.code = err.code;
        e.stderr = String(stderr || '');
        reject(e);
        return;
      }
      resolve(String(stdout));
    });
    // 需要传密钥时走 stdin，不放进 argv（argv 在 ps 和审计日志里看得见）
    if (input !== undefined) child.stdin.end(input);
  });
}

// security -i 的一行命令；validateKey 已限定为可见 ASCII，只需转义 " 和 \
export function keychainAddLine(key) {
  const quoted = String(key).replace(/[\\"]/g, (c) => `\\${c}`);
  return `add-generic-password -a ${KEYCHAIN_ACCOUNT} -s ${KEYCHAIN_SERVICE} -w "${quoted}" -U\n`;
}

export function last4(key) {
  const k = String(key || '');
  return k.length >= 8 ? k.slice(-4) : '';
}

// 日志 / 错误文本脱敏：sk- 开头的一律打码；另外把已知的密钥原文也打码
const SK_PATTERN = /sk-[A-Za-z0-9_-]{8,}/g;
const knownSecrets = new Set();
export function registerSecret(value) {
  const v = String(value || '').trim();
  if (v.length >= 8) knownSecrets.add(v);
}
export function redact(text) {
  let out = String(text ?? '').replace(SK_PATTERN, 'sk-***');
  for (const s of knownSecrets) {
    if (out.includes(s)) out = out.split(s).join('***');
  }
  return out;
}

// 密钥长相检查：不含空白、长度合理。不强求 sk- 开头（专属域名的密钥格式可能不同）
export function validateKey(raw) {
  const key = String(raw ?? '').trim();
  if (!key) return { ok: false, message: '密钥是空的' };
  if (/\s/.test(key)) return { ok: false, message: '密钥里不应该有空格或换行，检查一下是不是多复制了内容' };
  if (key.length < 8 || key.length > 256) return { ok: false, message: '密钥长度不对，检查一下是不是复制全了' };
  if (/[^\x21-\x7e]/.test(key)) return { ok: false, message: '密钥里有不认识的字符（比如中文或全角符号）' };
  return { ok: true, key };
}

// ---------- .env 文本解析 ----------

function unescapeDouble(s) {
  return s.replace(/\\([nrt"\\$`])/g, (_, c) => ({ n: '\n', r: '\r', t: '\t' })[c] ?? c);
}

// 支持：export 前缀、KEY = value（等号两边空格）、单引号（原样）、双引号（转义）、整行注释、行尾 # 注释、CRLF
export function parseEnvText(text) {
  const out = {};
  const src = String(text ?? '').replace(/^\uFEFF/, '');
  for (const rawLine of src.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    const m = line.match(/^(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(.*)$/);
    if (!m) continue;
    const name = m[1];
    let rest = m[2];
    let value;
    if (rest.startsWith("'")) {
      const end = rest.indexOf("'", 1);
      value = end === -1 ? rest.slice(1) : rest.slice(1, end);
    } else if (rest.startsWith('"')) {
      let end = -1;
      for (let i = 1; i < rest.length; i += 1) {
        if (rest[i] === '\\') { i += 1; continue; }
        if (rest[i] === '"') { end = i; break; }
      }
      value = unescapeDouble(end === -1 ? rest.slice(1) : rest.slice(1, end));
    } else {
      // 不带引号：遇到「空白 + #」就是注释开始
      const hash = rest.search(/\s#/);
      if (hash !== -1) rest = rest.slice(0, hash);
      value = rest.trim();
    }
    out[name] = value;
  }
  return out;
}

// 从粘贴的文本里取 DASHSCOPE_API_KEY；整段只有一个像密钥的词也认
export function extractKeyFromText(text) {
  const vars = parseEnvText(text);
  if (typeof vars[ENV_NAME] === 'string' && vars[ENV_NAME].trim()) return vars[ENV_NAME].trim();
  const bare = String(text ?? '').trim();
  if (/^sk-[A-Za-z0-9_-]{8,}$/.test(bare)) return bare;
  return '';
}

// ---------- 钥匙串 ----------

// mode: 'keychain'（默认，真钥匙串）| 'memory'（只放内存，给端到端脚本和测试用）
export function createKeyStore({
  exec = runCommand,
  env = process.env,
  platform = process.platform,
  mode = env.DAIMAO_KEYSTORE === 'memory' ? 'memory' : 'keychain',
} = {}) {
  const useKeychain = mode === 'keychain' && platform === 'darwin';
  let cache = null; // { key, source }
  let memoryKey = '';

  async function readKeychain(service) {
    try {
      const out = await exec(SECURITY, ['find-generic-password', '-s', service, '-a', KEYCHAIN_ACCOUNT, '-w']);
      return String(out).trim();
    } catch {
      return '';
    }
  }

  async function read({ fresh = false } = {}) {
    if (cache && !fresh) return cache;
    let result = { key: '', source: 'missing' };
    if (memoryKey) {
      result = { key: memoryKey, source: 'memory' };
    } else {
      const fromKeychain = useKeychain ? await readKeychain(KEYCHAIN_SERVICE) : '';
      if (fromKeychain) result = { key: fromKeychain, source: 'keychain' };
      else {
        const fromEnv = String(env[ENV_NAME] || '').trim();
        if (fromEnv) result = { key: fromEnv, source: 'env' };
      }
    }
    if (result.key) registerSecret(result.key);
    cache = result;
    return result;
  }

  // 写钥匙串；写不进去就先放内存，返回 warning 让界面说实话
  async function write(rawKey) {
    const v = validateKey(rawKey);
    if (!v.ok) {
      const err = new Error(v.message);
      err.kind = 'invalid';
      throw err;
    }
    registerSecret(v.key);
    let warning = '';
    if (useKeychain) {
      try {
        await exec(SECURITY, ['-i'], { input: keychainAddLine(v.key) });
        // 交互模式出错时退出码不一定非零：读回来核对一遍
        const back = String(await exec(SECURITY, ['find-generic-password', '-a', KEYCHAIN_ACCOUNT, '-s', KEYCHAIN_SERVICE, '-w'])).trim();
        if (back !== v.key) throw new Error('写进去的和读回来的不一致');
        memoryKey = '';
      } catch (err) {
        memoryKey = v.key;
        warning = `没能写进钥匙串（${redact(err.message).slice(0, 120)}），这次运行先用着，重启后要重新导入`;
      }
    } else {
      memoryKey = v.key;
      if (mode === 'keychain') warning = '这台电脑没有 macOS 钥匙串，密钥只在这次运行里有效';
    }
    cache = null;
    await read();
    return { warning };
  }

  async function remove() {
    memoryKey = '';
    if (useKeychain) {
      try {
        await exec(SECURITY, ['delete-generic-password', '-s', KEYCHAIN_SERVICE, '-a', KEYCHAIN_ACCOUNT]);
      } catch {
        // 本来就没有也算删掉了
      }
    }
    cache = null;
    await read();
  }

  async function status() {
    const { key, source } = await read();
    return { has: !!key, source, last4: last4(key) };
  }

  // 旧版 voice-coding 的钥匙串条目：列来源时只看在不在（不带 -w，不读值）；导入时才读
  async function legacyExists() {
    if (platform !== 'darwin') return false;
    try {
      await exec(SECURITY, ['find-generic-password', '-s', LEGACY_SERVICE, '-a', KEYCHAIN_ACCOUNT]);
      return true;
    } catch {
      return false;
    }
  }
  async function readLegacy() {
    if (platform !== 'darwin') return '';
    return readKeychain(LEGACY_SERVICE);
  }

  return { mode: useKeychain ? 'keychain' : 'memory', read, write, remove, status, legacyExists, readLegacy };
}

// ---------- 本机可导入的来源 ----------

const MAX_ENV_FILE_BYTES = 256 * 1024;

async function readEnvFileKey(file) {
  try {
    const st = await stat(file);
    if (!st.isFile() || st.size > MAX_ENV_FILE_BYTES) return '';
    const text = await readFile(file, 'utf8');
    if (!text.includes(`${ENV_NAME}`)) return '';
    const vars = parseEnvText(text);
    return String(vars[ENV_NAME] || '').trim();
  } catch {
    return '';
  }
}

// 候选文件：~/.env 和 ~/.config/*/ 下名字以 .env 结尾的文件（含名字就叫 .env 的）
export async function listEnvFiles(home) {
  const files = [path.join(home, '.env')];
  const configDir = path.join(home, '.config');
  let dirs = [];
  try {
    dirs = (await readdir(configDir, { withFileTypes: true })).sort((a, b) => a.name.localeCompare(b.name));
  } catch {
    dirs = [];
  }
  for (const d of dirs.slice(0, 500)) {
    if (!d.isDirectory() && !d.isSymbolicLink()) continue;
    const sub = path.join(configDir, d.name);
    let entries = [];
    try {
      entries = (await readdir(sub, { withFileTypes: true })).sort((a, b) => a.name.localeCompare(b.name));
    } catch {
      continue;
    }
    for (const e of entries.slice(0, 500)) {
      if (!(e.isFile() || e.isSymbolicLink())) continue;
      if (e.name === '.env' || e.name.endsWith('.env')) files.push(path.join(sub, e.name));
    }
  }
  return files;
}

function tildePath(file, home) {
  return file.startsWith(home + path.sep) ? `~${file.slice(home.length)}` : file;
}

// 返回 { sources: [{id, label, path?, last4}], values: Map<id, key> }。values 只在服务端内部用，绝不发给前端
export async function scanKeySources({ env = process.env, home = homedir(), keyStore = null } = {}) {
  const sources = [];
  const values = new Map();
  const seenValues = new Set();
  const add = (src, value) => {
    if (value) {
      if (seenValues.has(value)) return; // 同一把钥匙出现在多处，只列第一处
      seenValues.add(value);
      registerSecret(value);
    }
    sources.push(src);
    values.set(src.id, value);
  };

  const fromEnv = String(env[ENV_NAME] || '').trim();
  if (fromEnv) add({ id: 'env', label: `环境变量 ${ENV_NAME}`, last4: last4(fromEnv) }, fromEnv);

  if (keyStore?.legacyExists && (await keyStore.legacyExists())) {
    // 只确认存在，不读值；last4 留空，导入时再读
    add({ id: 'keychain-legacy', label: `旧版钥匙串 ${LEGACY_SERVICE}`, last4: '' }, '');
  }

  for (const file of await listEnvFiles(home)) {
    const value = await readEnvFileKey(file);
    if (!value) continue;
    const shown = tildePath(file, home);
    add({ id: `file:${shown}`, label: `${shown} 里的 ${ENV_NAME}`, path: shown, last4: last4(value) }, value);
  }
  return { sources, values };
}

// 按来源 id 取出密钥值（服务端内部用）。只认扫描结果里出现过的 id，杜绝借此读任意文件
export async function resolveKeySource(sourceId, opts = {}) {
  const id = String(sourceId || '');
  const { values } = await scanKeySources(opts);
  if (!values.has(id)) return '';
  if (id === 'keychain-legacy') return opts.keyStore?.readLegacy ? opts.keyStore.readLegacy() : '';
  return values.get(id) || '';
}
