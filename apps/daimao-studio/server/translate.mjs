// 「人类迷惑发言翻译官」（脚本 03 段）：把口语翻译成 AI 能执行的指令，第一行是分类标签。
import { chatStream } from './providers/dashscope.mjs';

export const TAGS = ['生成', '修改', '派活', '编程', '反问'];

export const SYSTEM_PROMPT = `你是「AI品胜手柄」里的「人类迷惑发言翻译官」。用户用口语提需求，常常模糊、夸张、自相矛盾，例如「五彩斑斓的黑」「低调地炸一下」「简单一点但要有设计感」「再高级一点」。你的工作是把它翻译成 AI 工具能直接执行的指令。

先判断这句话属于哪一类。第一行只输出一个标签（带方括号），第二行起输出正文，不要任何客套话、不要解释、不要 Markdown 列表：
[生成] 要一张新图。当前没有作品图时，所有画面需求都归这一类。正文是一段完整的中文生图提示词：主体、背景、构图、光线、色彩、材质、风格、氛围，80～160 字。把模糊词翻译成具体、看得见的描述，保留用户原意里的硬约束（例如「黑」必须是主色调）。画面本身就是作品：满幅构图，不要写成贴在墙上的海报、相框、样机或展示照，除非用户明确要这种效果。
[修改] 在当前作品图上改。正文是一条改图指令，讲清三件事：改哪里、改成什么样、哪些保持不变，40～120 字。用户圈选了区域时，用「圈选区域内的……」指代，不去猜圈外；用户说「整体」或没指明位置时，针对整张图。
[派活] 用户只是让你把刚才的提示词或结果交给某个工具去执行，例如「把刚才的提示词交给我设置的生图软件，生成一张图」。正文只写一行：要交给的工具名（用户没说就写「默认生图工具」）。
[编程] 写代码、改程序、跑命令一类的需求。正文是一段清楚的编程任务说明，交给编程 Agent 执行。任务要用到作品图时，写明【作品文件】里给出的目录和文件名，不要假设图在当前目录。
[反问] 用户说了「这里」「这个」「那块」之类的指代，但【圈选】是「无」、上下文也看不出指什么。【圈选】是「有」时，这些指代就是圈选区域，一律按[修改]写，不要反问。正文用一句俏皮又礼貌的话反问，例如：请问您说的「这里」具体是哪里？先圈出来，我马上改。

「我再简单补充两句」「再……一点」这类话，默认是在当前作品的上一版基础上继续改。`;

// ---------- 用户消息拼装 ----------

const GRID = [
  ['左上', '正上', '右上'],
  ['左侧', '中间', '右侧'],
  ['左下', '正下', '右下'],
];

const clamp01 = (n) => Math.min(1, Math.max(0, Number(n) || 0));
const pct = (n) => Math.round(clamp01(n) * 100);

// 只认 bbox 四个数都在 0–1、宽高大于 0 的圈选
export function normalizeLasso(lasso) {
  const b = lasso?.bbox;
  if (!b || typeof b !== 'object') return null;
  const nums = [b.x, b.y, b.w, b.h].map(Number);
  if (nums.some((n) => !Number.isFinite(n))) return null;
  let [x, y, w, h] = nums;
  x = clamp01(x); y = clamp01(y);
  w = Math.min(clamp01(w), 1 - x); h = Math.min(clamp01(h), 1 - y);
  if (w <= 0 || h <= 0) return null;
  const areaRaw = Number(lasso.area);
  const area = Number.isFinite(areaRaw) && areaRaw > 0 ? clamp01(areaRaw) : w * h;
  return { bbox: { x, y, w, h }, area };
}

export function regionName(bbox) {
  const cx = bbox.x + bbox.w / 2;
  const cy = bbox.y + bbox.h / 2;
  const col = cx < 1 / 3 ? 0 : cx > 2 / 3 ? 2 : 1;
  const row = cy < 1 / 3 ? 0 : cy > 2 / 3 ? 2 : 1;
  return GRID[row][col];
}

function areaText(area) {
  const p = area * 100;
  if (p < 1) return `${Math.max(0.1, Math.round(p * 10) / 10)}%`;
  return `${Math.round(p)}%`;
}

export function describeLasso(lasso) {
  const l = normalizeLasso(lasso);
  if (!l) return '无';
  const { x, y, w, h } = l.bbox;
  return `有：在画面${regionName(l.bbox)}，x ${pct(x)}%–${pct(x + w)}%，y ${pct(y)}%–${pct(y + h)}%，约占画面 ${areaText(l.area)}`;
}

const oneLine = (s, max = 160) => {
  const t = String(s ?? '').replace(/\s+/g, ' ').trim();
  return t.length > max ? `${t.slice(0, max)}…` : t;
};

// current: { index (1 起), prompt, kind } | null；turns: session.turns
// files: { dir, list: [{ label, name }] } | null —— 编程类任务要知道作品图放在哪（「把这些版本图批量导出」）
export function buildUserMessage({ stage = 1, brief = '', current = null, lasso = null, turns = [], utterance = '', files = null }) {
  let currentText = '无（还没有作品图：画面类需求一律按[生成]写成完整的生图提示词）';
  if (current) {
    const prompt = oneLine(current.prompt, 400);
    const shown = prompt || (current.kind === 'import' ? '（用户导入的图，没有提示词）' : '（没有记录提示词）');
    currentText = `有（v${current.index}），它的提示词：${shown}`;
  }
  const recent = (Array.isArray(turns) ? turns : []).slice(-4);
  const turnsText = recent.length
    ? recent.map((t, i) => `${i + 1}. 原话：${oneLine(t.utterance, 80)} → ${t.tag || '未分类'}：${oneLine(t.text, 160)}`).join('\n')
    : '无';
  return [
    `【剧情档位】第 ${stage} 档`,
    `【作品说明】${oneLine(brief, 600) || '无'}`,
    `【当前作品】${currentText}`,
    `【圈选】${describeLasso(lasso)}`,
    `【最近几轮】${recent.length ? `\n${turnsText}` : turnsText}`,
    ...(files && files.dir && files.list?.length
      ? [`【作品文件】${files.dir}（${files.list.map((f) => `${f.label}=${f.name}`).join('，')}）`]
      : []),
    `【这句原话】${String(utterance ?? '').trim()}`,
  ].join('\n');
}

// ---------- 第一行标签的流式解析 ----------

// 带括号：[生成] 【生成】「生成」(生成)；不带括号的「生成」后面必须紧跟空白 / 冒号 / 行尾，免得把「生成一只猫」误当标签
const TAG_ALT = TAGS.join('|');
const TAG_RE = new RegExp(`^[\\s*#>]*(?:[\\[【「(（]\\s*(${TAG_ALT})\\s*[\\]】」)）]|(${TAG_ALT})(?=\\s|[:：]|$))\\s*[:：]?`);
const LOOKAHEAD = 12;

// push(delta) → [{type:'tag', tag} | {type:'delta', text}]；end() 冲掉剩余。tag 为 null 表示没认出标签（调用方兜底）
export function createTagParser() {
  let decided = false;
  let buffer = '';
  let leading = true; // 正文开头的空白要吃掉
  let tag = null;

  const bodyOut = (text) => {
    let t = text;
    if (leading) {
      t = t.replace(/^\s+/, '');
      if (!t) return [];
      leading = false;
    }
    return [{ type: 'delta', text: t }];
  };

  const decide = (final) => {
    const trimmed = buffer.replace(/^\s+/, '');
    const nl = trimmed.indexOf('\n');
    if (!final && nl === -1 && trimmed.length <= LOOKAHEAD) return [];
    decided = true;
    const firstLine = nl === -1 ? trimmed : trimmed.slice(0, nl);
    const m = firstLine.match(TAG_RE);
    let rest;
    if (m) {
      tag = m[1] || m[2];
      rest = trimmed.slice(m[0].length);
      // 标签同一行剩下的只是收尾符号就去掉
      rest = rest.replace(/^[\]】」)）\s]*/, '');
    } else {
      tag = null;
      rest = trimmed;
    }
    buffer = '';
    return [{ type: 'tag', tag }, ...bodyOut(rest)];
  };

  return {
    get tag() { return tag; },
    get decided() { return decided; },
    push(delta) {
      if (!delta) return [];
      if (decided) return bodyOut(delta);
      buffer += delta;
      return decide(false);
    },
    end() {
      if (decided) return [];
      return decide(true);
    },
  };
}

// ---------- 改图最终指令（DESIGN §3.6，服务端拼） ----------

// marked：输入图上已经画了红圈；只有 lasso 没有标记图时，用文字描述位置
export function buildEditInstruction(instruction, { marked = false, lasso = null } = {}) {
  const ins = String(instruction ?? '').trim().replace(/[。.!！\s]+$/, '');
  if (marked) {
    return `图中红色线圈出的区域就是要修改的位置。${ins}。只改动红圈内的对象，红圈以外的内容保持原样；输出图片里不要出现红色圈线。`;
  }
  const l = normalizeLasso(lasso);
  if (l) {
    const { x, y, w, h } = l.bbox;
    return `只改画面${regionName(l.bbox)}这块区域（横向 ${pct(x)}%–${pct(x + w)}%，纵向 ${pct(y)}%–${pct(y + h)}%）：${ins}。这块区域以外的内容保持原样。`;
  }
  return `${ins}。没提到的部分保持原样。`;
}

// ---------- 派活目标匹配 ----------

function toolNames(tool) {
  return [tool.name, ...(Array.isArray(tool.aliases) ? tool.aliases : [])]
    .map((s) => String(s || '').trim()).filter(Boolean);
}

// 在文字里找工具名 / 别名（不分大小写，长的优先）；kinds 限定工具类型
// 日常词不能当工具叫法：「光标移上去」「前台登录页」不是在点名 Cursor / 当前窗口（旧配置里可能还存着）
const GENERIC_ALIASES = new Set(['光标', '前台']);
const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function mentions(hay, name) {
  // 纯英文数字的叫法按词边界匹配：cursor 不该命中「custom-cursor 样式」里的半个词以外的东西
  if (/^[a-z0-9 ._-]+$/.test(name)) return new RegExp(`(^|[^a-z0-9_-])${escapeRe(name)}($|[^a-z0-9_-])`).test(hay);
  return hay.includes(name);
}

export function findTool(config, texts, { kinds = null } = {}) {
  const hay = texts.map((t) => String(t || '').toLowerCase()).join('\n');
  const entries = [];
  for (const tool of config.tools || []) {
    if (!tool.enabled) continue;
    if (kinds && !kinds.includes(tool.kind)) continue;
    for (const name of toolNames(tool)) {
      const n = name.toLowerCase().trim();
      if (n && !GENERIC_ALIASES.has(n)) entries.push({ id: tool.id, name: n });
    }
  }
  entries.sort((a, b) => b.name.length - a.name.length);
  for (const e of entries) if (mentions(hay, e.name)) return e.id;
  return null;
}

// 派活：模型正文就是一行工具名，可以一起看；编程：正文是模型写的任务说明，里面的词不算点名，只看用户原话
export function matchTarget(tag, text, config, utterance = '') {
  return matchTargetInfo(tag, text, config, utterance).id;
}

// 用户嘴里的「我设置的生图软件」这类说法：指的是默认生图工具（脚本镜 35 的原话）
const IMAGE_TOOL_WORDS = ['生图软件', '生图工具', '画图软件', '出图软件'];

// said：用户原话里点名了这个工具（只看原话：派活时模型正文没点名也会写「默认生图工具」，不能算用户说的）；
// false 表示只是模型推断或默认值。前端据此决定：点名了就按点名的派，没点名才用「派给」下拉框里手选的目标。
export function matchTargetInfo(tag, text, config, utterance = '') {
  if (tag === '派活') {
    const said = findTool(config, [utterance])
      || (IMAGE_TOOL_WORDS.some((w) => String(utterance || '').includes(w)) ? config.defaultImageTool || null : null);
    return { id: said || findTool(config, [text]) || config.defaultImageTool || null, said: !!said };
  }
  if (tag === '编程') {
    const hit = findTool(config, [utterance], { kinds: ['desktop'] });
    return { id: hit || config.defaultCodeTool || null, said: !!hit };
  }
  return { id: null, said: false };
}

const ASK_BACK_FIX = '补充：用户已经在画面上圈选了区域（见【圈选】），「这里」「这个」「那块」指的就是圈选区域。不要反问，按[修改]输出。';

// ---------- 一次翻译 ----------

// session: store 的会话；emit(event, data)；返回 done 的数据
export async function runTranslate({
  config, session, apiKey, utterance, stage, lasso, baseVersionId, imagesDir = '', signal, emit = () => {},
  fetchImpl = globalThis.fetch, now = () => Date.now(),
}) {
  const versions = session?.versions || [];
  const st = Number.isInteger(Number(stage)) && Number(stage) >= 1 && Number(stage) <= 5 ? Number(stage) : config.stage;
  const baseId = baseVersionId && versions.some((v) => v.id === baseVersionId) ? baseVersionId : session?.currentId;
  const idx = versions.findIndex((v) => v.id === baseId);
  // 第 1 档（翻译官）不显示画面，提示词是拿去别的工具用的：不让会话里已有的作品把它带成「修改」
  const current = st !== 1 && idx >= 0 ? { index: idx + 1, prompt: versions[idx].prompt, kind: versions[idx].kind } : null;

  // 作品文件：最近 12 版的文件名（编程任务「把这些版本图批量导出」要知道图在哪）
  const fileList = imagesDir ? versions.slice(-12).map((v) => {
    const name = String(v.url || '').split('/').pop() || `${v.id}.png`;
    return { label: `v${versions.indexOf(v) + 1}`, name };
  }) : [];
  const userMessage = buildUserMessage({
    stage: st, brief: config.brief, current, lasso, turns: session?.turns || [], utterance,
    files: fileList.length ? { dir: imagesDir, list: fileList } : null,
  });
  const fallbackTag = current ? '修改' : '生成';
  const hasLasso = !!(lasso && lasso.bbox && current);

  // 跑一遍流式翻译。guardAskBack：已经圈了还反问时，不把这次输出发给前端，直接中断（外面会带纠正说明重来一次）
  const attempt = async (messages, guardAskBack) => {
    const parser = createTagParser();
    const inner = new AbortController();
    const onOuterAbort = () => inner.abort(signal.reason);
    if (signal) {
      if (signal.aborted) inner.abort(signal.reason);
      else signal.addEventListener('abort', onOuterAbort, { once: true });
    }
    let body = '';
    let tagSent = null;
    let askBackBlocked = false;
    const handle = (items) => {
      for (const it of items) {
        if (askBackBlocked) return;
        if (it.type === 'tag') {
          // 没有作品图时不存在「修改」：模型偶尔会因为「改成」两个字判成修改，这里纠正成生成
          const tag = it.tag === '修改' && !current ? '生成' : (it.tag || fallbackTag);
          if (guardAskBack && tag === '反问') { askBackBlocked = true; inner.abort(); return; }
          tagSent = tag;
          emit('tag', { tag: tagSent });
        } else if (it.type === 'delta') {
          body += it.text;
          emit('delta', { text: it.text });
        }
      }
    };
    try {
      const result = await chatStream({
        baseUrl: config.provider.baseUrl,
        apiKey,
        model: config.models.translate,
        messages,
        signal: inner.signal,
        fetchImpl,
        now,
        maxTokens: 800,
        onDelta: (piece) => handle(parser.push(piece)),
      });
      handle(parser.end());
      if (askBackBlocked) return { askBackBlocked };
      return { result, body, tagSent };
    } catch (e) {
      if (askBackBlocked && !signal?.aborted) return { askBackBlocked };
      throw e;
    } finally {
      if (signal) signal.removeEventListener('abort', onOuterAbort);
    }
  };

  const baseMessages = [{ role: 'system', content: SYSTEM_PROMPT }, { role: 'user', content: userMessage }];
  let out = await attempt(baseMessages, hasLasso);
  let retried = false;
  if (out.askBackBlocked) {
    retried = true;
    out = await attempt([...baseMessages, { role: 'user', content: ASK_BACK_FIX }], false);
  }
  let { tagSent } = out;
  if (!tagSent) {
    tagSent = fallbackTag;
    emit('tag', { tag: tagSent });
  }
  const text = out.body.trim();
  const done = { tag: tagSent, text, ms: out.result.ms, firstMs: out.result.firstMs, model: out.result.model };
  if (retried) done.retried = true;
  const target = matchTargetInfo(tagSent, text, config, utterance);
  if (target.id) { done.target = target.id; done.targetSaid = target.said; }
  return { ...done, userMessage };
}
