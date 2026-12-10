// 在场接口：工作台页面和菜单栏助手互相知道对方在不在，决定手柄按键归谁
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { createApp, PAGE_FRESH_MS, HELPER_FRESH_MS } from '../server/app.mjs';
import { createKeyStore } from '../server/secrets.mjs';

let app; let server; let port; let dataDir; let home;
let clock = 1_000_000;

before(async () => {
  dataDir = await mkdtemp(path.join(tmpdir(), 'daimao-presence-'));
  home = await mkdtemp(path.join(tmpdir(), 'daimao-presence-home-'));
  app = await createApp({
    dataDir,
    deps: { env: {}, home, now: () => clock, keyStore: createKeyStore({ env: {}, mode: 'memory' }), dryRun: true, fetch: async () => { throw new Error('不该联网'); } },
  });
  server = http.createServer(app.handler);
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  port = server.address().port;
});

after(async () => {
  await app.close();
  server.closeAllConnections?.();
  await new Promise((r) => server.close(r));
  await rm(dataDir, { recursive: true, force: true });
  await rm(home, { recursive: true, force: true });
});

async function post(body, headers = {}) {
  const res = await fetch(`http://127.0.0.1:${port}/api/presence`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body) });
  return { status: res.status, data: await res.json() };
}

test('起始：页面不新鲜、助手不在线', async () => {
  const res = await fetch(`http://127.0.0.1:${port}/api/presence`);
  const data = await res.json();
  assert.equal(data.ok, true);
  assert.deepEqual(data.page, { fresh: false, focused: false, claimed: false, connected: false });
  assert.equal(data.helper.online, false);
});

test('页面报焦点 → 助手心跳时能看到；助手心跳 → 页面能看到它在线', async () => {
  const p = await post({ who: 'page', focused: true, claimed: false, connected: true });
  assert.equal(p.data.helper.online, false);
  const h = await post({ who: 'helper', version: '1.0.0' });
  assert.deepEqual(h.data.page, { fresh: true, focused: true, claimed: false, connected: true });
  assert.equal(h.data.helper.online, true);
  assert.equal(h.data.helper.version, '1.0.0');
  const p2 = await post({ who: 'page', focused: false, claimed: true, connected: true });
  assert.equal(p2.data.helper.online, true);
  assert.equal(p2.data.page.claimed, true);
});

test('过期：助手 2.5 秒没心跳算离线，页面 4 秒没报算不在', async () => {
  await post({ who: 'helper' });
  await post({ who: 'page', focused: true, claimed: false, connected: false });
  clock += HELPER_FRESH_MS + 1;
  let r = await post({ who: 'page', focused: true });
  assert.equal(r.data.helper.online, false);
  clock += PAGE_FRESH_MS + 1;
  r = await post({ who: 'helper' });
  assert.equal(r.data.page.fresh, false);
  assert.equal(r.data.page.focused, false);
});

test('字段只认布尔 true；who 不对 → 400；别的网页带 Origin → 403', async () => {
  const r = await post({ who: 'page', focused: 'yes', claimed: 1 });
  assert.equal(r.data.page.focused, false);
  assert.equal(r.data.page.claimed, false);
  const bad = await post({ who: 'evil' });
  assert.equal(bad.status, 400);
  const cross = await post({ who: 'helper' }, { Origin: 'https://evil.example' });
  assert.equal(cross.status, 403);
});
