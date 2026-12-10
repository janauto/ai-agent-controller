// 配置：默认值写在代码里，用户配置放 <数据目录>/config.json。
// 读盘、接口写入都先 normalize：坏值回默认并记进 issues，不让坏配置拖垮服务。
import { readFile, writeFile, mkdir, rename, chmod } from 'node:fs/promises';
import path from 'node:path';

export const CONFIG_VERSION = 1;
export const IMAGE_SIZES = ['1024*1024', '1328*1328', '1664*928', '928*1664'];
export const SEND_KEYS = ['return', 'cmd-return', 'none'];
export const TOOL_KINDS = ['image-api', 'desktop'];
export const KEY_ACTIONS = ['talk', 'execute', 'cancel', 'lasso', 'cycle', 'compare'];
export const HANDLE_BUTTONS = ['V', 'L', 'R', 'S'];
export const HANDLE_ACTIONS = ['talk', 'execute', 'execute-or-lasso', 'lasso', 'cycle', 'cancel', 'compare', 'none'];
export const STAGES = [1, 2, 3, 4, 5];
// 菜单栏助手（后台）里四个键各做什么。L / R 兼做鼠标左右键：跳转 / 换目标要按住 0.5 秒才算，免得点鼠标就触发
export const HELPER_ACTIONS = ['talk', 'lasso-or-send', 'jump', 'cycle', 'cancel', 'none'];
export const HELPER_MODES = ['raw', 'translate'];

export function defaultTools() {
  return [
    { id: 'image-api', name: '我的生图软件', kind: 'image-api', note: '百炼 qwen-image，结果回到工作台', enabled: true },
    {
      id: 'claude-code', name: 'Claude Code', kind: 'desktop', aliases: ['claude', '克劳德'],
      app: { bundleId: 'com.apple.Terminal', name: '终端' },
      launch: { command: 'claude', workdir: '', newWindow: true },
      send: 'return', enabled: true, note: '在「终端」新开窗口跑 claude，再把任务贴进去回车',
    },
    {
      id: 'cursor', name: 'Cursor', kind: 'desktop', aliases: ['cursor'],
      app: { bundleId: 'com.todesktop.230313mzl4w4u92', name: 'Cursor' },
      launch: { command: '', workdir: '', newWindow: false },
      send: 'return', enabled: true, note: '焦点要先落在 Cursor 的 AI 输入框里',
    },
    {
      id: 'frontmost', name: '当前窗口', kind: 'desktop', aliases: [],
      app: {}, launch: {}, send: 'none', enabled: true, note: '不切应用，直接贴到当前最前面的窗口，不自动回车',
    },
  ];
}

export function defaultConfig() {
  return {
    version: CONFIG_VERSION,
    provider: { baseUrl: 'https://dashscope.aliyuncs.com' },
    models: { translate: 'qwen3.8-flash', image: 'qwen-image-2.0', edit: 'qwen-image-2.0', asr: 'qwen3-asr-flash' },
    image: { size: '1024*1024', strictLasso: false },
    asr: { language: 'zh', hotwords: 'AI品胜手柄, 品胜, 五彩斑斓的黑, 生图软件, 提示词, 圈选, Claude Code, Cursor, Codex' },
    brief: '',
    stage: 1,
    confirmApply: { 1: false, 2: false, 3: true, 4: true, 5: true },
    tools: defaultTools(),
    defaultImageTool: 'image-api',
    defaultCodeTool: 'claude-code',
    keys: {
      talk: ['Space', 'KeyV'], execute: ['Enter', 'NumpadEnter'], cancel: ['Escape', 'KeyS'],
      lasso: ['KeyL'], cycle: ['KeyR'], compare: ['KeyC'],
    },
    handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: false },
    // 后台：raw = 原话直接打进去；translate = 先翻译成给 AI 的提示词。target 是派活目标的 id（frontmost = 当前窗口）
    helper: { keys: { V: 'talk', L: 'lasso-or-send', R: 'jump', S: 'cancel' }, mode: 'raw', target: 'frontmost', autoStartServer: true },
    audio: { deviceId: '', preferBoardMic: true, boardMicNames: ['Held-key microphone', 'AI KEY Mic POC'] },
    ui: { recordingMode: false, showCues: true, fontScale: 1 },
  };
}

export const isPlainObject = (v) => !!v && typeof v === 'object' && !Array.isArray(v);

// 深合并：对象逐层合并，数组和标量整体替换；null 表示「删掉这项」→ 回默认
export function deepMerge(base, patch) {
  if (!isPlainObject(patch)) return patch === undefined ? base : patch;
  const out = isPlainObject(base) ? { ...base } : {};
  for (const [k, v] of Object.entries(patch)) {
    if (k === '__proto__' || k === 'constructor' || k === 'prototype') continue;
    if (v === undefined) continue;
    if (v === null) { delete out[k]; continue; }
    out[k] = isPlainObject(v) && isPlainObject(out[k]) ? deepMerge(out[k], v) : v;
  }
  return out;
}

function makeChecker(issues) {
  const note = (p, message) => issues.push({ path: p, message });
  return {
    note,
    str(v, fallback, p, { max = 4000, allowEmpty = true } = {}) {
      if (v === undefined) return fallback;
      if (typeof v !== 'string') { note(p, '不是文字，已用默认值'); return fallback; }
      const s = v.trim();
      if (!s && !allowEmpty) { note(p, '不能为空，已用默认值'); return fallback; }
      if (s.length > max) { note(p, `太长了（超过 ${max} 字），已截断`); return s.slice(0, max); }
      return s;
    },
    bool(v, fallback, p) {
      if (v === undefined) return fallback;
      if (typeof v !== 'boolean') { note(p, '应该是开 / 关，已用默认值'); return fallback; }
      return v;
    },
    num(v, fallback, p, { min = -Infinity, max = Infinity, int = false } = {}) {
      if (v === undefined) return fallback;
      const n = typeof v === 'string' && v.trim() !== '' ? Number(v) : v;
      if (typeof n !== 'number' || !Number.isFinite(n)) { note(p, '不是数字，已用默认值'); return fallback; }
      if (int && !Number.isInteger(n)) { note(p, '应该是整数，已用默认值'); return fallback; }
      if (n < min || n > max) { note(p, `超出范围 ${min}–${max}，已用默认值`); return fallback; }
      return n;
    },
    oneOf(v, list, fallback, p) {
      if (v === undefined) return fallback;
      if (!list.includes(v)) { note(p, `不认识「${String(v).slice(0, 40)}」，已用默认值`); return fallback; }
      return v;
    },
    obj(v, p) {
      if (v === undefined) return {};
      if (!isPlainObject(v)) { note(p, '不是对象，已用默认值'); return {}; }
      return v;
    },
  };
}

function normalizeBaseUrl(v, fallback, c) {
  const s = c.str(v, fallback, 'provider.baseUrl', { allowEmpty: false });
  try {
    const u = new URL(s);
    if (u.protocol !== 'https:' && u.protocol !== 'http:') throw new Error('protocol');
    return `${u.origin}${u.pathname}`.replace(/\/+$/, '');
  } catch {
    c.note('provider.baseUrl', '不是有效的网址，已用默认值');
    return fallback;
  }
}

const slug = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40);

function normalizeTool(raw, index, c) {
  const p = `tools[${index}]`;
  if (!isPlainObject(raw)) { c.note(p, '不是对象，已丢掉'); return null; }
  const kind = TOOL_KINDS.includes(raw.kind) ? raw.kind : (raw.kind === undefined ? 'desktop' : null);
  if (!kind) { c.note(`${p}.kind`, `不认识的工具类型「${String(raw.kind).slice(0, 20)}」，已丢掉`); return null; }
  const name = c.str(raw.name, '', `${p}.name`, { max: 40 });
  let id = slug(raw.id) || slug(name) || `tool-${index + 1}`;
  if (!name) c.note(`${p}.name`, '缺名称，已用 id 代替');
  const tool = {
    id,
    name: name || id,
    kind,
    note: c.str(raw.note, '', `${p}.note`, { max: 200 }),
    enabled: c.bool(raw.enabled, true, `${p}.enabled`),
  };
  // 别名：派活时按名字 / 别名在话里找工具，所有工具都可以有
  const aliases = Array.isArray(raw.aliases) ? raw.aliases : [];
  if (raw.aliases !== undefined && !Array.isArray(raw.aliases)) c.note(`${p}.aliases`, '不是列表，已清空');
  tool.aliases = [...new Set(aliases.filter((a) => typeof a === 'string').map((a) => a.trim()).filter((a) => a && a.length <= 40))].slice(0, 20);
  if (kind === 'desktop') {
    const app = c.obj(raw.app, `${p}.app`);
    tool.app = {};
    const bundleId = c.str(app.bundleId, '', `${p}.app.bundleId`, { max: 200 });
    const appName = c.str(app.name, '', `${p}.app.name`, { max: 100 });
    if (bundleId) tool.app.bundleId = bundleId;
    if (appName) tool.app.name = appName;
    const launch = c.obj(raw.launch, `${p}.launch`);
    tool.launch = {
      command: c.str(launch.command, '', `${p}.launch.command`, { max: 500 }),
      workdir: c.str(launch.workdir, '', `${p}.launch.workdir`, { max: 1000 }),
      newWindow: c.bool(launch.newWindow, false, `${p}.launch.newWindow`),
    };
    tool.send = c.oneOf(raw.send, SEND_KEYS, 'return', `${p}.send`);
  }
  return tool;
}

function normalizeTools(input, c, fallback) {
  let raw = input;
  if (raw === undefined) raw = fallback;
  else if (!Array.isArray(raw)) { c.note('tools', '不是列表，已用默认工具'); raw = fallback; }
  const out = [];
  const seen = new Set();
  raw.slice(0, 30).forEach((item, i) => {
    const tool = normalizeTool(item, i, c);
    if (!tool) return;
    let id = tool.id;
    let bump = 2;
    while (seen.has(id)) id = `${tool.id}-${bump++}`;
    seen.add(id);
    out.push({ ...tool, id });
  });
  // 生图工具是工作台的核心，被删掉了就补回来
  if (!out.some((t) => t.kind === 'image-api')) {
    c.note('tools', '缺少生图工具，已补回「我的生图软件」');
    const img = defaultTools()[0];
    while (seen.has(img.id)) img.id = `${img.id}-x`;
    out.unshift(img);
  }
  return out;
}

const KEY_CODE = /^[A-Za-z][A-Za-z0-9]{0,30}$/;

// 任何读盘 / 接口输入都先过这里
export function normalizeConfig(raw) {
  const base = defaultConfig();
  const issues = [];
  const c = makeChecker(issues);
  if (raw !== undefined && raw !== null && !isPlainObject(raw)) {
    return { config: base, issues: [{ path: '', message: '配置不是对象，已用默认值' }] };
  }
  const r = raw || {};
  const cfg = { version: CONFIG_VERSION };

  const provider = c.obj(r.provider, 'provider');
  cfg.provider = { baseUrl: normalizeBaseUrl(provider.baseUrl, base.provider.baseUrl, c) };

  const models = c.obj(r.models, 'models');
  cfg.models = {};
  for (const k of Object.keys(base.models)) {
    cfg.models[k] = c.str(models[k], base.models[k], `models.${k}`, { max: 100, allowEmpty: false });
  }

  const image = c.obj(r.image, 'image');
  cfg.image = {
    size: c.oneOf(image.size, IMAGE_SIZES, base.image.size, 'image.size'),
    strictLasso: c.bool(image.strictLasso, base.image.strictLasso, 'image.strictLasso'),
  };

  const asr = c.obj(r.asr, 'asr');
  cfg.asr = {
    language: c.str(asr.language, base.asr.language, 'asr.language', { max: 10 }),
    hotwords: c.str(asr.hotwords, base.asr.hotwords, 'asr.hotwords', { max: 2000 }),
  };

  cfg.brief = c.str(r.brief, base.brief, 'brief', { max: 2000 });
  cfg.stage = c.num(r.stage, base.stage, 'stage', { min: 1, max: 5, int: true });

  const confirm = c.obj(r.confirmApply, 'confirmApply');
  cfg.confirmApply = {};
  for (const s of STAGES) cfg.confirmApply[s] = c.bool(confirm[s], base.confirmApply[s], `confirmApply.${s}`);

  cfg.tools = normalizeTools(r.tools, c, base.tools);
  const enabled = cfg.tools.filter((t) => t.enabled);
  const imageTool = (id) => cfg.tools.find((t) => t.id === id && t.kind === 'image-api');
  cfg.defaultImageTool = c.str(r.defaultImageTool, base.defaultImageTool, 'defaultImageTool', { max: 40 });
  if (!imageTool(cfg.defaultImageTool)) {
    const fb = (enabled.find((t) => t.kind === 'image-api') || cfg.tools.find((t) => t.kind === 'image-api')).id;
    if (r.defaultImageTool !== undefined) c.note('defaultImageTool', `找不到工具「${cfg.defaultImageTool}」，已改成 ${fb}`);
    cfg.defaultImageTool = fb;
  }
  cfg.defaultCodeTool = c.str(r.defaultCodeTool, base.defaultCodeTool, 'defaultCodeTool', { max: 40 });
  const codeTool = cfg.tools.find((t) => t.id === cfg.defaultCodeTool && t.kind === 'desktop');
  if (!codeTool) {
    const fb = (enabled.find((t) => t.kind === 'desktop') || cfg.tools.find((t) => t.kind === 'desktop'))?.id || '';
    // 只有值真的被改了才记一条：没有桌面工具时 '' 就是正确值，不能每次读盘都报同一条坏值
    if (cfg.defaultCodeTool !== fb && (r.defaultCodeTool !== undefined || base.defaultCodeTool !== fb)) {
      c.note('defaultCodeTool', `找不到桌面工具「${cfg.defaultCodeTool}」，已改成 ${fb || '空'}`);
    }
    cfg.defaultCodeTool = fb;
  }

  const keys = c.obj(r.keys, 'keys');
  cfg.keys = {};
  for (const action of KEY_ACTIONS) {
    const v = keys[action];
    if (v === undefined) { cfg.keys[action] = [...base.keys[action]]; continue; }
    const list = Array.isArray(v) ? v : (typeof v === 'string' ? [v] : null);
    if (!list) { c.note(`keys.${action}`, '不是按键列表，已用默认值'); cfg.keys[action] = [...base.keys[action]]; continue; }
    const good = list.filter((k) => typeof k === 'string' && KEY_CODE.test(k));
    if (good.length !== list.length) c.note(`keys.${action}`, '有认不出的按键，已去掉');
    cfg.keys[action] = [...new Set(good)].slice(0, 6);
  }

  const handle = c.obj(r.handle, 'handle');
  cfg.handle = {};
  for (const b of HANDLE_BUTTONS) cfg.handle[b] = c.oneOf(handle[b], HANDLE_ACTIONS, base.handle[b], `handle.${b}`);
  cfg.handle.claimMic = c.bool(handle.claimMic, base.handle.claimMic, 'handle.claimMic');

  const helper = c.obj(r.helper, 'helper');
  const helperKeys = c.obj(helper.keys, 'helper.keys');
  cfg.helper = { keys: {} };
  for (const b of HANDLE_BUTTONS) cfg.helper.keys[b] = c.oneOf(helperKeys[b], HELPER_ACTIONS, base.helper.keys[b], `helper.keys.${b}`);
  cfg.helper.mode = c.oneOf(helper.mode, HELPER_MODES, base.helper.mode, 'helper.mode');
  const target = c.str(helper.target, base.helper.target, 'helper.target', { max: 64, allowEmpty: false });
  const desktopIds = (cfg.tools || []).filter((t) => t.kind === 'desktop').map((t) => t.id);
  if (target !== 'frontmost' && !desktopIds.includes(target)) {
    c.note('helper.target', `没有叫「${target}」的桌面派活目标，已改回「当前窗口」`);
    cfg.helper.target = 'frontmost';
  } else cfg.helper.target = target;
  cfg.helper.autoStartServer = c.bool(helper.autoStartServer, base.helper.autoStartServer, 'helper.autoStartServer');

  const audio = c.obj(r.audio, 'audio');
  cfg.audio = {
    deviceId: c.str(audio.deviceId, base.audio.deviceId, 'audio.deviceId', { max: 300 }),
    preferBoardMic: c.bool(audio.preferBoardMic, base.audio.preferBoardMic, 'audio.preferBoardMic'),
    boardMicNames: base.audio.boardMicNames,
  };
  if (audio.boardMicNames !== undefined) {
    if (!Array.isArray(audio.boardMicNames)) c.note('audio.boardMicNames', '不是列表，已用默认值');
    else {
      const names = audio.boardMicNames.filter((n) => typeof n === 'string').map((n) => n.trim()).filter(Boolean).slice(0, 20);
      if (names.length) cfg.audio.boardMicNames = names;
      else c.note('audio.boardMicNames', '列表是空的，已用默认值');
    }
  }

  const ui = c.obj(r.ui, 'ui');
  cfg.ui = {
    recordingMode: c.bool(ui.recordingMode, base.ui.recordingMode, 'ui.recordingMode'),
    showCues: c.bool(ui.showCues, base.ui.showCues, 'ui.showCues'),
    fontScale: c.num(ui.fontScale, base.ui.fontScale, 'ui.fontScale', { min: 0.6, max: 2 }),
  };

  return { config: cfg, issues };
}

export function toolById(config, id) {
  return config.tools.find((t) => t.id === id) ?? null;
}

export function configFile(dataDir) {
  return path.join(dataDir, 'config.json');
}

export async function loadConfig(dataDir) {
  const file = configFile(dataDir);
  let raw;
  try {
    raw = JSON.parse(await readFile(file, 'utf8'));
  } catch (err) {
    const { config } = normalizeConfig(undefined);
    if (err.code === 'ENOENT') return { config, issues: [], existed: false };
    return { config, issues: [{ path: '', message: `配置文件读不了，已用默认值：${err.message.slice(0, 120)}` }], existed: true };
  }
  const { config, issues } = normalizeConfig(raw);
  return { config, issues, existed: true };
}

// 原子写：先写临时文件再 rename，断电也不会留下半个 JSON
export async function writeJsonAtomic(file, data, { mode = 0o600 } = {}) {
  const dir = path.dirname(file);
  await mkdir(dir, { recursive: true, mode: 0o700 });
  const tmp = path.join(dir, `.${path.basename(file)}.${process.pid}.${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}.tmp`);
  await writeFile(tmp, JSON.stringify(data, null, 2) + '\n', { mode });
  await rename(tmp, file);
  try { await chmod(file, mode); } catch { /* 权限修不了不影响使用 */ }
}

export async function saveConfig(dataDir, config) {
  const { config: clean, issues } = normalizeConfig(config);
  await writeJsonAtomic(configFile(dataDir), clean);
  return { config: clean, issues };
}
