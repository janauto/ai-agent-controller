// 会话与版本：图片头宽高、落盘、撤销、最近会话、轮次上限
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, readdir, stat, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { Store, sniffImage, decodeDataUrl, MAX_TURNS } from '../server/store.mjs';

// 只造够读宽高的 PNG 头
export function fakePng(width, height) {
  const buf = Buffer.alloc(33);
  Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]).copy(buf, 0);
  buf.writeUInt32BE(13, 8);
  buf.write('IHDR', 12, 'ascii');
  buf.writeUInt32BE(width, 16);
  buf.writeUInt32BE(height, 20);
  return buf;
}

function fakeJpeg(width, height) {
  return Buffer.from([
    0xff, 0xd8, // SOI
    0xff, 0xe0, 0x00, 0x10, 0x4a, 0x46, 0x49, 0x46, 0x00, 0x01, 0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, // APP0
    0xff, 0xc0, 0x00, 0x11, 0x08, height >> 8, height & 0xff, width >> 8, width & 0xff, 0x03, 0x01, 0x22, 0x00, 0x02, 0x11, 0x01, 0x03, 0x11, 0x01,
    0xff, 0xd9,
  ]);
}

test('sniffImage：PNG / JPEG / WebP / GIF 宽高', () => {
  assert.deepEqual(sniffImage(fakePng(1024, 768)), { ext: 'png', mime: 'image/png', width: 1024, height: 768 });
  assert.deepEqual(sniffImage(fakeJpeg(1664, 928)), { ext: 'jpg', mime: 'image/jpeg', width: 1664, height: 928 });
  const gif = Buffer.from('GIF89a\x20\x03\x58\x02\x00\x00\x00\x00', 'latin1');
  assert.deepEqual(sniffImage(gif), { ext: 'gif', mime: 'image/gif', width: 800, height: 600 });
  const webp = Buffer.alloc(30);
  webp.write('RIFF', 0, 'ascii'); webp.write('WEBP', 8, 'ascii'); webp.write('VP8X', 12, 'ascii');
  webp.writeUIntLE(1327, 24, 3); webp.writeUIntLE(1327, 27, 3);
  assert.deepEqual(sniffImage(webp), { ext: 'webp', mime: 'image/webp', width: 1328, height: 1328 });
  assert.equal(sniffImage(Buffer.from('hello world, not an image')), null);
});

test('decodeDataUrl', () => {
  const d = decodeDataUrl(`data:image/png;base64,${fakePng(2, 3).toString('base64')}`);
  assert.equal(d.width, 2);
  assert.equal(d.height, 3);
  assert.equal(decodeDataUrl('data:text/plain;base64,aGVsbG8gd29ybGQgaGVsbG8='), null);
  assert.equal(decodeDataUrl('not a data url'), null);
});

test('Store：首次启动新建会话；加版本落盘；不改 currentId；采用 / 撤销', async () => {
  const dir = await mkdtemp(path.join(tmpdir(), 'daimao-store-'));
  try {
    const store = new Store({ dataDir: dir });
    const s = await store.init();
    assert.match(s.id, /^s-\d{8}-\d{6}-[0-9a-f]{6}$/);
    assert.equal(s.currentId, null);
    const dirStat = await stat(path.join(dir, 'sessions'));
    assert.equal(dirStat.mode & 0o777, 0o700);

    const v1 = await store.addVersion({ buffer: fakePng(1024, 1024), kind: 'generate', prompt: '黑猫', utterance: '来只猫', tag: '生成', model: 'qwen-image-2.0', ms: 1834.4 });
    assert.match(v1.id, /^v-/);
    assert.equal(v1.url, `/files/${v1.id}.png`);
    assert.equal(v1.width, 1024);
    assert.equal(v1.ms, 1834);
    assert.equal(v1.parentId, null);
    assert.equal(store.session.currentId, null, '生图不改 currentId');
    const file = path.join(dir, 'images', `${v1.id}.png`);
    assert.deepEqual(await readFile(file), fakePng(1024, 1024));
    assert.equal((await stat(file)).mode & 0o777, 0o600);

    await store.setCurrent(v1.id);
    const v2 = await store.addVersion({ buffer: fakeJpeg(800, 600), kind: 'edit', parentId: v1.id, prompt: '放大', lasso: { bbox: { x: 0, y: 0, w: 0.5, h: 0.5 }, area: 0.2 } });
    assert.equal(v2.url.endsWith('.jpg'), true);
    assert.equal(v2.parentId, v1.id);
    await store.setCurrent(v2.id);
    // 撤销：current 指回 parent
    await store.setCurrent(store.getVersion(v2.id).parentId);
    assert.equal(store.session.currentId, v1.id);
    await store.setCurrent(null);
    assert.equal(store.session.currentId, null);
    assert.equal(await store.setCurrent('v-nope'), null);

    // 落盘内容与内存一致，且没有残留临时文件
    const onDisk = JSON.parse(await readFile(path.join(dir, 'sessions', `${s.id}.json`), 'utf8'));
    assert.equal(onDisk.versions.length, 2);
    assert.equal(onDisk.currentId, null);
    assert.deepEqual((await readdir(path.join(dir, 'sessions'))).filter((n) => n.includes('.tmp')), []);

    // 坏图不收
    await assert.rejects(store.addVersion({ buffer: Buffer.from('not an image at all'), kind: 'import' }), /看不懂/);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test('Store：重启打开最近的会话；新建空会话会复用；会话列表；按 id 打开', async () => {
  const dir = await mkdtemp(path.join(tmpdir(), 'daimao-store-'));
  try {
    let t = Date.parse('2026-12-10T08:00:00Z');
    const now = () => t;
    const a = new Store({ dataDir: dir, now });
    const s1 = await a.init();
    await a.addTurn({ utterance: '一', tag: '生成', text: 'x' });
    t += 1000;
    const again = await a.newSession();
    assert.notEqual(again.id, s1.id);
    const same = await a.newSession();
    assert.equal(same.id, again.id, '已经是空白会话就不再新建');
    t += 1000;
    await a.addVersion({ buffer: fakePng(10, 10), kind: 'import' });
    const s2 = a.session;

    const b = new Store({ dataDir: dir, now });
    const opened = await b.init();
    assert.equal(opened.id, s2.id, '重启后打开最近改过的会话');
    assert.equal(opened.versions.length, 1);

    const list = await b.listSessions();
    assert.deepEqual(list.map((x) => x.id), [s2.id, s1.id]);
    assert.equal(list[0].versions, 1);
    assert.match(list[0].cover, /^\/files\/v-/);
    assert.equal(list[1].cover, null);

    const back = await b.openSession(s1.id);
    assert.equal(back.id, s1.id);
    assert.equal(b.session.turns.length, 1);
    assert.equal(await b.openSession('../../etc/passwd'), null);
    assert.equal(await b.openSession('s-not-there'), null);

    // 坏文件不影响启动
    await writeFile(path.join(dir, 'sessions', 'broken-file.json'), '{坏');
    const c = new Store({ dataDir: dir, now });
    await c.init();
    assert.ok(c.session);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test('Store：轮次最多留 20 条；请求途中切了会话，结果写回原会话', async () => {
  const dir = await mkdtemp(path.join(tmpdir(), 'daimao-store-'));
  try {
    const store = new Store({ dataDir: dir });
    const s1 = await store.init();
    for (let i = 0; i < MAX_TURNS + 5; i += 1) await store.addTurn({ utterance: `第${i}句`, tag: '修改', text: 't' });
    assert.equal(store.session.turns.length, MAX_TURNS);
    assert.equal(store.session.turns[0].utterance, '第5句');

    const s2 = await store.createSession();
    store.session = s2;
    const v = await store.addVersion({ sessionId: s1.id, buffer: fakePng(5, 5), kind: 'generate' });
    await store.addTurn({ sessionId: s1.id, utterance: '迟到的', tag: '生成', text: 'x' });
    assert.equal(store.session.versions.length, 0, '当前会话不受影响');
    const reread = await store.readSession(s1.id);
    assert.equal(reread.versions[0].id, v.id);
    assert.equal(reread.turns.at(-1).utterance, '迟到的');
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
