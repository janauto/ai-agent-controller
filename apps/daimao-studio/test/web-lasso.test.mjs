// 圈选单测：几何纯函数（面积 / 外框 / 平滑 / 去抖 / 误触判定）+ Lasso 状态（用假 canvas，不依赖 DOM）。
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  Lasso, polygonArea, polygonBBox, chaikin, shouldSample, isValidShape, lassoSummary, clamp01, toImagePoint,
  isInsideRect, springScale, MIN_POINTS, MIN_AREA, MARK_COLOR,
} from '../public/js/lasso.js';

const circle = (cx, cy, r, n = 48) => Array.from({ length: n }, (_, i) => {
  const a = (i / n) * Math.PI * 2;
  return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
});

// ───────────────────────── 纯函数 ─────────────────────────

test('lasso：鞋带公式面积（方向无关）', () => {
  assert.equal(polygonArea([[0, 0], [1, 0], [1, 1], [0, 1]]), 1);
  assert.equal(polygonArea([[0, 1], [1, 1], [1, 0], [0, 0]]), 1);
  assert.equal(polygonArea([[0, 0], [0.5, 0], [0, 0.5]]), 0.125);
  assert.equal(polygonArea([[0, 0], [1, 1]]), 0);
  assert.equal(polygonArea([]), 0);
  const a = polygonArea(circle(0.5, 0.5, 0.2, 360));
  assert.ok(Math.abs(a - Math.PI * 0.04) < 0.001, '圆面积 ' + a);
});

test('lasso：外框与夹边', () => {
  assert.deepEqual(polygonBBox([[0.25, 0.375], [0.75, 0.125], [0.5, 0.875]]), { x: 0.25, y: 0.125, w: 0.5, h: 0.75 });
  assert.equal(polygonBBox([]), null);
  assert.equal(clamp01(-0.2), 0);
  assert.equal(clamp01(1.7), 1);
  assert.equal(clamp01(0.3), 0.3);
  assert.equal(clamp01(NaN), 0);
  const rect = { left: 100, top: 50, width: 400, height: 200 };
  assert.deepEqual(toImagePoint(300, 150, rect), [0.5, 0.5]);
  assert.deepEqual(toImagePoint(50, 0, rect), [-0.125, -0.25]);
  assert.equal(isInsideRect(100, 50, rect), true);
  assert.equal(isInsideRect(99, 50, rect), false);
  assert.equal(isInsideRect(300, 251, rect), false);
});

test('lasso：Chaikin 平滑——闭合每轮点数翻倍、开放保留端点、结果在原多边形外框内', () => {
  const sq = [[0, 0], [1, 0], [1, 1], [0, 1]];
  const s1 = chaikin(sq, { iterations: 1 });
  assert.equal(s1.length, 8);
  assert.deepEqual(s1[0], [0.75 * 0 + 0.25 * 1, 0]);
  assert.equal(chaikin(sq).length, 16);
  const open = chaikin([[0, 0], [1, 0], [1, 1]], { closed: false, iterations: 2 });
  assert.deepEqual(open[0], [0, 0]);
  assert.deepEqual(open.at(-1), [1, 1]);
  for (const [x, y] of chaikin(circle(0.5, 0.5, 0.3, 20))) assert.ok(x >= 0.2 && x <= 0.8 && y >= 0.2 && y <= 0.8);
  assert.deepEqual(chaikin([[0, 0], [1, 1]]), [[0, 0], [1, 1]], '点太少原样返回');
  // 平滑后面积略缩、但差不多
  const raw = polygonArea(sq);
  const smooth = polygonArea(chaikin(sq));
  assert.ok(smooth < raw && smooth > 0.6);
});

test('lasso：距离阈值去抖', () => {
  const rect = { left: 0, top: 0, width: 1000, height: 500 };
  assert.equal(shouldSample(null, [0.5, 0.5], rect), true);
  assert.equal(shouldSample([0.5, 0.5], [0.502, 0.5], rect), false, '2 像素');
  assert.equal(shouldSample([0.5, 0.5], [0.503, 0.5], rect), true, '3 像素');
  assert.equal(shouldSample([0.5, 0.5], [0.5, 0.505], rect), false, '竖向 2.5 像素');
  assert.equal(shouldSample([0.5, 0.5], [0.5, 0.51], rect, 6), false, '自定义阈值');
});

test('lasso：误触判定——点数 < 8 或面积 < 0.3%', () => {
  assert.equal(MIN_POINTS, 8);
  assert.equal(MIN_AREA, 0.003);
  assert.equal(isValidShape(circle(0.5, 0.5, 0.2, 7)), false);
  assert.equal(isValidShape(circle(0.5, 0.5, 0.2, 8)), true);
  assert.equal(isValidShape(circle(0.5, 0.5, 0.02, 30)), false, '面积约 0.13%');
  assert.equal(isValidShape(Array.from({ length: 20 }, (_, i) => [i / 20, 0.5])), false, '一条直线');
  assert.deepEqual(lassoSummary([[0.123456, 0.2], [0.6, 0.2], [0.6, 0.7]]), {
    bbox: { x: 0.1235, y: 0.2, w: 0.4765, h: 0.5 },
    area: 0.1191,
  });
  assert.equal(lassoSummary([]), null);
});

test('lasso：收圈弹性动画从 0.94 起、落回 1', () => {
  assert.ok(Math.abs(springScale(0) - 0.94) < 1e-9);
  assert.equal(springScale(1), 1);
  assert.equal(springScale(2), 1);
  for (let p = 0; p <= 1; p += 0.05) {
    const s = springScale(p);
    assert.ok(s > 0.93 && s < 1.02, `p=${p} s=${s}`);
  }
});

// ───────────────────────── Lasso 类（假 canvas） ─────────────────────────

// 记录所有调用和赋值的 2D 上下文
function recordingContext() {
  const log = [];
  // 带 filter 属性：模拟支持 ctx.filter 的 Chrome
  const ctx = new Proxy({ filter: 'none' }, {
    get(t, k) {
      if (k in t) return t[k];
      return (...args) => { log.push([k, ...args]); };
    },
    set(t, k, v) { log.push(['set', k, v]); t[k] = v; return true; },
  });
  return { ctx, log };
}

function fakeCanvas({ width = 400, height = 300, doc } = {}) {
  const { ctx, log } = recordingContext();
  const listeners = {};
  const canvas = {
    style: {},
    width: 0,
    height: 0,
    clientWidth: width,
    clientHeight: height,
    ownerDocument: doc || null,
    log,
    getContext: () => ctx,
    addEventListener(type, fn) { listeners[type] = fn; },
    removeEventListener(type) { delete listeners[type]; },
    getBoundingClientRect: () => ({ left: 0, top: 0, width, height }),
    captured: null,
    setPointerCapture(id) { this.captured = id; },
    releasePointerCapture() { this.captured = null; },
    fire(type, e) { listeners[type]?.({ button: 0, pointerId: 1, preventDefault() {}, ...e }); },
    toDataURL: (...args) => { log.push(['toDataURL', ...args]); return 'data:image/jpeg;base64,AAAA'; },
  };
  return canvas;
}

// 图片在 canvas 里占 (50,0)–(350,300)，即 300×300
const IMAGE_RECT = { left: 50, top: 0, width: 300, height: 300 };

function drawCircle(lasso, cx = 0.5, cy = 0.5, r = 0.2, n = 40) {
  const pts = circle(cx, cy, r, n);
  lasso.begin(...pts[0]);
  for (const p of pts.slice(1)) lasso.extend(...p);
  return lasso.end();
}

function setupLasso(opts) {
  const events = [];
  const canvas = fakeCanvas(opts);
  const lasso = new Lasso(canvas, {
    onChange: (v) => events.push(['change', v]),
    onBegin: () => events.push(['begin']),
    onEnd: (ok) => events.push(['end', ok]),
  });
  lasso.setImageRect(IMAGE_RECT);
  return { canvas, lasso, events };
}

test('Lasso：begin/extend/end 画一个圈 → 有效，回调 bbox/area', () => {
  const { lasso, events, canvas } = setupLasso();
  assert.equal(canvas.style.touchAction, 'none');
  assert.equal(canvas.style.cursor, 'crosshair');
  assert.equal(lasso.hasShape, false);
  assert.equal(lasso.bbox(), null);
  assert.equal(lasso.area(), 0);
  assert.equal(drawCircle(lasso), true);
  assert.equal(lasso.hasShape, true);
  assert.equal(lasso.drawing, false);
  const box = lasso.bbox();
  assert.ok(Math.abs(box.x - 0.3) < 0.01 && Math.abs(box.w - 0.4) < 0.01);
  assert.ok(Math.abs(lasso.area() - Math.PI * 0.04) < 0.005);
  assert.deepEqual(events.map((e) => e[0]), ['begin', 'change', 'end']);
  assert.deepEqual(events[1][1], lasso.toJSON());
  assert.equal(events[2][1], true);
  assert.equal(lasso.points.length, 40);
  assert.ok(lasso.points.every(([x, y]) => x >= 0 && x <= 1 && y >= 0 && y <= 1));
});

test('Lasso：越界的点夹到边上；太密的点去抖', () => {
  const { lasso } = setupLasso();
  lasso.begin(0.5, 0.5);
  lasso.extend(1.5, 0.5);
  lasso.extend(1.5, 1.8);
  lasso.extend(0.5005, 0.5); // 离上一个点很远，会收
  lasso.extend(0.501, 0.5);  // 离上一个点 0.15 像素，不收
  assert.deepEqual(lasso.points, [[0.5, 0.5], [1, 0.5], [1, 1], [0.5005, 0.5]]);
  assert.equal(lasso.end(), false);
});

test('Lasso：误触不会弄丢已经圈好的；clear / setEnabled(false) 清圈', () => {
  const { lasso, events, canvas } = setupLasso();
  drawCircle(lasso);
  const before = lasso.toJSON();
  events.length = 0;
  lasso.begin(0.1, 0.1);
  lasso.extend(0.15, 0.1); // 拖出 5%（超过 BEGIN_MIN_EXTENT 3%）才算真开始圈；更小的抖动见 fix-devices.test.mjs
  assert.equal(lasso.drawing, true);
  assert.equal(lasso.end(), false);
  assert.deepEqual(events, [['begin'], ['end', false]]);
  assert.deepEqual(lasso.toJSON(), before, '旧圈还在');
  // 画一个新的有效圈 → 替换
  drawCircle(lasso, 0.3, 0.3, 0.1);
  assert.notDeepEqual(lasso.toJSON(), before);
  events.length = 0;
  lasso.clear();
  assert.equal(lasso.hasShape, false);
  assert.deepEqual(events, [['change', null]]);
  drawCircle(lasso);
  events.length = 0;
  lasso.setEnabled(false);
  assert.equal(lasso.hasShape, false);
  assert.equal(canvas.style.pointerEvents, 'none');
  assert.deepEqual(events, [['change', null]]);
  lasso.begin(0.5, 0.5);
  assert.equal(lasso.drawing, false, '关掉后不响应');
  lasso.setEnabled(true);
  assert.equal(canvas.style.pointerEvents, 'auto');
});

test('Lasso：只是点一下（没移动）不算圈：不报 onBegin/onEnd，旧圈保留', () => {
  const { lasso, canvas, events } = setupLasso();
  canvas.fire('pointerdown', { clientX: 200, clientY: 150 });
  assert.equal(lasso.drawing, true);
  canvas.fire('pointerup', {});
  assert.equal(lasso.drawing, false);
  assert.deepEqual(events, []);
  drawCircle(lasso);
  events.length = 0;
  lasso.begin(0.5, 0.5);
  assert.equal(lasso.end(), false);
  assert.deepEqual(events, []);
  assert.equal(lasso.hasShape, true);
  lasso.begin(0.5, 0.5);
  lasso.clear();
  assert.deepEqual(events, [['change', null]], '没动过的笔画被清掉也不报 onEnd');
});

test('Lasso：鼠标拖动画圈——起点必须在图里、只认左键、用 pointer capture', () => {
  const { lasso, canvas, events } = setupLasso();
  canvas.fire('pointerdown', { clientX: 20, clientY: 150 }); // 图片左边的空白处
  assert.equal(lasso.drawing, false);
  canvas.fire('pointerdown', { clientX: 200, clientY: 150, button: 2 }); // 右键
  assert.equal(lasso.drawing, false);
  const pts = circle(200, 150, 80, 36);
  canvas.fire('pointerdown', { clientX: pts[0][0], clientY: pts[0][1] });
  assert.equal(canvas.captured, 1);
  assert.equal(lasso.drawing, true);
  for (const [x, y] of pts.slice(1)) canvas.fire('pointermove', { clientX: x, clientY: y });
  canvas.fire('pointermove', { clientX: 5, clientY: 5, pointerId: 2 }); // 别的指针不算
  canvas.fire('pointerup', { clientX: pts[0][0], clientY: pts[0][1] });
  assert.equal(lasso.drawing, false);
  assert.equal(lasso.hasShape, true);
  assert.equal(canvas.captured, null);
  assert.equal(events.at(-1)[1], true);
  const box = lasso.bbox();
  assert.ok(Math.abs(box.x - (120 - 50) / 300) < 0.01, '坐标换算到图片 0–1');
});

test('Lasso：followPointer——从当前指针位置开始、指针动就延伸；鼠标已在画时不另起一条', () => {
  const { lasso, canvas } = setupLasso();
  // 指针在图片外：先等着，进来再落笔
  lasso.onWindowPointerMove({ clientX: 10, clientY: 10 });
  assert.equal(lasso.followPointer(true), true);
  assert.equal(lasso.drawing, true);
  assert.equal(lasso.points.length, 0);
  const pts = circle(200, 150, 60, 30);
  for (const [x, y] of pts) lasso.onWindowPointerMove({ clientX: x, clientY: y });
  assert.equal(lasso.points.length, 30);
  assert.equal(lasso.followPointer(false), true);
  assert.equal(lasso.hasShape, true);
  assert.equal(lasso.followPointer(false), false, '没在跟随时关掉什么都不做');

  // 鼠标（手柄 L 也是鼠标左键）已经在画布上拖着画 → followPointer(true) 不另起
  canvas.fire('pointerdown', { clientX: 200, clientY: 150 });
  assert.equal(lasso.followPointer(true), false);
  assert.equal(lasso.mode, 'pointer');
  canvas.fire('pointerup', {});
  assert.equal(lasso.followPointer(false), false);
  assert.equal(lasso.drawing, false);

  // 指针已经在图里：立刻落第一笔
  lasso.onWindowPointerMove({ clientX: 100, clientY: 100 });
  lasso.followPointer(true);
  assert.equal(lasso.stroke.length, 1);
  lasso.clear();
  assert.equal(lasso.drawing, false);
});

test('Lasso：markedImage 在原尺寸上画 #ff2828、线宽 = 图宽 0.8%，导出 JPEG 0.92', () => {
  const made = [];
  const doc = { createElement: () => { const c = fakeCanvas(); made.push(c); return c; } };
  const { lasso } = setupLasso({ doc });
  drawCircle(lasso);
  const img = { naturalWidth: 1024, naturalHeight: 768 };
  const url = lasso.markedImage(img);
  assert.match(url, /^data:image\/jpeg/);
  const out = made[0];
  assert.equal(out.width, 1024);
  assert.equal(out.height, 768);
  const sets = Object.fromEntries(out.log.filter((x) => x[0] === 'set').map((x) => [x[1], x[2]]));
  assert.equal(sets.strokeStyle, MARK_COLOR);
  assert.equal(sets.lineWidth, 1024 * 0.008);
  assert.ok(out.log.some((x) => x[0] === 'drawImage' && x[1] === img && x[4] === 1024 && x[5] === 768));
  assert.ok(out.log.some((x) => x[0] === 'closePath'));
  assert.deepEqual(out.log.find((x) => x[0] === 'toDataURL'), ['toDataURL', 'image/jpeg', 0.92]);
  assert.throws(() => lasso.markedImage({ naturalWidth: 0 }), /没加载好/);
});

test('Lasso：maskCanvas 外扩 + 羽化（有 ctx.filter 时用 blur）', () => {
  const made = [];
  const doc = { createElement: () => { const c = fakeCanvas(); made.push(c); return c; } };
  const { lasso } = setupLasso({ doc });
  const empty = lasso.maskCanvas(100, 80);
  assert.equal(empty.width, 100);
  assert.equal(empty.log.length, 0, '没有圈时是全透明的空画布');
  drawCircle(lasso);
  made.length = 0;
  lasso.maskCanvas(1000, 800, { dilate: 12, feather: 16 });
  const [out, solid] = made;
  const solidSets = solid.log.filter((x) => x[0] === 'set');
  assert.ok(solidSets.some((x) => x[1] === 'lineWidth' && x[2] === 24), '外扩 12 像素 = 描边宽 24');
  assert.ok(solid.log.some((x) => x[0] === 'fill'));
  assert.ok(out.log.some((x) => x[0] === 'set' && x[1] === 'filter' && x[2] === 'blur(8px)'));
  assert.ok(out.log.some((x) => x[0] === 'drawImage' && x[1] === solid));
});
