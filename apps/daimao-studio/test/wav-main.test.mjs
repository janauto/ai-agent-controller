// WAV 封装 / 解析、示例语音可读、启动参数解析
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { pcm16ToWav, parseWav } from '../server/wav.mjs';
import { parseArgs, DEFAULT_PORT } from '../server/main.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

test('PCM16 → WAV → 解析回来', () => {
  const pcm = new Uint8Array(32000); // 1 秒 16 kHz
  const wav = pcm16ToWav(pcm, { sampleRate: 16000 });
  assert.equal(wav.byteLength, 44 + 32000);
  const info = parseWav(wav);
  assert.equal(info.sampleRate, 16000);
  assert.equal(info.channels, 1);
  assert.equal(info.durationMs, 1000);
  assert.throws(() => pcm16ToWav(new Uint8Array(3)), /偶数/);
  assert.throws(() => parseWav(new Uint8Array(10)), /不足 44 字节/);
});

test('samples 里的示例语音都是 16 kHz 单声道 16 bit WAV', async () => {
  const dir = path.join(ROOT, 'samples');
  const names = (await readdir(dir)).filter((n) => n.endsWith('.wav'));
  assert.ok(names.length >= 4);
  for (const n of names) {
    const info = parseWav(await readFile(path.join(dir, n)));
    assert.equal(info.sampleRate, 16000, n);
    assert.equal(info.channels, 1, n);
    assert.ok(info.durationMs > 500 && info.durationMs < 20000, n);
  }
});

test('启动参数：默认值、--port、--open、--data-dir、环境变量、错误', () => {
  const d = parseArgs([], {});
  assert.equal(d.port, DEFAULT_PORT);
  assert.equal(d.open, false);
  assert.match(d.dataDir, /\.daimao-studio$/);
  const a = parseArgs(['--port', '9001', '--open', '--data-dir', '/tmp/x'], {});
  assert.equal(a.port, 9001);
  assert.equal(a.open, true);
  assert.equal(a.dataDir, '/tmp/x');
  assert.equal(parseArgs(['--port=0'], {}).port, 0);
  const env = parseArgs([], { DAIMAO_PORT: '8999', DAIMAO_HOME: '/tmp/home-x' });
  assert.equal(env.port, 8999);
  assert.equal(env.dataDir, '/tmp/home-x');
  assert.equal(parseArgs(['--port', '9002'], { DAIMAO_PORT: '8999' }).port, 9002, '命令行优先');
  assert.ok(parseArgs(['--port', 'abc'], {}).errors.length);
  assert.ok(parseArgs(['--wat'], {}).errors.length);
  assert.equal(parseArgs(['-h'], {}).help, true);
});

test('main：openInBrowser 直接用 Chrome 应用模式打开，不用 open -R 探测；失败退回默认浏览器', async () => {
  const { openInBrowser } = await import('../server/main.mjs');
  const calls = [];
  const ok = await openInBrowser('http://127.0.0.1:8930/', { platform: 'darwin', exec: async (f, a) => { calls.push(a); return ''; } });
  assert.equal(ok, 'chrome');
  assert.equal(calls.length, 1);
  assert.ok(!calls[0].includes('-Ra'));
  const calls2 = [];
  const fb = await openInBrowser('http://127.0.0.1:8930/', { platform: 'darwin', exec: async (f, a) => { calls2.push(a); if (a.includes('-na')) throw new Error('no chrome'); return ''; } });
  assert.equal(fb, 'default');
  assert.deepEqual(calls2[1], ['http://127.0.0.1:8930/']);
});
