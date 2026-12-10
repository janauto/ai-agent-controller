// 把文字投进桌面工具（改编自 11-18 版网页上位机 deliver.mjs）：需要时开终端跑命令 → 切前台 → 剪贴板粘贴 → 按设置回车。
// 动态内容全部走 osascript argv，不拼进脚本文本。DAIMAO_DRY_RUN=1 时只算步骤、不动键盘。
import { execFile, spawn } from 'node:child_process';
import { writeFile, mkdir, unlink } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { runOsaScript } from './osascript.mjs';

export class DeliverError extends Error {
  constructor(message, { step = '', detail = '' } = {}) {
    super(message);
    this.name = 'DeliverError';
    this.kind = 'deliver';
    this.step = step;
    this.detail = detail;
  }
}

const POLL_MS = 100;

export function defaultExec() {
  return {
    osascript: (lines, args, opts) => runOsaScript(lines, args, opts),
    open: (args) => new Promise((resolve, reject) => {
      const child = spawn('/usr/bin/open', args, { stdio: ['ignore', 'pipe', 'pipe'] });
      const err = [];
      child.stderr.on('data', (c) => err.push(c));
      child.on('error', reject);
      child.on('close', (code) => (code === 0 ? resolve('') : reject(new Error(`open 失败：${Buffer.concat(err).toString().trim()}`))));
    }),
    // 剪贴板上有哪些类型（密码管理器复制的内容带 Concealed / Transient 标记）
    clipboardTypes: () => new Promise((resolve) => {
      const js = "ObjC.import('AppKit'); var t = $.NSPasteboard.generalPasteboard.types; var a = []; for (var i = 0; i < t.count; i++) a.push(ObjC.unwrap(t.objectAtIndex(i))); a.join('\\n')";
      execFile('/usr/bin/osascript', ['-l', 'JavaScript', '-e', js], { timeout: 3000 }, (err, stdout) => resolve(err ? [] : String(stdout).split('\n').map((x) => x.trim()).filter(Boolean)));
    }),
    pbpaste: () => new Promise((resolve) => {
      execFile('/usr/bin/pbpaste', [], { timeout: 3000 }, (err, stdout) => resolve(err ? '' : String(stdout)));
    }),
    pbcopy: (text) => new Promise((resolve) => {
      const child = spawn('/usr/bin/pbcopy', [], { stdio: ['pipe', 'ignore', 'ignore'] });
      child.on('error', () => resolve(false));
      child.on('close', () => resolve(true));
      child.stdin.end(text);
    }),
    writeCommandFile: async (file, body) => {
      await mkdir(path.dirname(file), { recursive: true });
      await writeFile(file, body, { mode: 0o700 });
      // 终端读完就没用了，一分钟后顺手删掉
      setTimeout(() => { unlink(file).catch(() => {}); }, 60000).unref?.();
      return file;
    },
    sleep: (ms) => new Promise((r) => setTimeout(r, ms)),
  };
}

// 前台是谁：bundle id 和进程名都给，任一能对上就算激活成功
export async function frontmost(exec) {
  const out = await exec.osascript([
    'tell application "System Events"',
    'set p to first application process whose frontmost is true',
    'return (bundle identifier of p as text) & "\\t" & (name of p as text)',
    'end tell',
  ]);
  const [bundleId = '', name = ''] = String(out).split('\t');
  return { bundleId: bundleId.trim(), name: name.trim() };
}

export function matchesTarget(tool, { bundleId, name }) {
  const want = tool.app ?? {};
  if (want.bundleId) return bundleId === want.bundleId;
  if (want.name) return name.toLowerCase() === want.name.toLowerCase();
  return true; // 跟前台走：不用切
}

async function waitFrontmost(tool, exec, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  let last = { bundleId: '', name: '' };
  do {
    last = await frontmost(exec);
    if (matchesTarget(tool, last)) return last;
    await exec.sleep(POLL_MS);
  } while (Date.now() < deadline);
  const want = tool.app?.name || tool.app?.bundleId || '目标应用';
  throw new DeliverError(`${want} 没有到前台（现在是 ${last.name || '未知'}）`, { step: 'activate', detail: JSON.stringify(last) });
}

// 只给「终端里跑命令」用；不经过 shell 的路径不做引号处理，这里必须自己来
export function shellQuote(text) {
  return `'${String(text).replace(/'/g, `'\\''`)}'`;
}

// 开终端窗口跑命令：写一个 .command 文件再 open，绕开 AppleScript 的自动化授权（-1743）
export function commandFileBody(tool, command) {
  const dir = tool.launch?.workdir ? `cd ${shellQuote(tool.launch.workdir)} || exit 1\n` : '';
  return `#!/bin/zsh -l\n# AI品胜手柄工作台自动生成，用完即删\n${dir}exec ${command}\n`;
}

export function launchScript(tool, command) {
  const cmd = tool.launch?.workdir ? `cd ${shellQuote(tool.launch.workdir)} && ${command}` : command;
  return {
    lines: [
      'on run argv',
      'tell application "Terminal"',
      'activate',
      'do script (item 1 of argv) in (make new window)',
      'end tell',
      'end run',
    ],
    args: [cmd],
  };
}

export function pasteScript(text) {
  return {
    lines: [
      'on run argv',
      'set the clipboard to (item 1 of argv)',
      'tell application "System Events" to keystroke "v" using command down',
      'end run',
    ],
    args: [text],
  };
}

export function keyScript(send) {
  if (send === 'return') return { lines: ['tell application "System Events" to key code 36'], args: [] };
  if (send === 'cmd-return') return { lines: ['tell application "System Events" to key code 36 using command down'], args: [] };
  return null;
}

// 终端类应用：前台是 shell 提示符时，粘贴加回车＝把模型写的文字当命令执行
export const TERMINAL_BUNDLES = new Set(['com.apple.Terminal', 'com.googlecode.iterm2', 'dev.warp.Warp-Stable', 'net.kovidgoyal.kitty', 'io.alacritty', 'com.github.wez.wezterm', 'com.mitchellh.ghostty']);
export function isTerminalTool(tool) {
  const id = tool?.app?.bundleId || '';
  const name = String(tool?.app?.name || '').toLowerCase();
  return TERMINAL_BUNDLES.has(id) || ['终端', 'terminal', 'iterm', 'iterm2', 'warp', 'kitty', 'alacritty', 'wezterm', 'ghostty'].includes(name);
}

const SECRET_CLIPBOARD = /org\.nspasteboard\.(Concealed|Transient)Type/;

export function isDryRun(env = process.env) {
  return env.DAIMAO_DRY_RUN === '1' || env.DAIMAO_DRY_RUN === 'true';
}

// 返回 { ok, dryRun, send, steps, plan }；steps 是给人看的实话（「已粘贴 52 个字」「按设置不自动发送」）
export async function deliver(tool, text, {
  send,
  exec = defaultExec(),
  dryRun = isDryRun(),
  settleMs = 260,
  pasteDelayMs = 160,
  launchWaitMs = 2500,
  signal,
} = {}) {
  // 前端取消了就别再往下走：尤其不能在取消之后还替用户按回车
  const check = () => {
    if (signal?.aborted) throw Object.assign(new DeliverError('已取消，没有继续投递', { step: 'aborted' }), { kind: 'aborted' });
  };
  check();
  const body = String(text ?? '');
  if (!tool) throw new DeliverError('没有指定要投递的工具', { step: 'plan' });
  if (tool.kind !== 'desktop') throw new DeliverError(`「${tool.name}」不是桌面工具，不能投递文字`, { step: 'plan' });
  if (!body.trim()) throw new DeliverError('文字是空的，没什么可投递', { step: 'plan' });
  let effectiveSend = ['return', 'cmd-return', 'none'].includes(send) ? send : (tool.send ?? 'return');
  const hasLaunch = !!String(tool.launch?.command || '').trim();
  const steps = [];
  let safetyNote = '';
  if (!hasLaunch && effectiveSend !== 'none' && isTerminalTool(tool)) {
    effectiveSend = 'none';
    safetyNote = '终端里没先启动命令行工具：只粘贴、不回车，免得文字被当成 shell 命令执行';
  }
  const plan = [];
  const label = (s) => (dryRun ? `（演练）${s}` : s);

  // 1) 有启动命令就新开终端窗口跑它（比如 claude）。newWindow 是旧字段：填了命令就一定开新窗口，不再静默忽略
  if (hasLaunch) {
    const fileBody = commandFileBody(tool, tool.launch.command);
    plan.push({ type: 'launch', command: tool.launch.command, body: fileBody });
    if (!dryRun) {
      const file = path.join(tmpdir(), `daimao-launch-${Date.now()}-${process.pid}.command`);
      try {
        await exec.writeCommandFile(file, fileBody);
        await exec.open([file]);
      } catch (err) {
        // 实在不行退回 AppleScript（要求系统里允许「自动化 → 终端」）
        const script = launchScript(tool, tool.launch.command);
        try {
          await exec.osascript(script.lines, script.args);
        } catch (err2) {
          throw new DeliverError(
            `开终端窗口失败：${err2.message}（可在 系统设置 → 隐私与安全性 → 自动化 里允许，或改用「当前窗口」）`,
            { step: 'launch', detail: err2.stderr || err.message },
          );
        }
      }
      // 等命令行工具起来再粘贴，太早会打进 shell 而不是工具里
      await exec.sleep(launchWaitMs);
      check();
    }
    steps.push(label(`开终端窗口：${tool.launch.command}`));
  }

  // 2) 切前台
  const hasTarget = !!(tool.app?.bundleId || tool.app?.name);
  if (hasTarget) {
    plan.push({ type: 'activate', bundleId: tool.app.bundleId || '', name: tool.app.name || '' });
    if (!dryRun) {
      check();
      try {
        await exec.open(tool.app.bundleId ? ['-b', tool.app.bundleId] : ['-a', tool.app.name]);
      } catch (err) {
        throw new DeliverError(`打不开 ${tool.app.name || tool.app.bundleId}：${tool.app.bundleId ? 'Bundle ID 可能写错了，或者没装这个应用' : '应用名可能写错了'}`, { step: 'open', detail: err.message });
      }
      await exec.sleep(settleMs);
      await waitFrontmost(tool, exec, 2500);
    }
    steps.push(label(`切到 ${tool.app.name || tool.app.bundleId}`));
  } else {
    steps.push(label('跟着前台走'));
  }

  // 3) 粘贴。粘完把原来的剪贴板文字放回去
  const paste = pasteScript(body);
  plan.push({ type: 'paste', chars: body.length });
  let previous = '';
  let secretClipboard = false;
  if (!dryRun) {
    check();
    const types = exec.clipboardTypes ? await exec.clipboardTypes() : [];
    secretClipboard = types.some((t) => SECRET_CLIPBOARD.test(t));
    // 密码管理器复制的东西不读也不还原：还原只能写回纯文本，会丢掉「隐藏」标记，进剪贴板历史
    previous = secretClipboard ? '' : await exec.pbpaste();
    try {
      await exec.osascript(paste.lines, paste.args);
    } catch (err) {
      throw new DeliverError(`粘贴失败：${err.message}（检查 系统设置 → 隐私与安全性 → 辅助功能 里是否允许了终端 / Node）`, { step: 'paste', detail: err.stderr || '' });
    }
    if (pasteDelayMs) await exec.sleep(pasteDelayMs);
  }
  steps.push(label(`粘贴 ${body.length} 个字`));

  // 4) 发送
  const key = keyScript(effectiveSend);
  if (key) {
    plan.push({ type: 'key', send: effectiveSend });
    if (!dryRun) {
      check();
      try { await exec.osascript(key.lines, key.args); } catch (err) {
        throw new DeliverError(`回车失败：${err.message}`, { step: 'key', detail: err.stderr || '' });
      }
    }
    steps.push(label(effectiveSend === 'cmd-return' ? '⌘回车发送' : '回车发送'));
  } else {
    steps.push(label(safetyNote || '按设置不自动发送'));
  }

  // 最后才把原来的剪贴板放回去，早了会把刚粘贴的内容冲掉
  if (!dryRun && previous) {
    await exec.sleep(80);
    await exec.pbcopy(previous);
  }
  if (secretClipboard) steps.push('剪贴板里原来是密码类内容，没有还原');

  return { ok: true, dryRun, send: effectiveSend, steps, plan };
}

// 权限自检：辅助功能 / 自动化通不通，直接拿 System Events 试一下
export async function checkPermissions(exec = defaultExec()) {
  const result = { automation: false, frontmost: '', detail: '' };
  try {
    const who = await frontmost(exec);
    result.automation = !!who.name;
    result.frontmost = who.name;
  } catch (err) {
    result.detail = err.stderr || err.message;
  }
  return result;
}
