// 配置 normalize / 深合并 / 原子写盘
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, readdir, stat, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import {
  defaultConfig, normalizeConfig, deepMerge, loadConfig, saveConfig, IMAGE_SIZES, toolById,
} from '../server/config.mjs';

test('空配置 → 全部默认值，没有问题', () => {
  const { config, issues } = normalizeConfig(undefined);
  assert.deepEqual(issues, []);
  assert.equal(config.version, 1);
  assert.equal(config.provider.baseUrl, 'https://dashscope.aliyuncs.com');
  assert.deepEqual(config.models, { translate: 'qwen3.8-flash', image: 'qwen-image-2.0', edit: 'qwen-image-2.0', asr: 'qwen3-asr-flash' });
  assert.equal(config.image.size, '1024*1024');
  assert.equal(config.stage, 1);
  assert.deepEqual(config.confirmApply, { 1: false, 2: false, 3: true, 4: true, 5: true });
  assert.deepEqual(config.keys.talk, ['Space', 'KeyV']);
  assert.equal(config.handle.L, 'execute-or-lasso');
  assert.equal(config.defaultImageTool, 'image-api');
  assert.equal(config.defaultCodeTool, 'claude-code');
  assert.deepEqual(config.tools.map((t) => t.id), ['image-api', 'claude-code', 'cursor', 'frontmost']);
  assert.equal(config.tools[0].name, '我的生图软件');
  // 默认工具也是 normalize 过的形状
  const front = toolById(config, 'frontmost');
  assert.deepEqual(front.launch, { command: '', workdir: '', newWindow: false });
  assert.deepEqual(front.app, {});
  assert.equal(front.send, 'none');
  assert.deepEqual(config.tools[0].aliases, []);
  assert.equal('launch' in config.tools[0], false);
});

test('默认配置 normalize 两次结果一样（幂等）', () => {
  const once = normalizeConfig(defaultConfig()).config;
  const twice = normalizeConfig(once);
  assert.deepEqual(twice.config, once);
  assert.deepEqual(twice.issues, []);
});

test('非对象配置 → 默认值并报问题', () => {
  const { config, issues } = normalizeConfig('坏掉了');
  assert.equal(config.stage, 1);
  assert.equal(issues.length, 1);
});

test('坏值回默认并记 issues', () => {
  const { config, issues } = normalizeConfig({
    provider: { baseUrl: 'ftp://nope' },
    models: { translate: '', image: 42 },
    image: { size: '999*999', strictLasso: 'yes' },
    stage: 9,
    ui: { fontScale: 'big' },
    handle: { V: 'fly' },
  });
  assert.equal(config.provider.baseUrl, 'https://dashscope.aliyuncs.com');
  assert.equal(config.models.translate, 'qwen3.8-flash');
  assert.equal(config.models.image, 'qwen-image-2.0');
  assert.equal(config.image.size, '1024*1024');
  assert.equal(config.image.strictLasso, false);
  assert.equal(config.stage, 1);
  assert.equal(config.ui.fontScale, 1);
  assert.equal(config.handle.V, 'talk');
  const paths = issues.map((i) => i.path);
  for (const p of ['provider.baseUrl', 'models.translate', 'models.image', 'image.size', 'image.strictLasso', 'stage', 'ui.fontScale', 'handle.V']) {
    assert.ok(paths.includes(p), `应该报 ${p}`);
  }
  for (const i of issues) assert.match(i.message, /[一-龥]/, 'issue 要是中文');
});

test('好值原样保留：尺寸白名单、档位、去尾斜杠', () => {
  for (const size of IMAGE_SIZES) {
    assert.equal(normalizeConfig({ image: { size } }).config.image.size, size);
  }
  const { config, issues } = normalizeConfig({ stage: 4, provider: { baseUrl: 'https://my.example.com/' }, brief: '  发布会主视觉  ' });
  assert.deepEqual(issues, []);
  assert.equal(config.stage, 4);
  assert.equal(config.provider.baseUrl, 'https://my.example.com');
  assert.equal(config.brief, '发布会主视觉');
});

test('工具：去重、补回生图工具、默认工具失效时回退', () => {
  const { config, issues } = normalizeConfig({
    tools: [
      { id: 'cursor', name: 'Cursor', kind: 'desktop', app: { bundleId: 'x' } },
      { id: 'cursor', name: 'Cursor 2', kind: 'desktop' },
      { id: 'weird', name: '怪', kind: 'spaceship' },
      'not an object',
    ],
    defaultCodeTool: 'nope',
  });
  const ids = config.tools.map((t) => t.id);
  assert.deepEqual(ids, ['image-api', 'cursor', 'cursor-2']);
  assert.equal(config.defaultImageTool, 'image-api');
  assert.equal(config.defaultCodeTool, 'cursor');
  assert.ok(issues.some((i) => i.path === 'tools' && /生图工具/.test(i.message)));
  assert.ok(issues.some((i) => i.path === 'defaultCodeTool'));
  const cursor = toolById(config, 'cursor');
  assert.equal(cursor.send, 'return');
  assert.deepEqual(cursor.launch, { command: '', workdir: '', newWindow: false });
});

test('按键：过滤不认识的键，字符串也当列表', () => {
  const { config, issues } = normalizeConfig({ keys: { talk: ['Space', 'not a key!', 5], execute: 'Enter', cancel: [] } });
  assert.deepEqual(config.keys.talk, ['Space']);
  assert.deepEqual(config.keys.execute, ['Enter']);
  assert.deepEqual(config.keys.cancel, []);
  assert.ok(issues.some((i) => i.path === 'keys.talk'));
});

test('deepMerge：对象逐层合并、数组整体替换、null 回默认、挡掉 __proto__', () => {
  const base = defaultConfig();
  const merged = deepMerge(base, JSON.parse('{"ui":{"recordingMode":true},"keys":{"talk":["KeyB"]},"brief":null,"__proto__":{"polluted":1}}'));
  assert.equal(merged.ui.recordingMode, true);
  assert.equal(merged.ui.showCues, true);
  assert.deepEqual(merged.keys.talk, ['KeyB']);
  assert.deepEqual(merged.keys.execute, ['Enter', 'NumpadEnter']);
  assert.equal('brief' in merged, false);
  assert.equal({}.polluted, undefined);
  const { config } = normalizeConfig(merged);
  assert.equal(config.brief, '');
});

test('saveConfig 原子写盘（0600，不留临时文件），loadConfig 读回', async () => {
  const dir = await mkdtemp(path.join(tmpdir(), 'daimao-config-'));
  try {
    const first = await loadConfig(dir);
    assert.equal(first.existed, false);
    const { config } = await saveConfig(dir, deepMerge(first.config, { stage: 3, image: { size: '1664*928' } }));
    assert.equal(config.stage, 3);
    const st = await stat(path.join(dir, 'config.json'));
    assert.equal(st.mode & 0o777, 0o600);
    assert.deepEqual((await readdir(dir)).filter((n) => n.endsWith('.tmp')), []);
    const again = await loadConfig(dir);
    assert.equal(again.existed, true);
    assert.equal(again.config.stage, 3);
    assert.equal(again.config.image.size, '1664*928');
    const raw = JSON.parse(await readFile(path.join(dir, 'config.json'), 'utf8'));
    assert.equal(raw.version, 1);

    await writeFile(path.join(dir, 'config.json'), '{ 坏 json');
    const broken = await loadConfig(dir);
    assert.equal(broken.config.stage, 1);
    assert.equal(broken.issues.length, 1);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test('config：一个桌面工具都没有时 normalize 幂等，不重复报 defaultCodeTool', () => {
  const first = normalizeConfig({ tools: normalizeConfig({}).config.tools.filter((t) => t.kind !== 'desktop') });
  assert.equal(first.config.defaultCodeTool, '');
  const second = normalizeConfig(first.config);
  assert.equal(second.config.defaultCodeTool, '');
  assert.ok(!second.issues.some((i) => String(i.path || i).includes('defaultCodeTool')), JSON.stringify(second.issues));
});

test('helper：默认四键、原话模式、当前窗口；坏值回默认并记一条', () => {
  const ok = normalizeConfig({});
  assert.deepEqual(ok.config.helper, { keys: { V: 'talk', L: 'lasso-or-send', R: 'jump', S: 'cancel' }, mode: 'raw', target: 'frontmost', autoStartServer: true });
  const custom = normalizeConfig({ helper: { keys: { V: 'cancel', S: 'talk', R: 'cycle', L: 'none' }, mode: 'translate', target: 'cursor', autoStartServer: false } });
  assert.deepEqual(custom.config.helper.keys, { V: 'cancel', L: 'none', R: 'cycle', S: 'talk' });
  assert.equal(custom.config.helper.mode, 'translate');
  assert.equal(custom.config.helper.target, 'cursor');
  assert.equal(custom.config.helper.autoStartServer, false);
  assert.equal(custom.issues.length, 0);
  const bad = normalizeConfig({ helper: { keys: { V: 'fly' }, mode: 'loud', target: 'image-api' } });
  assert.equal(bad.config.helper.keys.V, 'talk');
  assert.equal(bad.config.helper.mode, 'raw');
  assert.equal(bad.config.helper.target, 'frontmost');
  assert.ok(bad.issues.some((i) => i.path === 'helper.target'));
  assert.ok(bad.issues.some((i) => i.path === 'helper.keys.V'));
});
