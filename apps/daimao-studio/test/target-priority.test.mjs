// 派活目标的优先级：原话点名的工具 > 「派给」下拉框手选的 > 默认值
import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveTool } from '../public/js/flow.js';
import { matchTargetInfo } from '../server/translate.mjs';
import { normalizeConfig } from '../server/config.mjs';

const { config } = normalizeConfig({});
const tools = config.tools;

test('服务端：原话点名才算 said，默认值不算', () => {
  assert.deepEqual(matchTargetInfo('编程', '写脚本', config, '让 Claude Code 写个脚本'), { id: 'claude-code', said: true });
  assert.deepEqual(matchTargetInfo('编程', '写脚本', config, '写个脚本把图导出'), { id: config.defaultCodeTool, said: false });
  assert.deepEqual(matchTargetInfo('派活', '默认生图工具', config, '把刚才的提示词交给我设置的生图软件'), { id: 'image-api', said: true });
  assert.equal(matchTargetInfo('派活', '再来一张', config, '再来一张').said, false);
  assert.deepEqual(matchTargetInfo('生成', 'x', config, 'y'), { id: null, said: false });
});

test('编程：原话点名 Claude Code，即使下拉框手选了 Cursor，也派给 Claude Code', () => {
  const r = resolveTool({ tag: '编程', serverTarget: 'claude-code', targetSaid: true, selectedId: 'cursor', tools, config, stage: 5 });
  assert.equal(r.tool.id, 'claude-code');
});

test('编程：原话没点名时，用下拉框手选的桌面工具', () => {
  const r = resolveTool({ tag: '编程', serverTarget: config.defaultCodeTool, targetSaid: false, selectedId: 'cursor', tools, config, stage: 5 });
  assert.equal(r.tool.id, 'cursor');
});

test('编程：点名的工具这一档还没开放 → blocked，不悄悄换成别的', () => {
  const r = resolveTool({ tag: '编程', serverTarget: 'claude-code', targetSaid: true, selectedId: 'image-api', tools, config, stage: 3 });
  assert.equal(r.tool, null);
  assert.equal(r.blocked.id, 'claude-code');
});

test('派活：没点名时用手选的目标；点名时用点名的', () => {
  const sel = resolveTool({ tag: '派活', serverTarget: 'image-api', targetSaid: false, selectedId: 'claude-code', tools, config, stage: 5 });
  assert.equal(sel.tool.id, 'claude-code');
  const said = resolveTool({ tag: '派活', serverTarget: 'image-api', targetSaid: true, selectedId: 'claude-code', tools, config, stage: 5 });
  assert.equal(said.tool.id, 'image-api');
});

test('给模型看的作品目录：家目录写成 ~，录屏时不露用户名', async () => {
  const { tildePath } = await import('../server/app.mjs');
  assert.equal(tildePath('/Users/someone/.daimao-studio/images', '/Users/someone'), '~/.daimao-studio/images');
  assert.equal(tildePath('/Users/someone', '/Users/someone/'), '~');
  assert.equal(tildePath('/Users/someoneelse/x', '/Users/someone'), '/Users/someoneelse/x');
  assert.equal(tildePath('/tmp/daimao/images', '/Users/someone'), '/tmp/daimao/images');
});
