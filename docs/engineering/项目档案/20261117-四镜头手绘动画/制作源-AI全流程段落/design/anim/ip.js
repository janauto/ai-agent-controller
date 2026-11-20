// 用户 IP 的独立动画（Figma『ip汇报』节点 792:1710，2026-11-20）：纯黑圆身、两只白色大眼睛带黑瞳孔，无嘴无四肢。
// 全部是矢量 SVG + Web Animations，动作只做整组变换（缩放 / 位移 / 旋转 / 透明度），不扭曲任何像素，所以不会撕裂。
// 比例与 tools/doodle.py 的 Doodle.ip() 一致：圆眼 0.38 r、扁眼 0.42×0.26 r，眼心 ±0.42 r、-0.12 r，瞳孔外留白边。
// params:
//   c [x, y] 层内中心；r 半径；flat -1/1 扁眼在哪一侧；dir0 [dx, dy] 初始视线；ink 身体颜色
//   actions [{type, t(ms), dir, dur, ang}]，type ∈ appear look blink nod tilt wiggle hop happy
// In the film the Skill prepends an SVG kit (NS, svg, add …); stand-alone renders have none, so use our own names.
const XNS = 'http://www.w3.org/2000/svg';
const stage = (typeof svg !== 'undefined') ? svg : (() => { const s = document.createElementNS(XNS, 'svg');
  s.setAttribute('width', ctx.width); s.setAttribute('height', ctx.height); root.appendChild(s); return s; })();
stage.style.overflow = 'visible';
const el = (tag, attrs, parent) => { const n = document.createElementNS(XNS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); (parent || stage).appendChild(n); return n; };
const live = (n, origin) => { n.style.transformBox = 'fill-box'; n.style.transformOrigin = origin || 'center'; return n; };
const go = (node, frames, t, dur, fill, easing) => node.animate(frames, { delay: Math.max(0, t), duration: dur, fill: fill || 'none', easing: easing || 'ease-in-out' });
const unit = (d) => { const L = Math.hypot(d[0], d[1]) || 1; return [d[0] / L, d[1] / L]; };
const BLACK = p.ink || '#141414', WHITE = '#FFFFFF';
const [cx, cy] = p.c, r = p.r, flat = p.flat || -1;
const actions = (p.actions || []).slice().sort((a, b) => a.t - b.t);
const appearAt = (actions.find((a) => a.type === 'appear') || { t: null }).t;

// layers: place (static position) > shadow, dots, pop > hop > tilt > breathe > body + face
const place = el('g', { transform: `translate(${cx} ${cy})` });
const shadow = live(el('g', {}, place));
el('ellipse', { cx: 0, cy: r * 1.17, rx: r * 0.70, ry: r * 0.12, fill: '#000000', opacity: 0.13 }, shadow);
const pop = live(el('g', {}, place), '50% 100%');
const hop = live(el('g', {}, pop), '50% 100%');
const tilt = live(el('g', {}, hop), '50% 100%');
const breathe = live(el('g', {}, tilt), '50% 100%');
el('circle', { cx: 0, cy: 0, r: r, fill: BLACK }, breathe);
const face = el('g', {}, breathe);
const faceMove = live(el('g', {}, face));
const openEyes = el('g', {}, faceMove), happyEyes = el('g', { opacity: 0 }, faceMove);
const eyes = [];
let clipN = 0;
[-1, 1].forEach((side) => {
  const isFlat = side === flat;
  const rx = (isFlat ? 0.42 : 0.38) * r, ry = (isFlat ? 0.26 : 0.38) * r;
  const pr = Math.min(rx, ry) * (isFlat ? 0.76 : 0.52), m = isFlat ? 0.68 : 0.80;
  const ex = side * 0.42 * r, ey = -0.12 * r;
  const at = el('g', { transform: `translate(${ex} ${ey})` }, openEyes);
  const lid = live(el('g', {}, at));                       // blink: squash this group vertically
  const id = `ipclip${Math.round(cx)}_${Math.round(cy)}_${clipN++}`;
  const cp = el('clipPath', { id }, stage);
  el('ellipse', { cx: 0, cy: 0, rx, ry }, cp);
  el('ellipse', { cx: 0, cy: 0, rx, ry, fill: WHITE }, lid);
  const holder = el('g', { 'clip-path': `url(#${id})` }, lid);
  const pupil = live(el('g', {}, holder));
  el('circle', { cx: 0, cy: 0, r: pr, fill: BLACK }, pupil);
  el('path', { d: `M ${ex - 0.26 * r} ${ey + 0.07 * r} Q ${ex} ${ey - 0.30 * r} ${ex + 0.26 * r} ${ey + 0.07 * r}`, stroke: WHITE,
               'stroke-width': 0.12 * r, 'stroke-linecap': 'round', fill: 'none' }, happyEyes);
  eyes.push({ lid, pupil, travel: [(rx - pr) * m, (ry - pr) * m] });
});
// where the pupils point (and the face slides a little toward the look)
const lookFrames = (d) => { const u = unit(d); return { pupil: (e) => `translate(${u[0] * e.travel[0]}px, ${u[1] * e.travel[1]}px)`,
                                                      face: `translate(${u[0] * 0.10 * r}px, ${u[1] * 0.07 * r}px)` }; };
let dir = p.dir0 || [-1, 0];
const settle = (d, t, dur) => {
  const from = lookFrames(dir), to = lookFrames(d);
  eyes.forEach((e) => go(e.pupil, [{ transform: from.pupil(e) }, { transform: to.pupil(e) }], t, dur, 'forwards', 'cubic-bezier(.3,.9,.4,1.15)'));
  go(faceMove, [{ transform: from.face }, { transform: to.face }], t, dur, 'forwards');
  dir = d;
};
settle(dir, 0, 1);

// appear: four small dots fly together and the body pops out of them, eyes open last
if (appearAt !== null) {
  const D = 720;
  go(pop, [{ transform: 'scale(0)' }, { transform: 'scale(0)', offset: 0.42 }, { transform: 'scale(1.16)', offset: 0.72 }, { transform: 'scale(1)' }],
     appearAt, D, 'both', 'ease-out');
  go(shadow, [{ transform: 'scale(0)' }, { transform: 'scale(0)', offset: 0.42 }, { transform: 'scale(1)' }], appearAt, D, 'both');
  [[-0.95, -1.25], [1.25, -0.25], [0.15, 1.0], [-1.3, 0.35]].forEach(([ox, oy], i) => {
    const dot = live(el('circle', { cx: 0, cy: 0, r: r * 0.22, fill: BLACK }, place));
    const off = `translate(${ox * r}px, ${oy * r}px)`;
    go(dot, [{ opacity: 0, transform: `${off} scale(1)` }, { opacity: 1, transform: `${off} scale(1)`, offset: 0.08 },
             { opacity: 1, transform: 'translate(0px, 0px) scale(0.7)', offset: 0.5 + i * 0.02 }, { opacity: 0, transform: 'translate(0px, 0px) scale(0.4)', offset: 0.62 },
             { opacity: 0, transform: 'translate(0px, 0px) scale(0.4)' }], appearAt, D, 'both', 'ease-in');
  });
  eyes.forEach((e) => go(e.lid, [{ transform: 'scaleY(0.06)' }, { transform: 'scaleY(0.06)', offset: 0.7 }, { transform: 'scaleY(1)' }], appearAt, D + 160, 'backwards'));
}
// breathing while idle (its own group, so it never fights the other moves)
go(breathe, [{ transform: 'scale(1, 1)' }, { transform: 'scale(1.015, 0.975)' }, { transform: 'scale(1, 1)' }], (appearAt || 0) + 760, 1900, 'none').effect.updateTiming({ iterations: Infinity });

for (const a of actions) {
  const t = a.t;
  if (a.type === 'look') settle(a.dir || dir, t, a.dur || 280);
  if (a.type === 'blink') eyes.forEach((e) => go(e.lid, [{ transform: 'scaleY(1)' }, { transform: 'scaleY(0.06)', offset: 0.45 }, { transform: 'scaleY(1)' }], t, a.dur || 180));
  if (a.type === 'nod') go(hop, [{ transform: 'translateY(0px) scale(1, 1)' }, { transform: `translateY(${0.07 * r}px) scale(1.05, 0.93)`, offset: 0.25 },
                                 { transform: 'translateY(0px) scale(1, 1)', offset: 0.5 }, { transform: `translateY(${0.06 * r}px) scale(1.04, 0.95)`, offset: 0.75 },
                                 { transform: 'translateY(0px) scale(1, 1)' }], t, a.dur || 700);
  if (a.type === 'tilt') { const g = a.ang || 9; go(tilt, [{ transform: 'rotate(0deg)' }, { transform: `rotate(${g}deg)`, offset: 0.3 },
                                                             { transform: `rotate(${g * 0.85}deg)`, offset: 0.7 }, { transform: 'rotate(0deg)' }], t, a.dur || 1000); }
  if (a.type === 'wiggle') go(tilt, [{ transform: 'rotate(0deg)' }, { transform: 'rotate(-8deg)' }, { transform: 'rotate(7deg)' }, { transform: 'rotate(-5deg)' },
                                     { transform: 'rotate(3deg)' }, { transform: 'rotate(0deg)' }], t, a.dur || 820);
  if (a.type === 'hop' || a.type === 'happy') {
    const D = a.dur || 720, up = -(a.height || 0.34) * r;
    go(hop, [{ transform: 'translateY(0px) scale(1, 1)' }, { transform: 'translateY(0px) scale(1.13, 0.85)', offset: 0.18 },
             { transform: `translateY(${up}px) scale(0.92, 1.1)`, offset: 0.45 }, { transform: 'translateY(0px) scale(1.1, 0.9)', offset: 0.76 },
             { transform: 'translateY(0px) scale(1, 1)' }], t, D);
    go(shadow, [{ transform: 'scale(1)' }, { transform: 'scale(1.08)', offset: 0.18 }, { transform: 'scale(0.7)', offset: 0.45 },
                { transform: 'scale(1.08)', offset: 0.76 }, { transform: 'scale(1)' }], t, D);
    if (a.type === 'happy') {
      const H = a.hold || 1300;
      go(openEyes, [{ opacity: 1 }, { opacity: 0, offset: 0.06 }, { opacity: 0, offset: 0.94 }, { opacity: 1 }], t, H, 'none', 'linear');
      go(happyEyes, [{ opacity: 0 }, { opacity: 1, offset: 0.06 }, { opacity: 1, offset: 0.94 }, { opacity: 0 }], t, H, 'none', 'linear');
    }
  }
}
