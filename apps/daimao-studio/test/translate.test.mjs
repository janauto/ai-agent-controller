// 翻译：标签流式解析、用户消息拼装、派活目标、改图指令、整次翻译（mock fetch）
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  createTagParser, buildUserMessage, describeLasso, regionName, matchTarget, buildEditInstruction, runTranslate,
  normalizeLasso, SYSTEM_PROMPT,
} from '../server/translate.mjs';
import { normalizeConfig } from '../server/config.mjs';

// 把一串 delta 喂给解析器，收集事件
function feed(chunks) {
  const p = createTagParser();
  const events = [];
  for (const c of chunks) events.push(...p.push(c));
  events.push(...p.end());
  const tags = events.filter((e) => e.type === 'tag');
  const body = events.filter((e) => e.type === 'delta').map((e) => e.text).join('');
  return { events, tags, body, tag: tags[0]?.tag };
}

test('标签：[生成] 单独一行', () => {
  const r = feed(['[生成]\n', '一只黑猫']);
  assert.equal(r.tag, '生成');
  assert.equal(r.body, '一只黑猫');
  assert.equal(r.tags.length, 1);
  assert.equal(r.events[0].type, 'tag', 'tag 事件必须最先发');
});

test('标签跨多个 delta 到达（一个字一个字来）', () => {
  const text = '[修改]\n圈选区域内的杯子放大到原来的 1.5 倍，其余保持不变。';
  const r = feed([...text]);
  assert.equal(r.tag, '修改');
  assert.equal(r.body, '圈选区域内的杯子放大到原来的 1.5 倍，其余保持不变。');
  assert.equal(r.events[0].type, 'tag');
});

test('标签在中间被切开：「[派」+「活]\\n我的生图软件」', () => {
  const r = feed(['[派', '活]', '\n我的生图', '软件']);
  assert.equal(r.tag, '派活');
  assert.equal(r.body, '我的生图软件');
});

test('全角括号【编程】、「反问」、没有括号的 生成', () => {
  assert.equal(feed(['【编程】\n写个脚本']).tag, '编程');
  assert.equal(feed(['「反问」请问您说的「这里」是哪里？']).tag, '反问');
  const bare = feed(['生成\n', '黑色背景上的彩色光斑']);
  assert.equal(bare.tag, '生成');
  assert.equal(bare.body, '黑色背景上的彩色光斑');
  const colon = feed(['修改：把背景换成深蓝']);
  assert.equal(colon.tag, '修改');
  assert.equal(colon.body, '把背景换成深蓝');
});

test('标签和正文在同一行，且超过 12 个字还没换行', () => {
  const r = feed(['[生成] 一张发布会主视觉，宇宙', '大爆炸']);
  assert.equal(r.tag, '生成');
  assert.equal(r.body, '一张发布会主视觉，宇宙大爆炸');
});

test('开头有空行和空格也能认出标签', () => {
  const r = feed(['\n\n  ', '[生成]', '\n\n  正文']);
  assert.equal(r.tag, '生成');
  assert.equal(r.body, '正文');
});

test('没有标签 → tag 为 null（由调用方兜底），正文一个字不丢', () => {
  const r = feed(['一只五彩斑斓的黑色', '猫咪坐在窗台上，背景是夜色']);
  assert.equal(r.tag, null);
  assert.equal(r.body, '一只五彩斑斓的黑色猫咪坐在窗台上，背景是夜色');
  // 「生成一只猫」这种不该被当成标签
  const r2 = feed(['生成一只猫咪坐在窗台上看月亮']);
  assert.equal(r2.tag, null);
  assert.equal(r2.body, '生成一只猫咪坐在窗台上看月亮');
});

test('很短的输出：流结束时才判断', () => {
  const r = feed(['[反问]']);
  assert.equal(r.tag, '反问');
  assert.equal(r.body, '');
  const r2 = feed(['好的']);
  assert.equal(r2.tag, null);
  assert.equal(r2.body, '好的');
});

test('九宫格位置', () => {
  assert.equal(regionName({ x: 0.7, y: 0.05, w: 0.2, h: 0.2 }), '右上');
  assert.equal(regionName({ x: 0.4, y: 0.4, w: 0.2, h: 0.2 }), '中间');
  assert.equal(regionName({ x: 0, y: 0.8, w: 0.1, h: 0.1 }), '左下');
  assert.equal(regionName({ x: 0.4, y: 0.8, w: 0.2, h: 0.1 }), '正下');
  assert.equal(regionName({ x: 0.05, y: 0.4, w: 0.2, h: 0.2 }), '左侧');
});

test('圈选描述：范围、面积、坏数据算没圈', () => {
  assert.equal(describeLasso({ bbox: { x: 0.6, y: 0.1, w: 0.26, h: 0.25 }, area: 0.058 }), '有：在画面右上，x 60%–86%，y 10%–35%，约占画面 6%');
  // 中心 x 在 65%，还算「正上」
  assert.equal(describeLasso({ bbox: { x: 0.52, y: 0.1, w: 0.26, h: 0.25 }, area: 0.058 }), '有：在画面正上，x 52%–78%，y 10%–35%，约占画面 6%');
  assert.equal(describeLasso({ bbox: { x: 0.5, y: 0.5, w: 0.05, h: 0.05 }, area: 0.004 }), '有：在画面中间，x 50%–55%，y 50%–55%，约占画面 0.4%');
  assert.equal(describeLasso(null), '无');
  assert.equal(describeLasso({ bbox: { x: 'a', y: 0, w: 1, h: 1 } }), '无');
  assert.equal(describeLasso({ bbox: { x: 0.2, y: 0.2, w: 0, h: 0.5 } }), '无');
  // 没给 area 用 bbox 面积
  assert.equal(normalizeLasso({ bbox: { x: 0, y: 0, w: 0.5, h: 0.5 } }).area, 0.25);
});

test('用户消息：有作品、有圈选、最近 4 轮', () => {
  const turns = Array.from({ length: 6 }, (_, i) => ({ utterance: `原话${i + 1}`, tag: '修改', text: `正文${i + 1}` }));
  const msg = buildUserMessage({
    stage: 4,
    brief: '发布会主视觉',
    current: { index: 3, prompt: '黑色背景，彩色光斑', kind: 'generate' },
    lasso: { bbox: { x: 0.1, y: 0.7, w: 0.2, h: 0.2 }, area: 0.03 },
    turns,
    utterance: '把这个放大一点',
  });
  const lines = msg.split('\n');
  assert.equal(lines[0], '【剧情档位】第 4 档');
  assert.equal(lines[1], '【作品说明】发布会主视觉');
  assert.equal(lines[2], '【当前作品】有（v3），它的提示词：黑色背景，彩色光斑');
  assert.equal(lines[3], '【圈选】有：在画面左下，x 10%–30%，y 70%–90%，约占画面 3%');
  assert.equal(lines[4], '【最近几轮】');
  assert.equal(lines[5], '1. 原话：原话3 → 修改：正文3');
  assert.equal(lines[8], '4. 原话：原话6 → 修改：正文6');
  assert.equal(lines[9], '【这句原话】把这个放大一点');
  assert.equal(msg.includes('原话2'), false);
});

test('用户消息：什么都没有', () => {
  const msg = buildUserMessage({ stage: 1, utterance: '帮我把背景改成五彩斑斓的黑' });
  assert.equal(msg, [
    '【剧情档位】第 1 档',
    '【作品说明】无',
    '【当前作品】无（还没有作品图：画面类需求一律按[生成]写成完整的生图提示词）',
    '【圈选】无',
    '【最近几轮】无',
    '【这句原话】帮我把背景改成五彩斑斓的黑',
  ].join('\n'));
  const imported = buildUserMessage({ current: { index: 1, prompt: '', kind: 'import' }, utterance: 'x' });
  assert.match(imported, /【当前作品】有（v1），它的提示词：（用户导入的图，没有提示词）/);
});

test('派活目标：按名字 / 别名匹配，找不到用默认；编程默认编程工具', () => {
  const { config } = normalizeConfig({});
  assert.equal(matchTarget('派活', '默认生图工具', config, '把刚才的提示词交给我设置的生图软件'), 'image-api');
  assert.equal(matchTarget('派活', '我的生图软件', config), 'image-api');
  assert.equal(matchTarget('派活', 'Cursor', config), 'cursor');
  assert.equal(matchTarget('派活', '克劳德', config), 'claude-code');
  assert.equal(matchTarget('编程', '写一个批量导出脚本', config, '让 Claude Code 写个脚本'), 'claude-code');
  assert.equal(matchTarget('编程', '写一个脚本', config, '写个脚本'), 'claude-code');
  assert.equal(matchTarget('编程', '写个脚本', config, '用 cursor 写'), 'cursor');
  assert.equal(matchTarget('生成', 'Cursor', config), null);
  // 停用的工具不匹配
  const off = normalizeConfig({ tools: [...config.tools.map((t) => (t.id === 'cursor' ? { ...t, enabled: false } : t))] }).config;
  assert.equal(matchTarget('派活', 'Cursor', off), 'image-api');
});

test('改图最终指令：红圈 / 只有范围 / 无圈选', () => {
  assert.equal(
    buildEditInstruction('把圈选区域内的杯子放大一点。', { marked: true }),
    '图中红色线圈出的区域就是要修改的位置。把圈选区域内的杯子放大一点。只改动红圈内的对象，红圈以外的内容保持原样；输出图片里不要出现红色圈线。',
  );
  assert.equal(buildEditInstruction('整体再高级一点', {}), '整体再高级一点。没提到的部分保持原样。');
  const ranged = buildEditInstruction('放大', { lasso: { bbox: { x: 0.6, y: 0.6, w: 0.3, h: 0.3 } } });
  assert.match(ranged, /^只改画面右下这块区域（横向 60%–90%，纵向 60%–90%）：放大。/);
});

test('系统提示词含五个标签', () => {
  for (const t of ['[生成]', '[修改]', '[派活]', '[编程]', '[反问]']) assert.ok(SYSTEM_PROMPT.includes(t));
});

// ---------- 整次翻译（mock 流式接口） ----------

function sseResponse(chunks) {
  const enc = new TextEncoder();
  return new Response(new ReadableStream({
    start(ctrl) {
      for (const c of chunks) ctrl.enqueue(enc.encode(c));
      ctrl.close();
    },
  }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
}
const chunk = (obj) => `data: ${JSON.stringify(obj)}\n\n`;
const delta = (content, extra = {}) => chunk({ id: 'chatcmpl-1', choices: [{ delta: { content, ...extra } }] });

test('runTranslate：拼消息、关思考、忽略 reasoning、发 tag/delta，done 带 target', async () => {
  const { config } = normalizeConfig({});
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push({ url, body: JSON.parse(init.body), auth: init.headers.Authorization });
    return sseResponse([
      chunk({ choices: [{ delta: { reasoning_content: '我想想……' } }] }),
      delta('[派'), delta('活]\n'), delta('我的生图软件'),
      chunk({ choices: [], usage: { total_tokens: 10 } }),
      'data: [DONE]\n\n',
    ]);
  };
  const events = [];
  const session = { versions: [{ id: 'v1', prompt: '黑色背景', kind: 'generate' }], currentId: 'v1', turns: [] };
  const done = await runTranslate({
    config, session, apiKey: 'sk-test0000000000', utterance: '把刚才的提示词交给我设置的生图软件，生成一张图', stage: 2,
    emit: (e, d) => events.push([e, d]), fetchImpl,
  });
  assert.equal(calls.length, 1);
  assert.match(calls[0].url, /\/compatible-mode\/v1\/chat\/completions$/);
  assert.equal(calls[0].body.stream, true);
  assert.equal(calls[0].body.enable_thinking, false);
  assert.equal(calls[0].body.model, 'qwen3.8-flash');
  assert.equal(calls[0].body.messages[0].role, 'system');
  assert.match(calls[0].body.messages[1].content, /【当前作品】有（v1），它的提示词：黑色背景/);
  assert.match(calls[0].body.messages[1].content, /【剧情档位】第 2 档/);
  assert.equal(calls[0].auth, 'Bearer sk-test0000000000');
  assert.deepEqual(events, [['tag', { tag: '派活' }], ['delta', { text: '我的生图软件' }]]);
  assert.equal(done.tag, '派活');
  assert.equal(done.text, '我的生图软件');
  assert.equal(done.target, 'image-api');
  assert.equal(done.model, 'qwen3.8-flash');
  assert.ok(Number.isFinite(done.ms) && Number.isFinite(done.firstMs));
});

test('runTranslate：没标签时按有无作品图兜底', async () => {
  const { config } = normalizeConfig({});
  const fetchImpl = async () => sseResponse([delta('把背景换成纯黑，其余不变'), 'data: [DONE]\n\n']);
  const withImage = await runTranslate({
    config, session: { versions: [{ id: 'v1', prompt: 'x' }], currentId: 'v1', turns: [] }, apiKey: 'k'.repeat(10), utterance: '黑一点', stage: 2, fetchImpl,
  });
  assert.equal(withImage.tag, '修改');
  assert.equal(withImage.target, undefined);
  const events = [];
  const noImage = await runTranslate({
    config, session: { versions: [], currentId: null, turns: [] }, apiKey: 'k'.repeat(10), utterance: '黑一点', fetchImpl, emit: (e, d) => events.push([e, d]),
  });
  assert.equal(noImage.tag, '生成');
  assert.deepEqual(events[0], ['tag', { tag: '生成' }]);
});

test('runTranslate：已经圈选却判成反问 → 不发给前端，带纠正说明重翻一次', async () => {
  const { config } = normalizeConfig({});
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push(JSON.parse(init.body));
    if (calls.length === 1) {
      return sseResponse([delta('[反问]\n'), delta('请问您说的「这个」是哪里？'), 'data: [DONE]\n\n']);
    }
    return sseResponse([delta('[修改]\n'), delta('圈选区域内的主体放大 1.3 倍，其余不变'), 'data: [DONE]\n\n']);
  };
  const events = [];
  const session = { versions: [{ id: 'v1', prompt: '黑色背景', kind: 'generate' }], currentId: 'v1', turns: [] };
  const done = await runTranslate({
    config, session, apiKey: 'k'.repeat(10), utterance: '把这个放大一点', stage: 4,
    lasso: { bbox: { x: 0.3, y: 0.3, w: 0.4, h: 0.4 }, area: 0.12 },
    emit: (e, d) => events.push([e, d]), fetchImpl,
  });
  assert.equal(calls.length, 2);
  assert.equal(calls[1].messages.length, 3);
  assert.match(calls[1].messages[2].content, /不要反问/);
  assert.deepEqual(events, [['tag', { tag: '修改' }], ['delta', { text: '圈选区域内的主体放大 1.3 倍，其余不变' }]]);
  assert.equal(done.tag, '修改');
  assert.equal(done.retried, true);
});

test('runTranslate：没圈选时反问照常发出，不重试', async () => {
  const { config } = normalizeConfig({});
  let n = 0;
  const fetchImpl = async () => { n++; return sseResponse([delta('[反问]\n'), delta('先圈出来'), 'data: [DONE]\n\n']); };
  const done = await runTranslate({
    config, session: { versions: [{ id: 'v1', prompt: 'x' }], currentId: 'v1', turns: [] }, apiKey: 'k'.repeat(10), utterance: '就这里啊', stage: 4, fetchImpl,
  });
  assert.equal(n, 1);
  assert.equal(done.tag, '反问');
  assert.equal(done.retried, undefined);
});

test('runTranslate：没有作品图时「修改」纠正成「生成」', async () => {
  const { config } = normalizeConfig({});
  const fetchImpl = async () => sseResponse([delta('[修改]\n'), delta('纯黑背景，彩色微光'), 'data: [DONE]\n\n']);
  const done = await runTranslate({
    config, session: { versions: [], currentId: null, turns: [] }, apiKey: 'k'.repeat(10), utterance: '帮我把背景改成五彩斑斓的黑', fetchImpl,
  });
  assert.equal(done.tag, '生成');
});

test('runTranslate：第 1 档不带当前作品（翻译官不看画面）', async () => {
  const { config } = normalizeConfig({});
  const calls = [];
  const fetchImpl = async (url, init) => { calls.push(JSON.parse(init.body)); return sseResponse([delta('[生成]\n'), delta('纯黑背景'), 'data: [DONE]\n\n']); };
  const done = await runTranslate({
    config, session: { versions: [{ id: 'v1', prompt: '旧图' }], currentId: 'v1', turns: [] }, apiKey: 'k'.repeat(10),
    utterance: '帮我把背景改成五彩斑斓的黑', stage: 1, fetchImpl,
  });
  assert.match(calls[0].messages[1].content, /【当前作品】无/);
  assert.equal(done.tag, '生成');
});

test('matchTarget：编程只看用户原话；「光标」「前台」这种日常词不算点名；英文叫法按词边界', async () => {
  const { matchTarget } = await import('../server/translate.mjs');
  const { config } = normalizeConfig({});
  assert.equal(matchTarget('编程', '写个前端：自定义 cursor 样式', config, '做个按钮，光标移上去就发光'), 'claude-code');
  assert.equal(matchTarget('编程', '登录页', config, '帮我写个前台登录页'), 'claude-code');
  assert.equal(matchTarget('编程', 'x', config, '让 Cursor 改一下这个函数'), 'cursor');
  assert.equal(matchTarget('编程', 'x', config, '让 Claude Code 写个脚本'), 'claude-code');
  assert.equal(matchTarget('编程', 'x', config, '加一个 precursor 字段'), 'claude-code');
  const legacy = normalizeConfig({ tools: config.tools.map((t) => (t.id === 'cursor' ? { ...t, aliases: ['cursor', '光标'] } : t)) }).config;
  assert.equal(matchTarget('编程', 'x', legacy, '光标移上去就发光'), 'claude-code');
});

test('用户消息：有作品时带【作品文件】目录和版本文件名；编程任务能知道图在哪', async () => {
  const { config } = normalizeConfig({});
  const calls = [];
  const fetchImpl = async (url, init) => { calls.push(JSON.parse(init.body)); return sseResponse([delta('[编程]\n'), delta('写脚本'), 'data: [DONE]\n\n']); };
  const session = { versions: [{ id: 'v-a', url: '/files/v-a.png', prompt: 'x' }, { id: 'v-b', url: '/files/v-b.png', prompt: 'y' }], currentId: 'v-b', turns: [] };
  await runTranslate({ config, session, apiKey: 'k'.repeat(10), utterance: '让 Claude Code 把这些版本图批量导出成 1080p', stage: 5, imagesDir: '/Users/me/.daimao-studio/images', fetchImpl });
  assert.match(calls[0].messages[1].content, /【作品文件】\/Users\/me\/\.daimao-studio\/images（v1=v-a\.png，v2=v-b\.png）/);
  assert.match(calls[0].messages[0].content, /【作品文件】里给出的目录/);
});
