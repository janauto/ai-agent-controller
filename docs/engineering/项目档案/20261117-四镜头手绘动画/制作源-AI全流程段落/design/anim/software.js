// Software page demo, drawn with rough.js over the still picture (same box as the picture, so picture pixels = layer px).
// Story, timed to the words: a marionette on strings -> code typed on the laptop -> a cable to the controller
// (flashing) -> an orange heart travels into it -> strings are pulled away, the controller opens its eyes ->
// turn it and the cursor follows, press and the screen clicks, hold and speak and sound reaches the computer.
const ink = '#22262B', orange = '#F08A24', paper = '#FBFAF6';
const rc = rough.svg(svg);
const o = (x) => Object.assign({ stroke: ink, strokeWidth: 4.4, roughness: 1.1, bowing: 1.1, seed: 7 }, x || {});
const put = (node, parent) => { (parent || svg).appendChild(node); return node; };
const grp = (parent) => add('g', {}, parent);
const drawOn = (node, at, ms) => node.querySelectorAll('path').forEach((pth) => {
  const L = pth.getTotalLength(); pth.style.strokeDasharray = `${L}`;
  pth.animate([{ strokeDashoffset: L }, { strokeDashoffset: 0 }], { delay: at, duration: ms, fill: 'both', easing: 'ease-out' });
});
const appear = (node, at, ms) => node.animate([{ opacity: 0 }, { opacity: 1 }], { delay: at, duration: ms || 260, fill: 'both' });
const vanish = (node, at, ms) => node.animate([{ opacity: 1 }, { opacity: 0 }], { delay: at, duration: ms || 320, fill: 'forwards' });
const pop = (node, at, ms) => { node.style.transformBox = 'fill-box'; node.style.transformOrigin = 'center';
  node.animate([{ transform: 'scale(0)', opacity: 0 }, { transform: 'scale(1.15)', opacity: 1, offset: 0.7 }, { transform: 'scale(1)', opacity: 1 }],
               { delay: at, duration: ms || 420, fill: 'both', easing: 'ease-out' }); };
const bez = (a, c, b, n) => Array.from({ length: n }, (_, i) => { const t = i / (n - 1);
  return [(1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1]]; });
const along = (node, pts, at, ms) => node.animate(pts.map(([x, y]) => ({ transform: `translate(${x}px, ${y}px)` })),
                                                  { delay: at, duration: ms, fill: 'both', easing: 'ease-in-out' });

const [lx0, ly0, lx1, ly1] = p.laptop, [hlx, hly] = p.head_left, [hrx, hry] = p.head_right, [tgx, tgy] = p.trigger;
const [btx, bty] = p.bottom, [fx, fy] = p.face;

// 1) the marionette: a tilted cross bar, three uneven strings, a stick arm from the top edge holding the bar
const strings = grp();
const c = [(hlx + hrx) / 2 + 20, 70], t = 10 * Math.PI / 180, u = [Math.cos(t), Math.sin(t)], n = [-Math.sin(t), Math.cos(t)];
const P = (k, m) => [c[0] + u[0] * k + n[0] * m, c[1] + u[1] * k + n[1] * m];
put(rc.line(...P(-70, 0), ...P(70, 0), o({ strokeWidth: 6 })), strings);
put(rc.line(...P(0, -40), ...P(0, 40), o({ strokeWidth: 6 })), strings);
[[P(-66, 0), [hlx, hly]], [P(0, 38), [hrx, hry]], [P(66, 0), [tgx, tgy]]].forEach(([a, b]) => put(rc.line(...a, ...b, o({ strokeWidth: 2.6, roughness: 0.6 })), strings));
put(rc.linearPath([[c[0] + 150, -10], [c[0] + 60, c[1] - 30], [c[0] + 16, c[1] - 10]], o({ strokeWidth: 5 })), strings);
put(rc.circle(c[0] + 16, c[1] - 10, 30, o({ fill: ink, fillStyle: 'solid', strokeWidth: 4 })), strings);
appear(strings, 0, 200);

// 2) code typed on the laptop screen, one line at a time
const code = grp();
['on 转动(): 移动光标()', 'on 按下(): 点击()', 'on 按住(): 收声音()'].forEach((line, i) => {
  const w = word(line, lx0 + 32, ly0 + 58 + i * 52, 30, ink, code, 'start');
  appear(w, p.t_code + i * 330, 200);
});
const caret = put(rc.line(lx0 + 30, ly0 + 200, lx0 + 52, ly0 + 200, o({ strokeWidth: 4 })), code);
caret.animate([{ opacity: 0 }, { opacity: 1 }, { opacity: 0 }, { opacity: 1 }], { delay: p.t_code, duration: 1200, fill: 'both' });

// 3) a cable from the laptop to the controller's USB port, a spark runs down it (the firmware goes in)
const start = [lx0 - 50, ly1 + 40], ctrl = [430, 990], end = [btx + 8, bty + 4];
const cablePts = bez(start, ctrl, end, 28);
const cable = put(rc.curve(cablePts, o({ strokeWidth: 4.2 })));
drawOn(cable, p.t_cable, 650);
const spark = put(rc.circle(0, 0, 18, o({ fill: orange, fillStyle: 'solid', stroke: orange })));
spark.style.opacity = 0;
along(spark, cablePts, p.t_cable + 650, 650);
spark.animate([{ opacity: 1 }, { opacity: 1 }], { delay: p.t_cable + 650, duration: 650, fill: 'none' });

// 4) the soul: an orange heart pops at the laptop, travels the cable into the controller
const heart = grp();
const hp = 'M0,-6 C-6,-22 -30,-18 -30,0 C-30,16 -10,26 0,38 C10,26 30,16 30,0 C30,-18 6,-22 0,-6 Z';
put(rc.path(hp, o({ fill: orange, fillStyle: 'solid', strokeWidth: 4 })), heart);
heart.animate([{ opacity: 0 }, { opacity: 1 }], { delay: p.t_soul, duration: 150, fill: 'both' });
along(heart, [start, ...cablePts.slice(1), [fx, fy]], p.t_soul, 900);
heart.animate([{ opacity: 1 }, { opacity: 0 }], { delay: p.t_soul + 900, duration: 250, fill: 'forwards' });

// 5) strings pulled away, the controller opens its eyes and smiles
strings.animate([{ transform: 'translate(0px, 0px)', opacity: 1 }, { transform: 'translate(0px, -260px)', opacity: 0 }],
                { delay: p.t_alive, duration: 700, fill: 'forwards', easing: 'ease-in' });
const eyes = grp();
put(rc.circle(fx - 26, fy, 16, o({ fill: ink, fillStyle: 'solid', strokeWidth: 3 })), eyes);
put(rc.circle(fx + 26, fy, 16, o({ fill: ink, fillStyle: 'solid', strokeWidth: 3 })), eyes);
put(rc.arc(fx, fy + 18, 36, 22, 0.2, Math.PI - 0.2, false, o({ strokeWidth: 3.6 })), eyes);
pop(eyes, p.t_alive + 200, 420);
vanish(code, p.t_alive, 300);

// 6) turn it -> the cursor follows; press -> a click ripple; hold and speak -> sound reaches the computer
const turn = grp();                                   // a turning arrow beside the controller's head, outside it
const tcx = hrx + 70, tcy = hry + 70, tr = 62;
put(rc.arc(tcx, tcy, tr * 2, tr * 2, -2.4, 0.9, false, o({ strokeWidth: 4.4 })), turn);
const ex = tcx + tr * Math.cos(0.9), ey = tcy + tr * Math.sin(0.9);
put(rc.linearPath([[ex + 4, ey - 26], [ex, ey], [ex - 25, ey - 4]], o({ strokeWidth: 4.4 })), turn);
drawOn(turn, p.t_rot, 500);
const cursor = grp();
put(rc.polygon([[0, 0], [0, 54], [14, 42], [25, 64], [35, 59], [24, 37], [42, 36]], o({ fill: paper, fillStyle: 'solid', strokeWidth: 3.6 })), cursor);
const path = bez([lx0 + 60, ly0 + 60], [lx0 + 260, ly0 + 10], [lx0 + 240, ly0 + 140], 14);
appear(cursor, p.t_rot, 150); along(cursor, path, p.t_rot, 1000);
const [cx2, cy2] = path[path.length - 1];
[0, 260].forEach((d) => { const ring = put(rc.circle(cx2, cy2, 30, o({ stroke: orange, strokeWidth: 4 })));
  ring.style.transformBox = 'fill-box'; ring.style.transformOrigin = 'center'; ring.style.opacity = 0;
  ring.animate([{ transform: 'scale(0.4)', opacity: 1 }, { transform: 'scale(2.2)', opacity: 0 }], { delay: p.t_click + d, duration: 520, fill: 'none' }); });
const voice = grp();
[0, 1, 2].forEach((k) => { const r = 40 + 26 * k;
  const arcNode = put(rc.arc(hlx - 6, hly + 30, r, r, Math.PI * 0.8, Math.PI * 1.25, false, o({ strokeWidth: 3.8 })), voice);
  arcNode.animate([{ opacity: 0 }, { opacity: 1 }, { opacity: 0.25 }], { delay: p.t_voice + k * 160, duration: 700, iterations: 2, fill: 'both' }); });
const bars = grp();
[0, 1, 2, 3, 4, 5, 6].forEach((k) => { const h = [26, 48, 70, 40, 62, 30, 50][k];
  const bar = put(rc.rectangle(lx0 + 110 + k * 26, ly1 - 40 - h, 14, h, o({ fill: ink, fillStyle: 'solid', strokeWidth: 2.4 })), bars);
  bar.style.transformBox = 'fill-box'; bar.style.transformOrigin = 'bottom';
  bar.animate([{ transform: 'scaleY(0.2)' }, { transform: 'scaleY(1)' }, { transform: 'scaleY(0.4)' }, { transform: 'scaleY(1)' }],
              { delay: p.t_voice + k * 60, duration: 900, fill: 'both' }); });
appear(bars, p.t_voice, 120);
