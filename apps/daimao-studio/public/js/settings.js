// 设置抽屉（右侧滑出）+ 首次欢迎页（导入百炼密钥）。
// 改配置、存密钥、切会话都走 flow 的方法（flow 是唯一写状态的地方）；
// 只读的列表（密钥来源、模型、历史会话、日志、麦克风）留在本模块自己显示。

import {
  STAGES, IMAGE_SIZES, ACTION_ORDER, ACTION_LABELS, HANDLE_KEYS, HANDLE_ACTIONS, CHECK_LABELS, SAMPLES, sampleUrl, keyName, stageInfo,
} from './cues.js';
import { fmtSec } from './flow.js';

const DEFAULT_KEYS = {
  talk: ['Space', 'KeyV'], execute: ['Enter', 'NumpadEnter'], cancel: ['Escape', 'KeyS'],
  lasso: ['KeyL'], cycle: ['KeyR'], compare: ['KeyC'],
};
const FIXED = { Digit1: '切第 1 档', Digit2: '切第 2 档', Digit3: '切第 3 档', Digit4: '切第 4 档', Digit5: '切第 5 档', KeyF: '全屏', KeyT: '提词', Comma: '设置' };

// 录键用：⌘ 永远留给浏览器（输入层也不认带 ⌘ 的键）；⌃ / ⌥ / ⇧ 先按下时可能是组合键的前半截，先等一等
const META_CODES = ['MetaLeft', 'MetaRight'];
const MODIFIER_CODES = ['ControlLeft', 'ControlRight', 'AltLeft', 'AltRight', 'ShiftLeft', 'ShiftRight'];
// 一个动作最多绑几个键：和服务端 normalizeConfig 的 slice(0, 6) 一致（超出的会被服务端悄悄截掉，所以前端先拦）
const MAX_KEYS_PER_ACTION = 6;

// 录屏模式下把文字里的密钥尾号打码（日志、自检表用）。
// 服务端 validateKey 接受任何可见 ASCII（\x21-\x7e），last4 取原文最后 4 个字符，所以尾号里可能有 . + = / 等；
// 只吞 4 个字符，服务端文案里尾号后面跟的是全角括号、全角逗号，不会被误吞
export function maskKeyTail(text) {
  return String(text ?? '').replace(/(尾号\s*)[\x21-\x7e]{1,4}/g, '$1****');
}

const SECTIONS = [
  { id: 'conn', name: '连接与密钥' },
  { id: 'models', name: '模型' },
  { id: 'tools', name: '派活工具' },
  { id: 'keys', name: '按键' },
  { id: 'handle', name: '手柄' },
  { id: 'mic', name: '麦克风' },
  { id: 'image', name: '画面' },
  { id: 'demo', name: '演示' },
  { id: 'prerun', name: '预跑' },
  { id: 'log', name: '日志' },
  { id: 'history', name: '历史会话' },
];

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
const get = (obj, path) => path.split('.').reduce((o, k) => (o == null ? undefined : o[k]), obj);
function partialOf(path, value) {
  const keys = path.split('.');
  const out = {};
  let o = out;
  keys.forEach((k, i) => { if (i === keys.length - 1) o[k] = value; else { o[k] = {}; o = o[k]; } });
  return out;
}
function fmtTime(ts) {
  if (!ts) return '';
  const d = new Date(ts);
  if (isNaN(d)) return '';
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getMonth() + 1}月${d.getDate()}日 ${p(d.getHours())}:${p(d.getMinutes())}`;
}

// ---------- 小控件 ----------
const toggle = (attrs, on, label, desc = '') => `
  <label class="row tog"><span class="rl"><b>${label}</b>${desc ? `<small>${desc}</small>` : ''}</span>
  <input type="checkbox" ${attrs} ${on ? 'checked' : ''}><i class="sw" aria-hidden="true"></i></label>`;
const field = (label, inner, desc = '') => `
  <div class="row fld"><span class="rl"><b>${label}</b>${desc ? `<small>${desc}</small>` : ''}</span><span class="rc">${inner}</span></div>`;
const selectHtml = (attrs, value, options) => `<select ${attrs}>${options.map((o) => `<option value="${esc(o.value)}" ${String(o.value) === String(value) ? 'selected' : ''}>${esc(o.label)}</option>`).join('')}</select>`;

export class Settings {
  constructor({ flow, api, router = null, listMics = null, describeMics = null }) {
    this.flow = flow;
    this.api = api;
    this.router = router;
    this.listMics = listMics;
    this.describeMics = describeMics;
    this.section = 'conn';
    this.openFlag = false;
    this.sources = null; // null=没拉过；[]=没找到
    this.sourcesErr = '';
    this.models = null;
    this.sessions = null;
    this.logs = [];
    this.logAfter = 0;
    this.logTimer = null;
    this.mics = null;
    this.micErr = '';
    this.binding = null;
    this.busy = '';
    this.msg = null; // {text, tone}
    this.welcomeMsg = null;
    this.dirty = false;
    this.sig = '';
    this.drawer = document.getElementById('drawer');
    this.welcome = document.getElementById('welcome');
    this.fileKey = document.getElementById('file-env');
    this.buildDrawer();
    this.bind();
  }

  get isOpen() { return this.openFlag; }

  open(section) {
    if (section) this.section = section;
    this.openFlag = true;
    document.body.classList.add('drawer-open');
    this.drawer.setAttribute('aria-hidden', 'false');
    this.renderNav();
    this.renderSection(true);
    this.onSectionShown();
  }
  close() {
    if (!this.openFlag) return;
    this.openFlag = false;
    this.stopBinding();
    document.body.classList.remove('drawer-open');
    this.drawer.setAttribute('aria-hidden', 'true');
    this.stopLogPoll();
    if (document.activeElement && this.drawer.contains(document.activeElement)) document.activeElement.blur();
  }
  toggle() { if (this.openFlag) this.close(); else this.open(); }

  buildDrawer() {
    this.drawer.innerHTML = `
      <div class="dr-scrim" data-act="close"></div>
      <div class="dr-panel" role="dialog" aria-label="设置">
        <header class="dr-h"><span class="dr-mark"></span><h2>设置</h2><span class="dr-ver"></span><button class="icon-btn" data-act="close" title="关闭（Esc）">✕</button></header>
        <div class="dr-main"><nav class="dr-nav"></nav><div class="dr-body" data-keys="ignore"></div></div>
      </div>`;
    this.nav = this.drawer.querySelector('.dr-nav');
    this.body = this.drawer.querySelector('.dr-body');
    this.ver = this.drawer.querySelector('.dr-ver');
  }

  bind() {
    this.drawer.addEventListener('click', (e) => this.onClick(e, 'drawer'));
    this.drawer.addEventListener('change', (e) => this.onChange(e));
    this.body.addEventListener('focusout', () => setTimeout(() => { if (this.dirty && !this.focusInBody()) this.renderSection(true); }, 0));
    this.welcome.addEventListener('click', (e) => this.onClick(e, 'welcome'));
    // 粘贴密钥不用 <form>：点「保存」走 onClick，在框里按回车走这里（委托，因为分区会整块重绘）
    this.welcome.addEventListener('keydown', (e) => this.onPasteKey(e, 'welcome'));
    this.drawer.addEventListener('keydown', (e) => this.onPasteKey(e, 'drawer'));
    this.fileKey.addEventListener('change', () => this.onEnvFile());
  }

  onPasteKey(e, where) {
    if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229) return;
    const inp = e.target && e.target.closest ? e.target.closest('input[name="key"]') : null;
    if (!inp) return;
    e.preventDefault();
    if (this.busy) return; // 和「保存」按钮一样：正在存 / 导入时不重复提交
    this.onPaste(inp.closest('.paste'), where).catch((err) => this.report(err.message, where));
  }

  focusInBody() {
    const a = document.activeElement;
    return !!(a && this.body.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName));
  }

  // ---------- 状态变化 ----------
  render(s) {
    this.ver.textContent = s.app.version ? 'v' + s.app.version : '';
    this.renderWelcome(s);
    if (!this.openFlag) return;
    const sig = this.sectionSig(s);
    if (sig === this.sig) return;
    if (this.focusInBody()) { this.dirty = true; return; }
    this.renderSection();
  }

  sectionSig(s) {
    const c = s.config || {};
    const pick = {
      conn: [s.keys, s.check, c.provider, s.issues, c.ui && c.ui.recordingMode, s.online],
      models: [c.models],
      tools: [c.tools, c.defaultImageTool, c.defaultCodeTool],
      keys: [c.keys],
      handle: [c.handle, s.handle],
      mic: [c.audio, s.mic, c.handle && c.handle.claimMic, s.stage, s.handle && s.handle.claimed],
      image: [c.image],
      demo: [c.confirmApply, c.ui, c.brief],
      prerun: [s.preRun, s.stage, s.phase, s.steps],
      log: [],
      history: [s.session.id, s.session.versions.length],
    }[this.section];
    return this.section + JSON.stringify(pick) + '|' + this.busy + '|' + JSON.stringify(this.msg) + '|' + this.binding;
  }

  renderNav() {
    this.nav.innerHTML = SECTIONS.map((x) => `<button class="${x.id === this.section ? 'on' : ''}" data-sec="${x.id}">${x.name}</button>`).join('');
  }

  renderSection(force = false) {
    const s = this.flow.state;
    if (!s.config) { this.body.innerHTML = '<p class="muted">还没连上本机服务。</p>'; return; }
    const sig = this.sectionSig(s);
    if (!force && sig === this.sig) return;
    this.sig = sig;
    this.dirty = false;
    const fn = this['sec_' + this.section];
    const scroll = this.body.scrollTop;
    this.body.innerHTML = `<h3 class="sec-h">${esc(SECTIONS.find((x) => x.id === this.section).name)}</h3>` +
      (this.msg ? `<div class="msg ${this.msg.tone || ''}">${esc(this.msg.text)}</div>` : '') + fn.call(this, s);
    this.body.scrollTop = scroll;
    if (this.section === 'log') this.paintLog();
  }

  setMsg(text, tone = 'info') { this.msg = text ? { text, tone } : null; this.renderSection(true); }

  onSectionShown() {
    this.stopBinding(); // 录键中途换分区：摘掉录键监听，免得别的分区里打的字被吃掉、绑走
    this.msg = null;
    this.stopLogPoll();
    if (this.section === 'conn' && this.sources === null) this.loadSources();
    if (this.section === 'models' && !this.models) this.loadModels();
    if (this.section === 'history') this.loadSessions();
    if (this.section === 'log') this.startLogPoll();
    if (this.section === 'mic' && !this.mics) this.loadMics(false);
    this.renderSection(true);
  }

  // =================== 各分区 ===================
  sec_conn(s) {
    const k = s.keys.dashscope || {};
    const rec = s.config.ui && s.config.ui.recordingMode;
    const keyLine = rec ? '录屏模式下不显示密钥信息'
      : k.has ? `已就绪 · 来自${esc(sourceName(k.source))} · 尾号 ${esc(k.last4 || '????')}` : '还没有百炼密钥';
    const issues = (s.issues || []).length ? `<div class="msg warn">配置里有 ${s.issues.length} 处坏值，已经换回默认：${esc(s.issues.map((x) => (typeof x === 'string' ? x : x.message || x.path || JSON.stringify(x))).join('；'))}</div>` : '';
    return `${issues}
      <div class="keybox ${k.has ? 'ok' : 'none'}"><i></i><div><b>百炼密钥</b><span>${keyLine}</span></div>
        <div class="kb-act"><button class="btn" data-act="check" ${this.busy ? 'disabled' : ''}>${s.check && s.check.running ? '自检中…' : '自检'}</button>
        ${k.has && !rec ? '<button class="btn ghost danger" data-act="delkey">删除</button>' : ''}</div></div>
      ${this.checkTable(s.check, rec)}
      <h4>导入密钥 <small>只存进这台 Mac 的钥匙串，界面和日志都不会显示原文</small></h4>
      ${this.importBlock(rec)}
      <h4>接口地址</h4>
      ${field('百炼 base URL', `<input type="text" data-cfg="provider.baseUrl" value="${esc(get(s.config, 'provider.baseUrl') || '')}" spellcheck="false">`, '默认 https://dashscope.aliyuncs.com；专属域名也可以')}
      <p class="foot muted">${rec ? '' : `数据目录：${esc(s.app.dataDir || '~/.daimao-studio')}`}</p>`;
  }

  // where='welcome' 时给粘贴框补上欢迎页的样式（app.css 里欢迎页那条规则只认 type=password）
  importBlock(rec, where = 'drawer') {
    let list = '';
    if (rec) list = '<p class="muted">录屏模式下不列出密钥来源。</p>';
    else if (this.sources === null) list = '<p class="muted">正在找这台 Mac 上已有的密钥…</p>';
    else if (this.sourcesErr) list = `<p class="msg warn">${esc(this.sourcesErr)}</p>`;
    else if (!this.sources.length) list = '<p class="muted">这台 Mac 上没找到现成的 DASHSCOPE_API_KEY，用下面两种方式导入。</p>';
    else {
      list = `<ul class="sources">${this.sources.map((x) => `
        <li><div><b>${esc(x.label)}</b><small>${esc(x.path || '')}${x.last4 ? ` · 尾号 ${esc(x.last4)}` : ''}</small></div>
        <button class="btn gold" data-act="import" data-src="${esc(x.id)}" ${this.busy ? 'disabled' : ''}>一键导入</button></li>`).join('')}</ul>`;
    }
    // 不用 <form> + type=password：Chrome 会把它当成登录密码，弹「要保存密码吗？」，一点就把密钥存进 Google 密码管理器。
    // 改成普通文本框 + 圆点遮挡；点「保存」或在框里按回车提交（见 onPasteKey）。
    const look = where === 'welcome'
      ? 'background:#0f0e0c;border:1px solid var(--line2);border-radius:.7rem;padding:.65rem .9rem;color:var(--ink);'
      : '';
    return `${list}
      <div class="paste" data-form="paste">
        <input type="text" name="key" placeholder="粘贴 sk- 开头的百炼密钥" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" data-keys="ignore" style="-webkit-text-security:disc;${look}">
        <button type="button" class="btn" data-act="paste" ${this.busy ? 'disabled' : ''}>保存</button>
      </div>
      <div class="row-btns"><button class="btn ghost" data-act="envfile" ${this.busy ? 'disabled' : ''}>选择 .env 文件…</button>
      <small class="muted">文件选择框里按 ⌘⇧. 可以显示隐藏文件</small>
      <button class="btn ghost" data-act="rescan">重新查找</button></div>`;
  }

  // rec：录屏模式。密钥那一行不显示来源和尾号，其他行里万一带了尾号也打码
  checkTable(check, rec = false) {
    if (!check) return '';
    if (check.running) return '<div class="checks running"><span class="spinner"></span> 正在逐项自检（翻译会真跑一句，几分钱以内）…</div>';
    if (check.error) return `<div class="msg error">自检没跑成：${esc(rec ? maskKeyTail(check.error) : check.error)}</div>`;
    const r = check.results || {};
    const rows = Object.keys(CHECK_LABELS).filter((k) => r[k]).map((k) => {
      const x = r[k];
      const cls = x.ok ? 'ok' : x.level === 'warn' ? 'warn' : 'bad';
      const detail = !rec ? (x.detail || '') : k === 'key' ? '录屏模式下不显示' : maskKeyTail(x.detail || '');
      return `<li class="${cls}"><i>${x.ok ? '✓' : x.level === 'warn' ? '?' : '!'}</i><b>${CHECK_LABELS[k]}</b><span>${esc(x.model || '')}</span><em>${x.ms != null ? esc(fmtSec(x.ms)) : ''}</em><small>${esc(detail)}</small></li>`;
    }).join('');
    return `<ul class="checks">${rows || '<li>没有结果</li>'}</ul>`;
  }

  sec_models(s) {
    const m = s.config.models || {};
    const lists = this.models || { chat: [], image: [], asr: [] };
    const dl = (id, arr) => `<datalist id="${id}">${(arr || []).map((x) => `<option value="${esc(typeof x === 'string' ? x : x.id)}">`).join('')}</datalist>`;
    const inp = (path, list, ph) => `<input type="text" list="${list}" data-cfg="${path}" value="${esc(get(s.config, path) || '')}" placeholder="${ph}" spellcheck="false">`;
    return `${dl('dl-chat', lists.chat)}${dl('dl-image', lists.image)}${dl('dl-asr', lists.asr)}
      ${field('翻译（大模型）', inp('models.translate', 'dl-chat', 'qwen3.8-flash'), '更快：qwen-flash；更稳：qwen-plus')}
      ${field('生图', inp('models.image', 'dl-image', 'qwen-image-2.0'), '备选 qwen-image-2.0-pro、wan2.7-image、z-image-turbo')}
      ${field('改图', inp('models.edit', 'dl-image', 'qwen-image-2.0'))}
      ${field('语音识别', inp('models.asr', 'dl-asr', 'qwen3-asr-flash'))}
      ${field('识别热词', `<input type="text" data-cfg="asr.hotwords" value="${esc(get(s.config, 'asr.hotwords') || '')}">`, '逗号分隔，帮识别认准专有名词')}
      <div class="row-btns"><button class="btn ghost" data-act="models">${this.models ? `刷新模型列表（${(lists.chat || []).length + (lists.image || []).length + (lists.asr || []).length} 个）` : '拉取模型列表'}</button>
      <small class="muted">${esc(m.translate || '')}</small></div>`;
  }

  sec_tools(s) {
    const tools = s.config.tools || [];
    const rows = tools.map((t, i) => {
      const desk = t.kind === 'desktop';
      const fixed = t.id === 'image-api' || t.id === 'frontmost';
      return `<div class="tool ${t.enabled === false ? 'off' : ''}">
        <div class="tool-h">
          <input class="tool-name" type="text" value="${esc(t.name)}" data-tool="${i}" data-field="name" spellcheck="false">
          <span class="chip">${desk ? '桌面工具' : '生图接口'}</span>
          <label class="mini-tog"><input type="checkbox" data-tool="${i}" data-field="enabled" ${t.enabled !== false ? 'checked' : ''}><i class="sw"></i></label>
          ${fixed ? '' : `<button class="icon-btn danger" data-act="deltool" data-i="${i}" title="删掉这个工具">✕</button>`}
        </div>
        ${desk ? `<div class="tool-g">
          ${field('应用名', `<input type="text" value="${esc(get(t, 'app.name') || '')}" data-tool="${i}" data-field="app.name" placeholder="终端 / Cursor">`)}
          ${field('Bundle ID', `<input type="text" value="${esc(get(t, 'app.bundleId') || '')}" data-tool="${i}" data-field="app.bundleId" placeholder="com.apple.Terminal" spellcheck="false">`)}
          ${field('启动命令', `<input type="text" value="${esc(get(t, 'launch.command') || '')}" data-tool="${i}" data-field="launch.command" placeholder="claude（可空）" spellcheck="false">`)}
          ${field('工作目录', `<input type="text" value="${esc(get(t, 'launch.workdir') || '')}" data-tool="${i}" data-field="launch.workdir" placeholder="可空" spellcheck="false">`)}
          ${field('叫法', `<input type="text" value="${esc((t.aliases || []).join(', '))}" data-tool="${i}" data-field="aliases" placeholder="逗号分隔，比如 claude, 克劳德">`, '说话里出现这些词就派给它')}
          ${field('粘贴后', selectHtml(`data-tool="${i}" data-field="send"`, t.send || 'return', [{ value: 'return', label: '按回车提交' }, { value: 'none', label: '只粘贴不提交' }]))}
        </div>` : `<p class="muted small">${esc(t.note || '百炼 qwen-image，结果回到工作台')}。台词里的「我设置的生图软件」就是它，名字可以改。</p>`}
      </div>`;
    }).join('');
    const imgOpts = tools.filter((t) => t.enabled !== false && t.kind === 'image-api').map((t) => ({ value: t.id, label: t.name }));
    const codeOpts = tools.filter((t) => t.kind === 'desktop' && t.enabled !== false).map((t) => ({ value: t.id, label: t.name }));
    return `<p class="muted">第 2–4 档只派给生图接口；桌面工具（切窗口、粘贴、回车）在第 5 档开放。</p>
      ${rows}
      <div class="row-btns"><button class="btn ghost" data-act="addtool">＋ 添加桌面工具</button></div>
      <h4>默认目标</h4>
      ${field('生成 / 修改默认派给', selectHtml('data-cfg="defaultImageTool"', s.config.defaultImageTool, imgOpts))}
      ${field('编程任务默认派给', codeOpts.length ? selectHtml('data-cfg="defaultCodeTool"', s.config.defaultCodeTool, codeOpts) : '<span class="muted">先打开一个桌面工具</span>')}`;
  }

  sec_keys(s) {
    const keys = s.config.keys || {};
    const rows = ACTION_ORDER.map((a) => {
      const list = keys[a] || [];
      const chips = list.map((c) => `<span class="keychip"><kbd>${esc(keyName(c))}</kbd><button data-act="unbind" data-a="${a}" data-code="${esc(c)}" title="解绑">✕</button></span>`).join('');
      const listening = this.binding === a;
      // 给「取消」录键时 Esc 就是要绑的键（误删了 Esc 还能绑回来）；给别的动作录键时 Esc＝不绑了
      const tip = a === 'cancel' ? '按下要绑定的键…（按 Esc 就绑 Esc；不绑了点「取消」）' : '按下要绑定的键…（Esc 取消）';
      return `<div class="row keyrow ${listening ? 'binding' : ''}"><span class="rl"><b>${esc(ACTION_LABELS[a])}</b></span>
        <span class="rc">${chips || '<span class="muted">没绑键</span>'}
        ${listening ? `<span class="bind-tip">${tip}</span><button class="btn ghost" data-act="bindstop">取消</button>` : `<button class="btn ghost" data-act="bind" data-a="${a}">＋ 绑定</button>`}</span></div>`;
    }).join('');
    return `<p class="muted">点「绑定」再按一个键。一个动作可以绑多个键（最多 ${MAX_KEYS_PER_ACTION} 个）；按住型：输入、圈选、对比。⌃ / ⌥ / ⇧ 单独按一下也能绑；道具发组合键（比如 ⌃⌥Y）时记成最后那个键（Y），带不带 ⌃⌥ 都认。⌘ 组合留给浏览器。</p>${rows}
      <h4>固定键</h4><p class="muted small">${Object.entries(FIXED).map(([c, t]) => `<kbd>${esc(keyName(c))}</kbd> ${t}`).join('　')}</p>
      <div class="row-btns"><button class="btn ghost" data-act="keysreset">恢复默认</button></div>`;
  }

  sec_handle(s) {
    const h = this.router ? this.router.handle : s.handle;
    const cfg = s.config.handle || {};
    const opts = HANDLE_ACTIONS.map((x) => ({ value: x.value, label: x.label }));
    const status = !h.supported ? '这个浏览器没有 WebHID：请用桌面版 Chrome 打开'
      : h.connected ? `已连接${h.name ? '：' + h.name : ''}${h.claimed ? ' · 麦克风已接管' : ''}` : (h.text || '没连接');
    return `<div class="keybox ${h.connected ? 'ok' : 'none'}"><i></i><div><b>AI品胜手柄</b><span>${esc(status)}</span></div>
      <div class="kb-act">${h.connected ? '<button class="btn ghost" data-act="hdisc">断开</button>' : `<button class="btn gold" data-act="hconn" ${h.supported ? '' : 'disabled'}>连接手柄</button>`}</div></div>
      <h4>四个键做什么</h4>
      ${HANDLE_KEYS.map((k) => field(`${k} 键`, selectHtml(`data-cfg="handle.${k}"`, cfg[k] || 'none', opts))).join('')}
      <p class="muted small">L 默认：450 ms 内松开＝执行，按满 450 ms＝圈选（按住期间移动指针画圈，松开收圈）。手柄同时是鼠标，在画布上按住 L 拖动也能圈。</p>
      <h4>麦克风</h4>
      ${toggle('data-act-change="claim"', !!cfg.claimMic, '接管手柄麦克风', '开了以后说话时打开手柄上的麦克风闸门。<b>接管期间手柄不能当鼠标用</b>，圈选请用电脑鼠标。')}
      <p class="muted small">没有实物？键盘上的 V（说话）、L（圈选）、R（换目标）同名键可以代替。</p>
      <h4>菜单栏助手</h4>
      ${this.router && this.router.helperOnline
        ? '<div class="msg ok">AI品胜手柄助手在线：工作台不在最前、也没接管手柄时，按键归助手——在任何软件里按住 V 说话、长按 L 圈屏幕。</div>'
        : '<div class="msg">AI品胜手柄助手没开。装上以后，在任何软件里都能用手柄说话打字、圈屏幕截图（安装：在 apps/daimao-studio/helper 里运行 ./build.sh --open）。</div>'}
      <p class="muted small">助手的键位、陀螺仪校准、灵敏度、新手教程都在菜单栏图标里。<a href="aipinsheng-helper://settings">打开助手的手柄设置</a> · <a href="aipinsheng-helper://tutorial">新手教程</a></p>`;
  }

  sec_mic(s) {
    const a = s.config.audio || {};
    const opts = [{ value: '', label: '自动（只在第 5 档已接管、按住手柄 V 时用手柄麦，其它时候系统默认）' }];
    (this.mics || []).forEach((d) => opts.push({ value: d.deviceId, label: d.label || '（没授权，看不到名字）' }));
    if (a.deviceId && !opts.some((o) => o.value === a.deviceId)) opts.push({ value: a.deviceId, label: '之前选的设备（现在不在）' });
    let pickLine = '';
    if (this.mics && this.describeMics) {
      // 和录音时 flow.pickDevice 同一条规则：量产手柄麦是闸门型，只有第 5 档、已接管、按住手柄 V（RECORD 回 OK）时闸门才开
      // （gateOpen=true）；第 1–4 档、没接管、或第 5 档用键盘 / 屏幕按钮说话时 gateOpen=false，不会选它。两种情况分开算。
      const claim = !!(s.config.handle && s.config.handle.claimMic);
      const base = { deviceId: a.deviceId, preferBoardMic: a.preferBoardMic !== false && claim, boardMicNames: a.boardMicNames };
      const shut = this.describeMics(this.mics, { ...base, gateOpen: false });
      const open = this.describeMics(this.mics, { ...base, gateOpen: true });
      const h = (this.router ? this.router.handle : s.handle) || {};
      const gateable = !!(stageInfo(s.stage).handle && h.claimed); // 第 5 档且已接管：按住手柄 V 时闸门会开
      const st = { board: '找到了手柄麦克风', default: '没找到手柄麦克风', unauthorized: '还没授权，看不到麦克风名字', none: '一个麦克风都没有' }[shut.state] || '';
      const name = (d) => `<b>${esc(d.picked.label || '系统默认')}</b>${d.picked.isBoard ? '（手柄麦）' : ''}`;
      const same = open.picked.deviceId === shut.picked.deviceId && open.picked.isBoard === shut.picked.isBoard;
      if (same) {
        pickLine = `<div class="msg ${shut.picked.isBoard ? 'ok' : ''}">将使用：${name(shut)} · ${st}</div>`;
      } else if (gateable) {
        pickLine = `<div class="msg ok">将使用：按住手柄 V：${name(open)}；键盘 / 屏幕按钮说话：${name(shut)} · ${st}</div>`;
      } else {
        pickLine = `<div class="msg">将使用：${name(shut)} · ${st}<br><small>第 5 档已接管、按住手柄 V 说话时才用手柄麦（${esc(open.picked.label || '')}）</small></div>`;
      }
    }
    return `${pickLine}${this.micErr ? `<div class="msg warn">${esc(this.micErr)}</div>` : ''}
      ${field('麦克风', selectHtml('data-cfg="audio.deviceId"', a.deviceId || '', opts))}
      <div class="row-btns"><button class="btn ghost" data-act="mics">刷新设备（第一次会问麦克风权限）</button></div>
      ${toggle('data-cfg="audio.preferBoardMic"', a.preferBoardMic !== false, '手柄麦优先', '只在第 5 档已接管、按住手柄 V 时用手柄麦（要先在「手柄」里打开「接管手柄麦」，固件不接管不放音；POC 麦不受此限）；镜 47–57 用桌面麦时关掉')}
      ${field('手柄麦的名字', `<input type="text" data-cfg="audio.boardMicNames" data-type="list" value="${esc((a.boardMicNames || []).join(', '))}">`, '逗号分隔，名字里包含就算')}
      ${s.mic.label ? `<p class="muted small">上次录音用的：${esc(s.mic.label)}</p>` : ''}`;
  }

  sec_image(s) {
    const im = s.config.image || {};
    return `${field('生图尺寸', selectHtml('data-cfg="image.size"', im.size || '1024*1024', IMAGE_SIZES))}
      ${toggle('data-cfg="image.strictLasso"', !!im.strictLasso, '严格只改圈内', '改图回来后，把新图按圈选范围（外扩 12 px、羽化 16 px）贴回旧图，圈外一个像素都不动。只影响工作台里的显示和导出；刷新页面后显示回模型原图。')}`;
  }

  sec_demo(s) {
    const ca = s.config.confirmApply || {};
    const ui = s.config.ui || {};
    const fs = Number(ui.fontScale) || 1;
    return `<h4>应用前确认 <small>开着：结果先当「候选」，执行键点头才算数</small></h4>
      ${STAGES.filter((x) => x.dispatch).map((x) => toggle(`data-cfg="confirmApply.${x.n}"`, !!ca[String(x.n)], `第 ${x.n} 档 · ${x.name}`, x.shots)).join('')}
      <h4>录屏</h4>
      ${toggle('data-cfg="ui.recordingMode"', !!ui.recordingMode, '录屏模式', '字号 ×1.15，隐藏设置按钮、打字框、提词卡和一切密钥信息；HUD 和流程条保留')}
      ${toggle('data-cfg="ui.showCues"', ui.showCues !== false, '显示提词卡', '录屏模式下默认藏起来，按 T 临时切换')}
      ${field('字号', `<input type="range" min="0.8" max="1.4" step="0.05" data-cfg="ui.fontScale" value="${fs}"><output>${Math.round(fs * 100)}%</output>`)}
      <h4>作品说明 <small>翻译时当背景，可空</small></h4>
      <textarea data-cfg="brief" rows="3" placeholder="比如：拼胜造物局的发布会主视觉，主角是AI品胜手柄">${esc(s.config.brief || '')}</textarea>`;
  }

  sec_prerun(s) {
    const pr = s.preRun || { results: [] };
    const busy = ['listening', 'transcribing', 'translating', 'dispatching'].includes(s.phase);
    const rows = SAMPLES.map((x, i) => {
      const r = (pr.results || []).find((y) => y.file === x.file);
      const cur = pr.current === x.file;
      return `<li class="${r ? (r.ok ? 'ok' : 'bad') : ''} ${cur ? 'cur' : ''}">
        <div class="pr-t"><b>${esc(x.text)}</b><small>${esc(x.file)} · 期望「${esc(x.expect)}」${x.expect === '生成' ? '（已有作品图时按「修改」算）' : ''}${x.lasso ? ' · 先自动圈中央' : ''}</small>
        ${r ? `<span class="pr-r">${r.ok ? '✓' : '!'} 识别 ${esc(fmtSec(r.asrMs))} · 首字 ${esc(fmtSec(r.firstMs))} · 翻译 ${esc(fmtSec(r.translateMs))}${r.makeMs ? ' · 出图 ' + esc(fmtSec(r.makeMs)) : ''} · [${esc(r.tag || '?')}]${r.ok && r.tagMatch === false ? ' · 和期望「' + esc(r.expect) + '」不一样' : ''}${r.note ? ' · ' + esc(r.note) : ''}${r.error ? ' · ' + esc(r.error) : ''}</span>` : ''}</div>
        <audio controls preload="none" src="${esc(sampleUrl(x.file))}"></audio>
        <button class="btn ghost" data-act="sample" data-i="${i}" ${busy || pr.running ? 'disabled' : ''}>跑这一句</button></li>`;
    }).join('');
    return `<p class="muted">用 samples 里的示例语音走真链路：识别 → 翻译 → 派活 → 出图，流程条会显示每段耗时。单句按当前档位的规矩走；「整条链路」会自动派活、自动采用。会真的花钱（每张图几毛钱以内）。</p>
      <ul class="prerun">${rows}</ul>
      <div class="row-btns"><button class="btn gold" data-act="prerun" ${busy || pr.running || s.stage < 2 ? 'disabled' : ''}>${pr.running ? '正在跑…（取消键停下）' : '整条链路跑一遍'}</button>
      ${s.stage < 2 ? '<small class="muted">要在第 2 档以上</small>' : s.stage < 4 ? '<small class="muted">第 4、5 档才会自动圈选</small>' : ''}</div>`;
  }

  sec_log() {
    return `<div class="row-btns"><button class="btn ghost" data-act="logclear">清屏</button><small class="muted">每 2 秒刷新；密钥会自动打码</small></div><ol class="log" id="log-list"></ol>`;
  }

  paintLog() {
    const el = this.body.querySelector('#log-list');
    if (!el) return;
    const c = this.flow.state.config;
    const rec = !!(c && c.ui && c.ui.recordingMode); // 录屏模式：日志里的密钥尾号打码
    el.innerHTML = this.logs.slice(-300).map((x) => `<li class="lv-${esc(x.level || 'info')}"><time>${esc(String(x.ts || '').slice(11, 19))}</time><span>${esc(rec ? maskKeyTail(x.text) : x.text)}</span></li>`).join('') || '<li class="muted">还没有日志</li>';
    el.scrollTop = el.scrollHeight;
  }

  sec_history(s) {
    const list = this.sessions;
    const items = list === null ? '<p class="muted">读取中…</p>' : !list.length ? '<p class="muted">还没有历史会话</p>'
      : `<ul class="sessions">${list.map((x) => `
        <li class="${x.id === s.session.id ? 'cur' : ''}">
          <span class="cover">${x.cover ? `<img src="${esc(typeof x.cover === 'string' ? x.cover : x.cover.url || '')}" alt="" loading="lazy">` : ''}</span>
          <div><b>${esc(fmtTime(x.updatedAt || x.createdAt))}</b><small>${Number(x.versions) || 0} 个版本 · 创建于 ${esc(fmtTime(x.createdAt))}</small></div>
          ${x.id === s.session.id ? '<span class="chip">当前</span>' : `<button class="btn ghost" data-act="opensess" data-id="${esc(x.id)}">打开</button>`}
        </li>`).join('')}</ul>`;
    return `<div class="row-btns"><button class="btn gold" data-act="newsess">＋ 新会话</button><button class="btn ghost" data-act="sessions">刷新</button></div>${items}`;
  }

  // =================== 事件 ===================
  async onClick(e, where) {
    const nav = e.target.closest('[data-sec]');
    if (nav) {
      this.stopBinding(); // 录键中途切分区：先摘掉 window 上的录键监听（keydown / keyup 捕获），router.suspended 也恢复
      this.section = nav.dataset.sec; this.renderNav(); this.onSectionShown(); return;
    }
    const b = e.target.closest('[data-act]');
    if (!b) return;
    const act = b.dataset.act;
    const f = this.flow;
    try {
      switch (act) {
        case 'close': this.close(); break;
        case 'check': await this.runCheck(); break;
        case 'delkey':
          if (!confirm('从钥匙串里删掉百炼密钥？之后要重新导入才能用。')) return;
          await f.deleteKey(); this.setMsg('密钥删掉了', 'ok'); break;
        case 'import': await this.doImport({ sourceId: b.dataset.src }, where); break;
        case 'paste': await this.onPaste(b.closest('.paste'), where); break;
        case 'envfile': this.fileKey.dataset.where = where; this.fileKey.value = ''; this.fileKey.click(); break;
        case 'rescan': this.sources = null; this.renderAll(); await this.loadSources(); break;
        case 'models': await this.loadModels(true); break;
        case 'addtool': await this.addTool(); break;
        case 'deltool': await this.delTool(Number(b.dataset.i)); break;
        case 'bind': this.startBinding(b.dataset.a); break;
        case 'bindstop': this.stopBinding(); this.renderSection(true); break;
        case 'unbind': await this.unbind(b.dataset.a, b.dataset.code); break;
        case 'keysreset': await f.updateConfig({ keys: DEFAULT_KEYS }); this.setMsg('按键恢复默认了', 'ok'); break;
        case 'hconn': await this.connectHandle(); break;
        case 'hdisc': await this.router.disconnectHandle(); f.setHandle(this.router.handle); break;
        case 'mics': await this.loadMics(true); break;
        case 'sample': this.close(); await f.runSample(SAMPLES[Number(b.dataset.i)]); this.open('prerun'); break;
        case 'prerun': this.close(); await f.runAllSamples(); this.open('prerun'); break;
        case 'logclear': this.logs = []; this.paintLog(); break;
        case 'sessions': await this.loadSessions(); break;
        case 'newsess': await f.newSession(); await this.loadSessions(); break;
        case 'opensess': await f.openSession(b.dataset.id); await this.loadSessions(); break;
        case 'w-enter': f.dismissWelcome(); break;
        case 'w-skip': f.dismissWelcome({ remember: true }); break;
        default: break;
      }
    } catch (err) {
      this.report(err.message || String(err), where);
    }
  }

  report(text, where, tone = 'error') {
    if (where === 'welcome') { this.welcomeMsg = { text, tone }; this.renderWelcome(this.flow.state, true); }
    else this.setMsg(text, tone);
  }

  async onChange(e) {
    const t = e.target;
    const f = this.flow;
    try {
      if (t.dataset.actChange === 'claim') { await this.claimMic(t.checked); return; }
      if (t.dataset.tool !== undefined) { await this.editTool(Number(t.dataset.tool), t.dataset.field, t.type === 'checkbox' ? t.checked : t.value); return; }
      const path = t.dataset.cfg;
      if (!path) return;
      let v;
      if (t.type === 'checkbox') v = t.checked;
      else if (t.type === 'range' || t.type === 'number') v = Number(t.value);
      else if (t.dataset.type === 'list') v = t.value.split(/[,，]/).map((x) => x.trim()).filter(Boolean);
      else v = t.value.trim();
      if (t.type === 'range') { const o = t.parentElement.querySelector('output'); if (o) o.textContent = Math.round(v * 100) + '%'; }
      await f.updateConfig(partialOf(path, v));
      this.msg = null;
      this.flashSaved(t);
    } catch (err) {
      this.setMsg('没存上：' + (err.message || err), 'error');
    }
  }

  flashSaved(el) {
    const row = el.closest('.row, .tool, textarea') || el;
    row.classList.remove('saved'); void row.offsetWidth; row.classList.add('saved');
  }

  renderAll() { this.renderSection(true); this.renderWelcome(this.flow.state, true); }

  // ---------- 密钥 ----------
  async loadSources() {
    try {
      const r = await this.api.keySources();
      this.sources = r.sources || [];
      this.sourcesErr = '';
    } catch (e) {
      this.sources = [];
      this.sourcesErr = '找不到可导入的来源：' + e.message;
    }
    this.renderAll();
  }

  async doImport(body, where) {
    this.busy = 'import';
    this.report('正在导入并试连百炼…', where, 'info');
    try {
      const check = await this.flow.importKey(body);
      this.afterKeySaved(check, where);
    } finally { this.busy = ''; this.renderAll(); }
  }

  // box：包着粘贴框和「保存」按钮的那个 .paste 容器
  async onPaste(box, where) {
    const inp = box && box.querySelector('input[name="key"]');
    const key = inp ? inp.value.trim() : '';
    if (!key) { this.report('先粘贴密钥', where, 'warn'); return; }
    if (inp) inp.value = '';
    this.busy = 'paste';
    this.report('正在保存并试连百炼…', where, 'info');
    try {
      const check = await this.flow.saveKey(key);
      this.afterKeySaved(check, where);
    } finally { this.busy = ''; this.renderAll(); }
  }

  async onEnvFile() {
    const file = this.fileKey.files && this.fileKey.files[0];
    const where = this.fileKey.dataset.where || 'drawer';
    if (!file) return;
    if (file.size > 256 * 1024) { this.report('这个文件太大了，不像 .env', where, 'warn'); return; }
    try {
      const text = await file.text();
      this.fileKey.value = '';
      if (!/DASHSCOPE_API_KEY\s*=/.test(text)) { this.report(`「${file.name}」里没有 DASHSCOPE_API_KEY=`, where, 'warn'); return; }
      await this.doImport({ text }, where);
    } catch (e) {
      this.report(e.message || String(e), where);
    }
  }

  afterKeySaved(check, where) {
    if (check && check.warning) this.report(check.warning, where, 'warn');
    else if (check && check.ok === false) this.report('密钥存好了，但试连没通过：' + ((check.error && (check.error.message || check.error)) || '请看自检'), where, 'warn');
    else this.report(`密钥存好了${check && check.ms != null ? `，试连通过（${fmtSec(check.ms)}）` : ''}，正在自检…`, where, 'ok');
    this.runCheck(where).catch(() => {});
  }

  async runCheck(where = 'drawer') {
    this.busy = 'check';
    this.renderAll();
    try {
      const r = await this.flow.runCheck();
      const bad = Object.entries(r.results || {}).filter(([, x]) => x && x.ok === false && x.level !== 'warn').map(([k]) => CHECK_LABELS[k] || k);
      this.report(bad.length ? `自检有 ${bad.length} 项没过：${bad.join('、')}` : '自检全部通过', where, bad.length ? 'warn' : 'ok');
    } catch (e) {
      this.report('自检没跑成：' + e.message, where);
    } finally { this.busy = ''; this.renderAll(); }
  }

  // ---------- 模型 / 会话 / 日志 / 麦克风 ----------
  async loadModels(force = false) {
    if (this.models && !force) return;
    try {
      const r = await this.api.models();
      this.models = { chat: r.chat || [], image: r.image || [], asr: r.asr || [] };
      this.msg = null;
    } catch (e) {
      this.msg = { text: '模型列表拉不下来：' + e.message, tone: 'warn' };
    }
    this.renderSection(true);
  }

  async loadSessions() {
    try { const r = await this.api.sessions(); this.sessions = r.sessions || []; } catch (e) { this.sessions = []; this.msg = { text: '历史会话读不出来：' + e.message, tone: 'warn' }; }
    this.renderSection(true);
  }

  startLogPoll() {
    const poll = async () => {
      try {
        const r = await this.api.log(this.logAfter);
        const list = r.entries || [];
        if (list.length) {
          this.logs.push(...list);
          this.logAfter = list[list.length - 1].seq;
          if (this.logs.length > 600) this.logs = this.logs.slice(-400);
          this.paintLog();
        }
      } catch { /* 服务断了就等下一轮 */ }
    };
    poll();
    this.logTimer = setInterval(poll, 2000);
  }
  stopLogPoll() { if (this.logTimer) { clearInterval(this.logTimer); this.logTimer = null; } }

  async loadMics(permission) {
    if (!this.listMics) { this.micErr = '录音模块没加载上'; this.renderSection(true); return; }
    try { this.mics = await this.listMics({ requestPermission: permission }); this.micErr = ''; } catch (e) { this.micErr = e.message || String(e); }
    this.renderSection(true);
  }

  // ---------- 派活工具 ----------
  async editTool(i, fieldPath, value) {
    const tools = JSON.parse(JSON.stringify(this.flow.state.config.tools || []));
    const t = tools[i];
    if (!t) return;
    if (fieldPath === 'aliases') value = String(value).split(/[,，]/).map((x) => x.trim()).filter(Boolean);
    if (typeof value === 'string') value = value.trim();
    if (fieldPath === 'name' && !value) { this.setMsg('名字不能空', 'warn'); return; }
    const keys = fieldPath.split('.');
    let o = t;
    keys.slice(0, -1).forEach((k) => { if (!o[k] || typeof o[k] !== 'object') o[k] = {}; o = o[k]; });
    o[keys[keys.length - 1]] = value;
    await this.flow.updateConfig({ tools });
    this.msg = null;
  }
  async addTool() {
    const tools = JSON.parse(JSON.stringify(this.flow.state.config.tools || []));
    tools.push({ id: 'tool-' + Date.now().toString(36), name: '新桌面工具', kind: 'desktop', aliases: [], app: { bundleId: '', name: '' }, launch: { command: '', workdir: '', newWindow: false }, send: 'return', enabled: true });
    await this.flow.updateConfig({ tools });
    this.setMsg('加好了：填上应用名或 Bundle ID 就能用（第 5 档）', 'ok');
  }
  async delTool(i) {
    const tools = JSON.parse(JSON.stringify(this.flow.state.config.tools || []));
    const t = tools[i];
    if (!t || !confirm(`删掉「${t.name}」？`)) return;
    tools.splice(i, 1);
    await this.flow.updateConfig({ tools });
    this.setMsg(`删掉了「${t.name}」`, 'ok');
  }

  // ---------- 按键绑定 ----------
  // 录键规则要和 input.js 能触发的一致：
  //   - Esc：给别的动作录键时＝取消录键，不绑走（Esc 是「取消」的默认键）；给「取消」录键时 Esc 就是要绑的键
  //     （误删了 Esc 还能绑回来；这时想不绑了点旁边的「取消」按钮，或等 10 秒超时）；
  //   - 切分区、关抽屉、10 秒超时都会结束录键；
  //   - ⌘ 和带 ⌘ 的键：不收（输入层把 ⌘ 组合留给浏览器）；
  //   - ⌃ / ⌥ / ⇧ 先按下：先记着；接着按了别的键 → 绑那个键（组合键 ⌃⌥Y 记成 KeyY，输入层带着 ⌃⌥ 也认），
  //     什么都没按就松开 → 绑这个修饰键本身（比如右 Option 按住说话）。
  startBinding(action) {
    this.stopBinding();
    this.binding = action;
    this.bindMod = null;
    if (this.router) this.router.suspended = true;
    const finish = (code) => {
      const a = this.binding;
      this.stopBinding();
      this.bind1(a, code).catch((err) => this.setMsg(err.message, 'error'));
    };
    this.bindHandler = (e) => {
      e.preventDefault();
      e.stopPropagation();
      e.stopImmediatePropagation();
      if (e.repeat) return;
      const code = e.code;
      if (code === 'Escape' && this.binding !== 'cancel') { this.stopBinding(); this.renderSection(true); return; }
      if (!code || META_CODES.includes(code)) return;
      if (MODIFIER_CODES.includes(code)) { this.bindMod = code; return; }
      if (e.metaKey) { this.setMsg('⌘ 组合键留给浏览器，换一个键（⌃ / ⌥ 组合可以）', 'warn'); return; }
      finish(code);
    };
    // 松开不拦（别的模块的 keyup 照常收尾），只看是不是「单独按了一下修饰键」
    this.bindUpHandler = (e) => {
      if (this.bindMod && e.code === this.bindMod) finish(this.bindMod);
    };
    window.addEventListener('keydown', this.bindHandler, true);
    window.addEventListener('keyup', this.bindUpHandler, true);
    this.bindTimer = setTimeout(() => { this.stopBinding(); this.renderSection(true); }, 10000);
    this.renderSection(true);
  }
  stopBinding() {
    if (this.bindHandler) window.removeEventListener('keydown', this.bindHandler, true);
    if (this.bindUpHandler) window.removeEventListener('keyup', this.bindUpHandler, true);
    this.bindHandler = null;
    this.bindUpHandler = null;
    this.bindMod = null;
    clearTimeout(this.bindTimer);
    if (this.binding && this.router) setTimeout(() => { this.router.suspended = false; }, 0);
    this.binding = null;
  }
  async bind1(action, code) {
    if (!code) return;
    const keys = JSON.parse(JSON.stringify(this.flow.state.config.keys || {}));
    const cur = keys[action] || [];
    // 已经绑满：不改任何配置（尤其别把这个键从别的动作上摘下来——服务端会把第 7 个截掉，结果两边都没了）
    if (!cur.includes(code) && cur.length >= MAX_KEYS_PER_ACTION) {
      this.setMsg(`一个动作最多绑 ${MAX_KEYS_PER_ACTION} 个键，先删掉一个（「${ACTION_LABELS[action] || action}」已经绑了 ${cur.length} 个，${keyName(code)} 没绑上）`, 'warn');
      return;
    }
    let moved = '';
    for (const a of Object.keys(keys)) {
      if (a !== action && (keys[a] || []).includes(code)) { keys[a] = keys[a].filter((c) => c !== code); moved = ACTION_LABELS[a] || a; }
    }
    keys[action] = [...new Set([...(keys[action] || []), code])];
    await this.flow.updateConfig({ keys });
    const warn = FIXED[code] ? `（它原本是「${FIXED[code]}」，现在以你的绑定为准）` : '';
    this.setMsg(`${keyName(code)} 绑给了「${ACTION_LABELS[action]}」${moved ? `，从「${moved}」挪过来` : ''}${warn}`, 'ok');
  }
  async unbind(action, code) {
    const keys = JSON.parse(JSON.stringify(this.flow.state.config.keys || {}));
    keys[action] = (keys[action] || []).filter((c) => c !== code);
    await this.flow.updateConfig({ keys });
    this.msg = null;
  }

  // ---------- 手柄 ----------
  async connectHandle() {
    if (!this.router) throw new Error('手柄模块没加载上');
    this.setMsg('在弹出的列表里选 AI品胜手柄（列表里显示为「AI KEY …」）…', 'info');
    await this.router.connectHandle(); // 开了「接管手柄麦克风」时，connectHandle 内部会自动接管
    this.flow.setHandle(this.router.handle);
    this.setMsg(this.router.handle.connected ? '手柄连上了' : (this.router.handle.text || '没连上'), this.router.handle.connected ? 'ok' : 'warn');
  }
  async claimMic(on) {
    const r = this.router;
    const connected = !!(r && r.handle.connected);
    // 接管时正有手柄键按着（比如拿手柄的 L 当鼠标点这个开关）：claimHandleMic(true) 不发 CLAIM、立即返回 false，
    // 记成「待接管」，手柄键全松开后补发；接不上才抛错（抛错就不改配置）
    if (connected) await r.claimHandleMic(!!on);
    await this.flow.updateConfig({ handle: { claimMic: !!on } });
    // 补发要看配置里 claimMic 开没开：键在配置写好之前就松开了的，补发那次被跳过，这里再接一次
    if (on && connected && !r.handle.claimed && !r.pendingReclaim && typeof r.maybeReclaim === 'function') await r.maybeReclaim();
    if (r) this.flow.setHandle(r.handle);
    if (!on) { this.setMsg('已交还手柄麦克风', 'ok'); return; }
    if (!connected || r.handle.claimed) { this.setMsg('接管了手柄麦克风：这期间手柄不能当鼠标', 'ok'); return; }
    if (r.pendingReclaim) { this.setMsg('松开手柄上的键就接管手柄麦克风（接管期间手柄不能当鼠标）', 'info'); return; }
    this.setMsg('开关打开了，但手柄还没接管：' + (r.handle.text || '原因不明'), 'warn');
  }

  // =================== 欢迎页 ===================
  renderWelcome(s, force = false) {
    const show = !!(s.welcome && s.boot === 'ready');
    this.welcome.hidden = !show;
    document.body.classList.toggle('welcome-on', show);
    if (!show) { this.wsig = ''; return; }
    if (show && this.sources === null && !this.loadingSources) {
      this.loadingSources = true;
      this.loadSources().finally(() => { this.loadingSources = false; });
    }
    const k = s.keys.dashscope || {};
    const rec = !!(s.config && s.config.ui && s.config.ui.recordingMode); // 录屏模式：自检表和来源列表都不露尾号
    const sig = JSON.stringify([this.sources, this.sourcesErr, k, s.check, this.welcomeMsg, this.busy, rec]);
    if (!force && sig === this.wsig) return;
    this.wsig = sig;
    const m = this.welcomeMsg;
    this.welcome.innerHTML = `
      <div class="wl-card">
        <div class="wl-brand"><svg class="wl-arc" viewBox="0 0 120 120" aria-hidden="true"><path d="M40 110 C26 62 62 16 92 32 C112 44 98 68 80 58" fill="none" stroke="url(#goldStroke)" stroke-width="9" stroke-linecap="round"/></svg>
          <div><h1>AI品胜手柄工作台</h1><p>把人说的话（加上圈出来的位置）翻译成 AI 能执行的任务，派出去，结果回到眼前。</p></div></div>
        <h2>${k.has ? '密钥已就绪' : '第一步：导入百炼密钥'}</h2>
        <p class="muted">语音识别、翻译、生图都用同一把阿里云百炼密钥。它只存进这台 Mac 的钥匙串，界面和日志里只显示尾号。</p>
        ${m ? `<div class="msg ${m.tone || ''}">${esc(m.text)}</div>` : ''}
        ${k.has ? this.checkTable(s.check, rec) : this.importBlock(rec, 'welcome')}
        <div class="wl-foot">
          ${k.has ? '<button class="btn gold big" data-act="w-enter">进入工作台</button>' : '<button class="btn ghost" data-act="w-skip">先不导入，进去看看</button>'}
          <span class="muted small">之后在 设置 · 连接与密钥 里随时改（按 , 打开设置）</span>
        </div>
      </div>`;
  }
}

function sourceName(src) {
  return { keychain: '钥匙串', env: '环境变量', memory: '本次运行内存（重启后要重新导入）' }[src] || src || '未知来源';
}
