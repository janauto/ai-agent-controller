// 灵动岛 HUD（DESIGN §4.9）：顶部居中的胶囊，只负责「显示」。
// 状态全部来自 flow.state；电平和键帽是高频 / 一次性的视觉，main.js 直接调 level() / key()。

import { firstKeyName, stageInfo } from './cues.js';
import { versionLabel, fmtSec, executeStep, cancelStep } from './flow.js';

const WAVE_BARS = 18;
// 取消键在候选 / 回看时实际做的事 → 键帽后面写的字
const CANCEL_WORDS = { reject: '退回', 'exit-browse': '回到当前', 'clear-lasso': '清掉圈' };
const ARC_SVG = `<svg class="ahoge-mark" viewBox="0 0 40 40" aria-hidden="true"><path d="M13 36 C9 20 21 6 30 11 C36 15 31 22 26 18.5" fill="none" stroke="currentColor" stroke-width="4.2" stroke-linecap="round"/></svg>`;

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

export class Hud {
  constructor(el) {
    this.el = el;
    el.innerHTML = `
      <div class="isl" data-mode="idle">
        <span class="isl-mark">${ARC_SVG}</span>
        <div class="isl-body"></div>
      </div>
      <div class="keycaps" aria-live="off"></div>`;
    this.isl = el.querySelector('.isl');
    this.body = el.querySelector('.isl-body');
    this.caps = el.querySelector('.keycaps');
    this.levels = new Array(WAVE_BARS).fill(0);
    this.noticeId = 0;
    this.noticeUntil = 0;
    this.noticeTimer = null;
    this.lastKey = '';
    this.state = null;
    this.tick = null;
  }

  // ---------- 电平波形（录音时 30–60 次/秒） ----------
  level(v) {
    this.levels.push(Math.max(0, Math.min(1, v || 0)));
    if (this.levels.length > WAVE_BARS) this.levels.shift();
    const bars = this.body.querySelectorAll('.wave i');
    if (!bars.length) return;
    for (let i = 0; i < bars.length; i++) {
      const lv = this.levels[i] || 0;
      bars[i].style.transform = `scaleY(${(0.14 + Math.sqrt(lv) * 0.86).toFixed(3)})`;
    }
  }

  // ---------- 键帽弹出 0.8 s ----------
  key(label, { down = true } = {}) {
    if (!down || !label) return;
    const cap = document.createElement('span');
    cap.className = 'keycap';
    cap.textContent = label;
    this.caps.appendChild(cap);
    while (this.caps.children.length > 3) this.caps.firstElementChild.remove();
    setTimeout(() => cap.classList.add('out'), 800);
    setTimeout(() => cap.remove(), 1150);
  }

  // ---------- 主渲染 ----------
  render(s) {
    this.state = s;
    const now = Date.now();
    const n = s.notice;
    if (n && n.id !== this.noticeId) {
      this.noticeId = n.id;
      this.noticeUntil = now + (n.ms || 2400);
      clearTimeout(this.noticeTimer);
      this.noticeTimer = setTimeout(() => this.state && this.render(this.state), (n.ms || 2400) + 30);
    }
    const showNotice = n && now < this.noticeUntil && !['listening'].includes(s.phase);
    const view = showNotice ? this.noticeView(n) : this.phaseView(s);
    this.apply(view);
    // 计时类状态每 100 ms 刷新一次秒数
    const ticking = !showNotice && ['listening', 'dispatching', 'transcribing', 'translating'].includes(s.phase);
    if (ticking && !this.tick) this.tick = setInterval(() => this.state && this.refreshTimer(), 100);
    if (!ticking && this.tick) { clearInterval(this.tick); this.tick = null; }
  }

  refreshTimer() {
    const s = this.state;
    const el = this.body.querySelector('[data-timer]');
    if (!el) return;
    const t0 = s.phase === 'listening' ? s.listenStartedAt : s.phase === 'dispatching' ? s.makeStartedAt : s.runStartedAt;
    if (t0) el.textContent = fmtSec(Date.now() - t0);
  }

  apply(v) {
    const key = v.mode + '|' + v.html;
    this.isl.dataset.mode = v.mode;
    this.isl.dataset.tone = v.tone || '';
    if (key === this.lastKey) return;
    const sameMode = this.lastKey.split('|')[0] === v.mode;
    this.lastKey = key;
    this.body.innerHTML = v.html;
    if (!sameMode) {
      this.body.classList.remove('swap');
      void this.body.offsetWidth;
      this.body.classList.add('swap');
    }
    if (v.mode === 'listen') this.level(0);
    this.refreshTimer();
  }

  noticeView(n) {
    const tone = n.tone || 'info';
    const icon = tone === 'ok' ? '<span class="isl-check">✓</span>' : tone === 'error' ? '<span class="isl-bang">!</span>' : tone === 'warn' ? '<span class="isl-dot warn"></span>' : '<span class="isl-dot"></span>';
    return { mode: 'notice', tone, html: `${icon}<span class="isl-text">${esc(n.text)}</span>` };
  }

  phaseView(s) {
    const keys = (s.config && s.config.keys) || {};
    const ex = esc(firstKeyName(keys, 'execute') || '回车');
    const ca = esc(firstKeyName(keys, 'cancel') || 'Esc');
    const st = stageInfo(s.stage);
    switch (s.phase) {
      case 'listening':
        return { mode: 'listen', html: `<span class="rec-dot"></span><span class="wave">${'<i></i>'.repeat(WAVE_BARS)}</span><span class="isl-text">在听</span><span class="isl-time" data-timer></span>` };
      case 'transcribing':
        return { mode: 'think', html: `<span class="spinner"></span><span class="isl-text shimmer">听懂中…</span>` };
      case 'translating':
        return { mode: 'think', html: `<span class="spinner"></span><span class="isl-text shimmer">翻译中${s.tag ? ` · <em>${esc(s.tag)}</em>` : '…'}</span><span class="isl-time" data-timer></span>` };
      case 'dispatching': {
        const name = esc((s.plan && s.plan.toolName) || '工具');
        return { mode: 'think', html: `<span class="spinner gold"></span><span class="isl-text">派给 <em>${name}</em></span><span class="isl-time" data-timer></span>` };
      }
      // 键帽写的动作一律按 executeStep / cancelStep 的真实结果来（F9），不按相位想当然
      case 'ready': {
        if (s.tag === '反问') return { mode: 'hint', tone: 'warn', html: `<span class="isl-dot warn"></span><span class="isl-text">它在反问：先圈出来再说</span>` };
        const act = executeStep(s);
        if (act === 'adopt-browse') return { mode: 'hint', html: `<span class="isl-dot"></span><span class="isl-text">提示词好了 · <kbd>${ex}</kbd> 先切回 <em>${esc(versionLabel(s.session, s.browseId))}</em> 再派</span>` };
        if (act === 'copy' || !st.dispatch) return { mode: 'hint', html: `<span class="isl-dot"></span><span class="isl-text">提示词好了 · <kbd>${ex}</kbd> 复制</span>` };
        return { mode: 'hint', html: `<span class="isl-dot"></span><span class="isl-text">提示词好了 · <kbd>${ex}</kbd> 派活</span>` };
      }
      case 'candidate': {
        const act = executeStep(s);
        const cs = cancelStep(s, { lassoHas: !!(s.lasso && s.lasso.has), lassoDrawing: !!(s.lasso && s.lasso.drawing) });
        const caPart = CANCEL_WORDS[cs] ? ` · <kbd>${ca}</kbd> ${CANCEL_WORDS[cs]}` : '';
        if (act === 'adopt-browse') {
          const bl = esc(versionLabel(s.session, s.browseId));
          return { mode: 'hint', html: `<span class="isl-dot"></span><span class="isl-text">正在回看 <em>${bl}</em> · <kbd>${ex}</kbd> 切回这一版${caPart}</span>` };
        }
        const lb = esc(versionLabel(s.session, s.candidateId));
        const exPart = act === 'adopt' ? ` · <kbd>${ex}</kbd> 采用` : '';
        return { mode: 'hint', tone: 'ok', html: `<span class="isl-check">✓</span><span class="isl-text">新版本 <em>${lb}</em>${exPart}${caPart}</span>` };
      }
      case 'error': {
        const msg = esc((s.error && s.error.message) || '出错了');
        return { mode: 'hint', tone: 'error', html: `<span class="isl-bang">!</span><span class="isl-text">${msg}</span>` };
      }
      default: {
        const done = s.steps && s.steps.make && s.steps.make.status === 'done' && s.steps.make.ms;
        const recent = done && s.makeStartedAt && Date.now() - s.makeStartedAt < 15000;
        if (recent) return { mode: 'done', tone: 'ok', html: `<span class="isl-check">✓</span><span class="isl-text">完成 <em>${esc(fmtSec(s.steps.make.ms))}</em></span>` };
        if (!s.online) return { mode: 'hint', tone: 'error', html: `<span class="isl-bang">!</span><span class="isl-text">本机服务没开</span>` };
        return { mode: 'idle', html: `<span class="isl-text">AI品胜手柄 · 待命</span>` };
      }
    }
  }
}
