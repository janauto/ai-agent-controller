// 投递：演练模式只算步骤；真投递时按 开终端 → 切前台 → 粘贴 → 回车 → 还原剪贴板 的顺序调用（全部 mock）
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deliver, commandFileBody, shellQuote, isDryRun } from '../server/deliver.mjs';
import { normalizeConfig, toolById } from '../server/config.mjs';

const { config } = normalizeConfig({});

function fakeExec({ front = { bundleId: 'com.apple.Terminal', name: 'Terminal' } } = {}) {
  const calls = [];
  return {
    calls,
    osascript: async (lines, args = []) => {
      const script = lines.join('\n');
      if (script.includes('frontmost is true')) { calls.push(['front']); return `${front.bundleId}\t${front.name}`; }
      if (script.includes('keystroke "v"')) { calls.push(['paste', args[0]]); return ''; }
      if (script.includes('key code 36')) { calls.push(['key']); return ''; }
      calls.push(['osascript', script]);
      return '';
    },
    open: async (args) => { calls.push(['open', ...args]); },
    pbpaste: async () => '原来的剪贴板',
    pbcopy: async (t) => { calls.push(['restore', t]); return true; },
    writeCommandFile: async (file, body) => { calls.push(['write', body]); return file; },
    sleep: async () => {},
  };
}

test('演练模式：不调用任何系统命令，只给步骤', async () => {
  const exec = fakeExec();
  const r = await deliver(toolById(config, 'claude-code'), '写个脚本', { dryRun: true, exec });
  assert.equal(r.dryRun, true);
  assert.deepEqual(r.steps, ['（演练）开终端窗口：claude', '（演练）切到 终端', '（演练）粘贴 4 个字', '（演练）回车发送']);
  assert.deepEqual(exec.calls, []);
});

test('真投递顺序：开终端 → 切前台 → 粘贴 → 回车 → 还原剪贴板', async () => {
  const exec = fakeExec();
  const r = await deliver(toolById(config, 'claude-code'), '写个脚本', { dryRun: false, exec });
  assert.equal(r.dryRun, false);
  const kinds = exec.calls.map((c) => c[0]);
  assert.deepEqual(kinds, ['write', 'open', 'open', 'front', 'paste', 'key', 'restore']);
  assert.match(exec.calls[0][1], /exec claude/);
  assert.deepEqual(exec.calls[2], ['open', '-b', 'com.apple.Terminal']);
  assert.deepEqual(exec.calls[4], ['paste', '写个脚本']);
  assert.deepEqual(exec.calls[6], ['restore', '原来的剪贴板']);
  assert.deepEqual(r.steps, ['开终端窗口：claude', '切到 终端', '粘贴 4 个字', '回车发送']);
});

test('当前窗口工具：不切应用、按设置不回车；send 参数可覆盖', async () => {
  const exec = fakeExec();
  const r = await deliver(toolById(config, 'frontmost'), 'hello', { dryRun: false, exec });
  assert.deepEqual(r.steps, ['跟着前台走', '粘贴 5 个字', '按设置不自动发送']);
  const r2 = await deliver(toolById(config, 'frontmost'), 'hello', { dryRun: true, send: 'cmd-return' });
  assert.equal(r2.steps.at(-1), '（演练）⌘回车发送');
});

test('目标应用一直不到前台 → 报 activate 步骤错误', async () => {
  const exec = fakeExec({ front: { bundleId: 'com.google.Chrome', name: 'Google Chrome' } });
  const cursor = toolById(config, 'cursor');
  const started = Date.now();
  await assert.rejects(deliver(cursor, 'x', { dryRun: false, exec }), (e) => e.step === 'activate' && /没有到前台/.test(e.message));
  assert.ok(Date.now() - started < 5000);
});

test('生图工具和空文字不能投递', async () => {
  await assert.rejects(deliver(toolById(config, 'image-api'), 'x', { dryRun: true }), /不是桌面工具/);
  await assert.rejects(deliver(toolById(config, 'cursor'), '   ', { dryRun: true }), /空的/);
});

test('辅助函数', () => {
  assert.equal(shellQuote("it's"), `'it'\\''s'`);
  assert.match(commandFileBody({ launch: { workdir: '/tmp/a b' } }, 'claude'), /cd '\/tmp\/a b' \|\| exit 1\nexec claude/);
  assert.equal(isDryRun({ DAIMAO_DRY_RUN: '1' }), true);
  assert.equal(isDryRun({}), false);
});

test('终端工具没填启动命令：只粘贴不回车（不让 shell 执行模型写的文字）', async () => {
  const exec = fakeExec();
  const tool = { id: 'term', name: '终端', kind: 'desktop', app: { bundleId: 'com.apple.Terminal', name: '终端' }, launch: { command: '' }, send: 'return', enabled: true };
  const r = await deliver(tool, 'rm -rf ~/x', { dryRun: false, exec });
  assert.equal(r.send, 'none');
  assert.ok(!exec.calls.some((c) => c[0] === 'key'));
  assert.match(r.steps.at(-1), /只粘贴、不回车/);
});

test('填了启动命令就新开窗口跑它（newWindow:false 不再让命令被静默忽略）', async () => {
  const exec = fakeExec();
  const tool = { id: 'codex', name: 'Codex', kind: 'desktop', app: { bundleId: 'com.apple.Terminal', name: '终端' }, launch: { command: 'codex', workdir: '', newWindow: false }, send: 'return', enabled: true };
  const r = await deliver(tool, '写个脚本', { dryRun: false, exec });
  assert.equal(exec.calls[0][0], 'write');
  assert.match(exec.calls[0][1], /exec codex/);
  assert.ok(exec.calls.some((c) => c[0] === 'key'));
  assert.equal(r.steps[0], '开终端窗口：codex');
});

test('取消后不再粘贴、不再回车', async () => {
  const exec = fakeExec();
  const ctrl = new AbortController();
  exec.sleep = async () => { ctrl.abort(); };
  await assert.rejects(
    deliver(toolById(config, 'claude-code'), '写个脚本', { dryRun: false, exec, signal: ctrl.signal }),
    (e) => e.kind === 'aborted',
  );
  assert.ok(!exec.calls.some((c) => c[0] === 'paste' || c[0] === 'key'));
});

test('剪贴板里是密码管理器的隐藏内容：不读也不还原', async () => {
  const exec = fakeExec();
  exec.clipboardTypes = async () => ['public.utf8-plain-text', 'org.nspasteboard.ConcealedType'];
  exec.pbpaste = async () => { throw new Error('不该读'); };
  const r = await deliver(toolById(config, 'claude-code'), '写个脚本', { dryRun: false, exec });
  assert.ok(!exec.calls.some((c) => c[0] === 'restore'));
  assert.match(r.steps.at(-1), /没有还原/);
});
