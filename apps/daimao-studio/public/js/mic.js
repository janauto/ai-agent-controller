// 麦克风选择规则（纯函数，不碰 DOM，Node 下可直接测）。
// 手柄的 USB 麦克风在系统里叫 Held-key microphone（POC 档叫 AI KEY Mic POC）。
// 和旧版不同：不再「只认板载麦」——找不到手柄麦就用系统默认麦，照样能录。
export const DEFAULT_BOARD_MIC_NAMES = ['Held-key microphone', 'AI KEY Mic POC'];
// 闸门型手柄麦：量产固件只有「工作台已接管 + 发了 RECORD + 手柄 V 真按着」时才放音，否则一直送静音。
// POC 档（AI KEY Mic POC）主机一开流就放音，不算闸门型。
export const GATED_BOARD_MIC_NAMES = ['Held-key microphone'];

// Chrome 会在列表里多给两个「虚拟」条目：default（跟随系统默认）和 communications（Windows 通话设备）
const PSEUDO_IDS = new Set(['default', 'communications']);

const lower = (v) => String(v ?? '').toLowerCase();

const namesOrDefault = (names) => (Array.isArray(names) && names.length ? names : DEFAULT_BOARD_MIC_NAMES);

export function isBoardMic(label, names = DEFAULT_BOARD_MIC_NAMES) {
  const text = lower(label);
  if (!text) return false; // 没授权时 label 是空的，不能猜
  return namesOrDefault(names)
    .map((n) => lower(n).trim())
    .filter(Boolean)
    .some((name) => text.includes(name));
}

const audioInputs = (devices) => (devices || []).filter((d) => d && d.kind === 'audioinput');

// 规则（按顺序，第一条成立的生效）：
//   1. 设置里选的 deviceId 还在列表里 → 用它
//   2. preferBoardMic 且列表里有名字对得上的手柄麦 → 用手柄麦（优先真实设备，不用 default 虚拟条目）；
//      gateOpen 为 false（这次说话手柄麦闸门没打开）时，跳过闸门型手柄麦（GATED_BOARD_MIC_NAMES），选了只会录到静音
//   3. 否则 deviceId 为 '' → 交给系统默认麦
// gateOpen 默认 true：不关心闸门的调用方（设置界面展示）行为不变。
export function pickMic(devices, { deviceId = '', preferBoardMic = true, boardMicNames, gateOpen = true } = {}) {
  const inputs = audioInputs(devices);
  const names = namesOrDefault(boardMicNames);
  if (deviceId) {
    const chosen = inputs.find((d) => d.deviceId === deviceId);
    if (chosen) return { deviceId: chosen.deviceId, label: chosen.label || '', isBoard: isBoardMic(chosen.label, names) };
  }
  if (preferBoardMic) {
    const boards = inputs.filter((d) => isBoardMic(d.label, names) && (gateOpen || !isBoardMic(d.label, GATED_BOARD_MIC_NAMES)));
    const board = boards.find((d) => !PSEUDO_IDS.has(d.deviceId)) || boards[0];
    if (board) return { deviceId: board.deviceId, label: board.label || '', isBoard: true };
  }
  // 系统默认：label 取 default 条目的名字（形如「默认 - MacBook Pro麦克风」），没有就写死一个
  const def = inputs.find((d) => d.deviceId === 'default') || null;
  const label = def?.label || '系统默认麦克风';
  return { deviceId: '', label, isBoard: isBoardMic(def?.label, names) };
}

// 给设置界面用：分开「手柄麦」和「其它麦」，说清楚现在是什么情况
//   state: 'board'（有手柄麦）/ 'default'（看得到名字但没有手柄麦）/ 'unauthorized'（还没授权，看不到名字）/ 'none'（一个麦都没有）
export function describeMics(devices, options = {}) {
  const inputs = audioInputs(devices);
  const names = namesOrDefault(options.boardMicNames);
  const labelsVisible = inputs.some((d) => String(d.label || '').trim());
  const board = inputs.filter((d) => isBoardMic(d.label, names) && !PSEUDO_IDS.has(d.deviceId));
  const others = inputs.filter((d) => !isBoardMic(d.label, names) && !PSEUDO_IDS.has(d.deviceId));
  let state = 'none';
  if (inputs.length) state = board.length ? 'board' : labelsVisible ? 'default' : 'unauthorized';
  return { inputs, board, others, labelsVisible, picked: pickMic(inputs, options), state };
}
