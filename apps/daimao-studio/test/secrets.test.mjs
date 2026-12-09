// 密钥：.env 解析、来源扫描（只用临时目录里的假密钥）、钥匙串（全部 mock security 命令）、脱敏
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import {
  parseEnvText, extractKeyFromText, scanKeySources, resolveKeySource, createKeyStore, redact, last4, validateKey,
  KEYCHAIN_SERVICE, LEGACY_SERVICE,
} from '../server/secrets.mjs';

const FAKE = 'sk-fake0000000000000000aaaa';
const FAKE2 = 'sk-fake1111111111111111bbbb';

test('parseEnvText：export、单双引号、注释、等号两边空格、CRLF', () => {
  const text = [
    '# 注释行',
    'export DASHSCOPE_API_KEY="sk-abc123456789"',
    "SINGLE='a b # 不是注释'",
    'PLAIN = hello world   # 行尾注释',
    'HASH=abc#def',
    'ESC="line1\\nline2 \\"quoted\\""',
    'EMPTY=',
    '  INDENTED=1\r',
    'not a line',
    'export  SPACED  =  "v"',
  ].join('\r\n');
  const vars = parseEnvText(text);
  assert.equal(vars.DASHSCOPE_API_KEY, 'sk-abc123456789');
  assert.equal(vars.SINGLE, 'a b # 不是注释');
  assert.equal(vars.PLAIN, 'hello world');
  assert.equal(vars.HASH, 'abc#def');
  assert.equal(vars.ESC, 'line1\nline2 "quoted"');
  assert.equal(vars.EMPTY, '');
  assert.equal(vars.INDENTED, '1');
  assert.equal(vars.SPACED, 'v');
  assert.equal(Object.keys(vars).includes('not'), false);
});

test('extractKeyFromText：.env 文本、单引号、裸密钥、找不到', () => {
  assert.equal(extractKeyFromText(`FOO=1\nexport DASHSCOPE_API_KEY='${FAKE}' # 百炼\n`), FAKE);
  assert.equal(extractKeyFromText(`  ${FAKE}  `), FAKE);
  assert.equal(extractKeyFromText('OTHER_KEY=sk-xxxxxxxxxxxx'), '');
  assert.equal(extractKeyFromText(''), '');
});

test('validateKey：空、空格、中文都拒绝', () => {
  assert.equal(validateKey('').ok, false);
  assert.equal(validateKey('sk-abc def').ok, false);
  assert.equal(validateKey('sk-中文中文中文中文').ok, false);
  assert.equal(validateKey(` ${FAKE} `).key, FAKE);
});

test('redact：sk- 打码，已知密钥打码；last4 只给尾号', () => {
  assert.equal(redact(`key=${FAKE} ok`), 'key=sk-*** ok');
  assert.equal(last4(FAKE), 'aaaa');
  assert.equal(last4('short'), '');
});

test('scanKeySources：环境变量、~/.env、~/.config/*/*.env；只给 last4 不给值；重复只列一次', async () => {
  const home = await mkdtemp(path.join(tmpdir(), 'daimao-home-'));
  try {
    await writeFile(path.join(home, '.env'), `DASHSCOPE_API_KEY=${FAKE2}\n`);
    await mkdir(path.join(home, '.config', 'bailian'), { recursive: true });
    await writeFile(path.join(home, '.config', 'bailian', 'keys.env'), `# x\nexport DASHSCOPE_API_KEY="${FAKE}"\n`);
    await mkdir(path.join(home, '.config', 'other'), { recursive: true });
    await writeFile(path.join(home, '.config', 'other', '.env'), 'OPENAI_API_KEY=sk-zzzzzzzzzzzzzzzz\n');
    await writeFile(path.join(home, '.config', 'other', 'dup.env'), `DASHSCOPE_API_KEY=${FAKE}\n`);
    await writeFile(path.join(home, '.config', 'other', 'notes.txt'), `DASHSCOPE_API_KEY=${FAKE}\n`);

    const keyStore = { legacyExists: async () => true, readLegacy: async () => 'sk-legacy0000000000cccc' };
    const { sources } = await scanKeySources({ env: { DASHSCOPE_API_KEY: FAKE }, home, keyStore });
    const ids = sources.map((s) => s.id);
    assert.deepEqual(ids, ['env', 'keychain-legacy', 'file:~/.env']);
    assert.equal(sources[0].last4, 'aaaa');
    assert.equal(sources[1].last4, '');
    assert.equal(sources[2].path, '~/.env');
    assert.equal(sources[2].last4, 'bbbb');
    const json = JSON.stringify(sources);
    assert.equal(json.includes(FAKE), false);
    assert.equal(json.includes(FAKE2), false);

    // 没有环境变量时，~/.config 里的文件就列出来了
    const r2 = await scanKeySources({ env: {}, home, keyStore: null });
    assert.deepEqual(r2.sources.map((s) => s.id), ['file:~/.env', 'file:~/.config/bailian/keys.env']);

    // 按 id 取值：只认扫描结果里的 id
    assert.equal(await resolveKeySource('file:~/.config/bailian/keys.env', { env: {}, home }), FAKE);
    assert.equal(await resolveKeySource('keychain-legacy', { env: {}, home, keyStore }), 'sk-legacy0000000000cccc');
    assert.equal(await resolveKeySource('file:/etc/passwd', { env: {}, home }), '');
  } finally {
    await rm(home, { recursive: true, force: true });
  }
});

// 假的 security 命令：用 Map 当钥匙串
function fakeSecurity({ failWrite = false } = {}) {
  const items = new Map();
  const calls = [];
  const exec = async (file, args, opts = {}) => {
    assert.ok(!args.some((a) => a.startsWith('sk-')), '密钥不能出现在命令行参数里');
    assert.equal(file, '/usr/bin/security');
    if (args[0] === '-i') {
      // security -i：从 stdin 读一行命令
      const m = /^add-generic-password -a (\S+) -s (\S+) -w "((?:[^"\\]|\\.)*)" -U\n$/.exec(opts.input || '');
      assert.ok(m, `stdin 命令格式不对：${String(opts.input).replace(/sk-\S+/, '<key>')}`);
      calls.push([file, '-i', 'add-generic-password', '-a', m[1], '-s', m[2], '-w', '<key>', '-U']);
      if (failWrite) throw new Error('User interaction is not allowed.');
      items.set(`${m[2]}|${m[1]}`, m[3].replace(/\\(.)/g, '$1'));
      return '';
    }
    calls.push([file, ...args]);
    const sub = args[0];
    const get = (flag) => args[args.indexOf(flag) + 1];
    const id = `${get('-s')}|${get('-a')}`;
    if (sub === 'find-generic-password') {
      if (!items.has(id)) throw Object.assign(new Error('not found'), { code: 44 });
      return args.includes('-w') ? `${items.get(id)}\n` : 'attributes';
    }
    if (sub === 'add-generic-password') {
      if (failWrite) throw new Error('User interaction is not allowed.');
      items.set(id, get('-w'));
      return '';
    }
    if (sub === 'delete-generic-password') {
      if (!items.delete(id)) throw Object.assign(new Error('not found'), { code: 44 });
      return '';
    }
    throw new Error(`unexpected ${sub}`);
  };
  return { exec, items, calls };
}

test('钥匙串：写入、读取、删除；读不到退回环境变量', async () => {
  const sec = fakeSecurity();
  const store = createKeyStore({ exec: sec.exec, env: { DASHSCOPE_API_KEY: FAKE2 }, platform: 'darwin', mode: 'keychain' });
  assert.deepEqual(await store.status(), { has: true, source: 'env', last4: 'bbbb' });
  const { warning } = await store.write(FAKE);
  assert.equal(warning, '');
  assert.equal(sec.items.get(`${KEYCHAIN_SERVICE}|DASHSCOPE_API_KEY`), FAKE);
  assert.deepEqual(await store.status(), { has: true, source: 'keychain', last4: 'aaaa' });
  assert.equal((await store.read()).key, FAKE);
  await store.remove();
  assert.deepEqual(await store.status(), { has: true, source: 'env', last4: 'bbbb' });
  // 删除时本来就没有也不报错
  await store.remove();
});

test('钥匙串写不进去 → 先放内存并给出 warning；旧钥匙串只查存在', async () => {
  const sec = fakeSecurity({ failWrite: true });
  sec.items.set(`${LEGACY_SERVICE}|DASHSCOPE_API_KEY`, 'sk-legacy0000000000cccc');
  const store = createKeyStore({ exec: sec.exec, env: {}, platform: 'darwin', mode: 'keychain' });
  const { warning } = await store.write(FAKE);
  assert.match(warning, /钥匙串/);
  assert.equal(warning.includes(FAKE), false);
  assert.deepEqual(await store.status(), { has: true, source: 'memory', last4: 'aaaa' });
  assert.equal(await store.legacyExists(), true);
  const existCall = sec.calls.find((c) => c.includes(LEGACY_SERVICE));
  assert.equal(existCall.includes('-w'), false, '列来源时不读旧钥匙串的值');
  assert.equal(await store.readLegacy(), 'sk-legacy0000000000cccc');
});

test('内存模式：不碰 security 命令', async () => {
  const store = createKeyStore({ exec: async () => { throw new Error('不该调用'); }, env: {}, mode: 'memory' });
  assert.deepEqual(await store.status(), { has: false, source: 'missing', last4: '' });
  await store.write(FAKE);
  assert.equal((await store.read()).source, 'memory');
  await assert.rejects(store.write('  '), /空/);
  await store.remove();
  assert.equal((await store.status()).has, false);
});

test('钥匙串：security -i 的写入行转义 " 和 \\', async () => {
  const { keychainAddLine } = await import('../server/secrets.mjs');
  assert.equal(keychainAddLine('ab"c\\d'), 'add-generic-password -a DASHSCOPE_API_KEY -s daimao-studio -w "ab\\"c\\\\d" -U\n');
});
