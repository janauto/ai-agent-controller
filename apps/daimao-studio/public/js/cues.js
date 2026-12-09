// 档位、提词卡、按键名称、示例语音等「死数据」。纯数据 + 纯函数，Node 下也能 import（不碰 DOM）。
// 出处说明：镜号来自《分镜脚本01》与 docs/engineering/项目档案/20261209-脚本01交互与上位机拆解/任务拆解.md；
// 「镜23–25」是迷惑发言闪回段，具体落在哪一镜以分镜表为准。

// ---------- 剧情档位（DESIGN §4.4） ----------
// canvas：有没有画布和版本；dispatch：能不能派活；autoDispatch：翻译完是否自动派；
// lasso：能不能圈选；handle：手柄；desktop：能不能投递到桌面工具（编程投递）。
export const STAGES = [
  {
    n: 1, name: '翻译官', segment: '03 第一次造物', shots: '镜26–30',
    intro: '说一句迷惑发言：左边是人类原话，右边是 AI 能听懂的提示词。执行键＝复制。',
    canvas: false, dispatch: false, autoDispatch: false, lasso: false, handle: false, desktop: false,
    cues: [
      { text: '帮我把背景改成五彩斑斓的黑', shot: '镜27' },
      { text: '简单一点，但要有设计感', shot: '镜23–25 闪回' },
      { text: '低调地炸一下', shot: '镜23–25 闪回' },
    ],
  },
  {
    n: 2, name: '派活', segment: '04 第二次造物', shots: '镜33–36',
    intro: '翻译完直接派给我设置的生图软件，结果回到画布。',
    canvas: true, dispatch: true, autoDispatch: true, lasso: false, handle: false, desktop: false,
    cues: [
      { text: '帮我把背景改成五彩斑斓的黑', shot: '镜35 前置' },
      { text: '把刚才的提示词交给我设置的生图软件，生成一张图', shot: '镜35' },
    ],
  },
  {
    n: 3, name: '双键', segment: '05 第三次造物', shots: '镜44–47',
    intro: '输入键按住说话，执行键派活；结果要执行键点头才算数。',
    canvas: true, dispatch: true, autoDispatch: false, lasso: false, handle: false, desktop: false,
    cues: [
      { text: '来一张发布会主视觉，科技感再强一点，来点宇宙大爆炸的感觉', shot: '镜47' },
      { text: '但是不要太复杂，低调地炸一下', shot: '镜47' },
    ],
  },
  {
    n: 4, name: '圈选', segment: '06 第四次造物', shots: '镜48–54',
    intro: '先圈后说：圈住画面里的东西，说「把这个放大一点」。',
    canvas: true, dispatch: true, autoDispatch: false, lasso: true, handle: false, desktop: false,
    cues: [
      { text: '我再简单补充两句，整体不错，再高级一点就好了', shot: '镜48' },
      { text: '就这里啊', shot: '镜49–50', note: '没圈 → 反问彩蛋' },
      { text: '把这个放大一点', shot: '镜54', pre: '先圈', needsLasso: true },
    ],
  },
  {
    n: 5, name: '手柄', segment: '09 办公缩进手掌', shots: '镜76–79',
    intro: '全部功能收进手柄：V 说话、L 短按执行 / 长按圈选、R 换目标、S 取消。',
    canvas: true, dispatch: true, autoDispatch: false, lasso: true, handle: true, desktop: true,
    cues: [
      { text: '把这个放大一点', shot: '镜77–78', pre: '先圈', needsLasso: true },
      { text: '让 Claude Code 写个脚本，把这些版本图批量导出成 1080p', shot: '镜78' },
    ],
  },
];

export function stageInfo(n) {
  const i = Math.min(5, Math.max(1, Math.round(Number(n) || 1)));
  return STAGES[i - 1];
}

// ---------- 翻译标签（DESIGN §3.7） ----------
export const TAGS = {
  生成: { tone: 'gold', hint: '要一张新图' },
  修改: { tone: 'amber', hint: '在当前作品上改' },
  派活: { tone: 'mint', hint: '把上一条提示词交给工具' },
  编程: { tone: 'ink', hint: '交给编程 Agent' },
  反问: { tone: 'coral', hint: '指代不清，先问一句' },
};
export const TAG_NAMES = Object.keys(TAGS);

// ---------- 流程条节点 ----------
export const STEP_LABELS = { listen: '听', translate: '译', copy: '复制', dispatch: '派', make: '做', adopt: '采用' };
export function flowSteps(stage) {
  return stageInfo(stage).dispatch ? ['listen', 'translate', 'dispatch', 'make', 'adopt'] : ['listen', 'translate', 'copy'];
}

// ---------- 按键名（KeyboardEvent.code → 屏幕上写的字） ----------
const KEY_NAMES = {
  Space: '空格', Enter: '回车', NumpadEnter: '小键盘回车', Escape: 'Esc', Tab: 'Tab', Backspace: '退格',
  ShiftLeft: '左 Shift', ShiftRight: '右 Shift', ControlLeft: '左 Ctrl', ControlRight: '右 Ctrl',
  AltLeft: '左 Option', AltRight: '右 Option', MetaLeft: '左 ⌘', MetaRight: '右 ⌘',
  ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', Comma: ',', Period: '.', Slash: '/',
  Backquote: '`', Minus: '-', Equal: '=', BracketLeft: '[', BracketRight: ']', Semicolon: ';', Quote: "'",
  Backslash: '\\', CapsLock: '大写锁定', Delete: 'Delete', Home: 'Home', End: 'End', PageUp: 'PageUp', PageDown: 'PageDown',
};
export function keyName(code) {
  if (!code) return '';
  if (KEY_NAMES[code]) return KEY_NAMES[code];
  let m = /^Key([A-Z])$/.exec(code); if (m) return m[1];
  m = /^Digit(\d)$/.exec(code); if (m) return m[1];
  m = /^Numpad(\d)$/.exec(code); if (m) return '小键盘' + m[1];
  m = /^F(\d{1,2})$/.exec(code); if (m) return code;
  return code;
}
// 一个动作绑了多个键时，屏幕上只写第一个（「回车」比「回车 / 小键盘回车」好读）
export function firstKeyName(keys, action) {
  const list = (keys && keys[action]) || [];
  return keyName(list[0] || '');
}

// 动作的中文名（设置抽屉 · 按键）
export const ACTION_LABELS = {
  talk: '输入键（按住说话）',
  execute: '执行键（派活 / 采用）',
  cancel: '取消键（逐级撤销）',
  lasso: '圈选（按住）',
  cycle: '换派活目标',
  compare: '对比（按住看原图）',
};
export const ACTION_ORDER = ['talk', 'execute', 'cancel', 'lasso', 'cycle', 'compare'];

// 手柄四键可选的动作（DESIGN §3.3 handle）
export const HANDLE_KEYS = ['V', 'L', 'R', 'S'];
export const HANDLE_ACTIONS = [
  { value: 'talk', label: '按住说话' },
  { value: 'execute-or-lasso', label: '短按执行 · 长按圈选' },
  { value: 'execute', label: '执行' },
  { value: 'lasso', label: '按住圈选' },
  { value: 'cycle', label: '换派活目标' },
  { value: 'cancel', label: '取消 / 撤销' },
  { value: 'compare', label: '按住对比' },
  { value: 'none', label: '不用' },
];

// ---------- 底部按键提示（随档位） ----------
// 返回 [{keys:[显示名...], text}]，view 直接渲染成键帽
export function keyHints(stage, keys = {}, { handleConnected = false } = {}) {
  const k = (a) => firstKeyName(keys, a);
  const s = stageInfo(stage);
  if (s.n === 1) {
    return [
      { keys: [k('talk')], text: '按住说话' },
      { keys: [k('execute')], text: '复制提示词' },
      { keys: [k('cancel')], text: '取消' },
    ];
  }
  if (s.n === 2) {
    return [
      { keys: [k('talk')], text: '按住说话' },
      { keys: [], text: '说完自动派活', say: true },
      { keys: [k('cancel')], text: '取消 / 撤销' },
      { keys: [k('compare')], text: '按住对比' },
    ];
  }
  const base = [
    { keys: [k('talk')], text: '输入键 · 按住说话' },
    { keys: [k('execute')], text: '执行键 · 派活 / 采用' },
    { keys: [k('cancel')], text: '取消 / 撤销' },
  ];
  if (s.n === 3) return [...base, { keys: [k('compare')], text: '按住对比' }];
  if (s.n === 4) return [...base, { keys: ['鼠标拖动', k('lasso')], text: '圈选（按住）' }, { keys: [k('compare')], text: '按住对比' }];
  // 第 5 档：手柄在线就写手柄键；没连手柄时写键盘上实际能用的键（键盘 L 只能按住圈选，执行用回车）
  if (handleConnected) {
    return [
      { keys: ['V'], text: '按住说话' },
      { keys: ['L'], text: '短按执行 · 长按圈选' },
      { keys: ['R'], text: '换目标' },
      { keys: ['S'], text: '取消' },
    ];
  }
  return [
    { keys: ['V', k('talk')], text: '按住说话' },
    { keys: [k('execute')], text: '执行（手柄 L 短按）' },
    { keys: [k('lasso')], text: '按住圈选（手柄 L 长按）' },
    { keys: [k('cycle')], text: '换目标' },
    { keys: [k('cancel')], text: '取消' },
  ];
}

// ---------- 示例语音（samples/*.wav，预跑用） ----------
// lasso：预跑这一句前自动在画面中央圈一下（仅第 4、5 档）
export const SAMPLES = [
  { file: '01-五彩斑斓的黑.wav', text: '帮我把背景改成五彩斑斓的黑', expect: '生成' },
  { file: '02-派活.wav', text: '把刚才的提示词交给我设置的生图软件，生成一张图', expect: '派活' },
  { file: '03-圈选放大.wav', text: '把这个放大一点', expect: '修改', lasso: true },
  { file: '04-补充两句.wav', text: '我再简单补充两句，整体不错，再高级一点就好了', expect: '修改' },
];
export function sampleUrl(file) {
  return '/samples/' + encodeURIComponent(file);
}

// ---------- 画面尺寸白名单（DESIGN §3.6） ----------
export const IMAGE_SIZES = [
  { value: '1024*1024', label: '方图 1024×1024（默认）' },
  { value: '1328*1328', label: '大方图 1328×1328' },
  { value: '1664*928', label: '横版 16:9 · 1664×928' },
  { value: '928*1664', label: '竖版 9:16 · 928×1664' },
];

// 自检结果每一项的中文名
export const CHECK_LABELS = { key: '密钥', models: '模型列表', translate: '翻译', image: '生图', edit: '改图', asr: '语音识别' };
