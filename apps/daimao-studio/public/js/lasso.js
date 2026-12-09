// 画布圈选（脚本镜 48–54）：一个 Lasso 实例绑定画布图片上方的那块 <canvas>。
// 坐标一律存成「相对图片」的 0–1；只允许落在图片显示区域里，越界的点夹到边上。
// 显示：金色描边 + 流动虚线 + 10% 金色填充 + 外发光；收圈时一次弹性动画。
// 发给改图接口时用 markedImage() 在原图上画一圈 #ff2828 红线（模型按红圈改）。
// 纯几何函数单独导出，Node 下可测；浏览器相关的东西只在类里用。

export const MIN_POINTS = 8;          // 点数不够 = 误触
export const MIN_AREA = 0.003;        // 面积不到画面 0.3% = 误触
export const SAMPLE_DISTANCE_PX = 3;  // 指针移动不到 3 像素不记点（去抖）
// 笔画的外框（长边，占图片宽 / 高的比例）到 3% 才算「开始圈」。手柄 L 短按也是一次鼠标点击，
// 陀螺仪光标按键瞬间会抖几到十几个像素，不能当成一次「圈太小」的失败圈。
// 取 3%：能过 MIN_AREA（0.3%）的圈外框长边至少 √0.003 ≈ 5.5%，所以不会吞掉任何有效圈；
// 显示 600–900 px 的图上约 18–27 px，盖得住按键抖动。
export const BEGIN_MIN_EXTENT = 0.03;
export const MAX_POINTS = 4000;
export const MARK_COLOR = '#ff2828';
export const MARK_WIDTH_RATIO = 0.008; // 红线宽 = 图宽 0.8%
const CLOSE_ANIM_MS = 650;
const FLOW_FRAME_MS = 33;             // 只剩虚线在流动时按 30 帧画，省电
const GOLD = '#f2b33d';
const GOLD2 = '#ffd27a';

// ───────────────────────── 纯函数（Node 下可测） ─────────────────────────

export const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : Number.isFinite(v) ? v : 0);

// canvas 坐标（CSS 像素）→ 相对图片 0–1（不夹边）
export function toImagePoint(x, y, rect) {
  return [(x - rect.left) / rect.width, (y - rect.top) / rect.height];
}

export function isInsideRect(x, y, rect) {
  return !!rect && x >= rect.left && x <= rect.left + rect.width && y >= rect.top && y <= rect.top + rect.height;
}

// 两点（0–1）在屏幕上的像素距离；rect 缺省时按 1000 像素宽高估
export function pixelDistance(a, b, rect) {
  const w = rect?.width || 1000;
  const h = rect?.height || 1000;
  return Math.hypot((a[0] - b[0]) * w, (a[1] - b[1]) * h);
}

// 距离阈值去抖：新点离上一个点够远才收
export function shouldSample(prev, next, rect, minDistancePx = SAMPLE_DISTANCE_PX) {
  if (!prev) return true;
  return pixelDistance(prev, next, rect) >= minDistancePx;
}

// 鞋带公式：多边形面积（0–1 坐标下就是占画面的比例）
export function polygonArea(points) {
  const n = points?.length || 0;
  if (n < 3) return 0;
  let sum = 0;
  for (let i = 0; i < n; i += 1) {
    const [x1, y1] = points[i];
    const [x2, y2] = points[(i + 1) % n];
    sum += x1 * y2 - x2 * y1;
  }
  return Math.abs(sum) / 2;
}

export function polygonBBox(points) {
  if (!points?.length) return null;
  let minX = Infinity; let minY = Infinity; let maxX = -Infinity; let maxY = -Infinity;
  for (const [x, y] of points) {
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  }
  return { x: minX, y: minY, w: maxX - minX, h: maxY - minY };
}

// Chaikin 切角平滑：每条边换成 1/4、3/4 处两个点。closed=false 时保留首尾端点。
export function chaikin(points, { iterations = 2, closed = true } = {}) {
  let pts = (points || []).map((p) => [p[0], p[1]]);
  if (pts.length < 3) return pts;
  for (let k = 0; k < iterations; k += 1) {
    const out = [];
    const n = pts.length;
    const edges = closed ? n : n - 1;
    if (!closed) out.push(pts[0]);
    for (let i = 0; i < edges; i += 1) {
      const a = pts[i];
      const b = pts[(i + 1) % n];
      out.push([a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25]);
      out.push([a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75]);
    }
    if (!closed) out.push(pts[n - 1]);
    pts = out;
  }
  return pts;
}

export function isValidShape(points, { minPoints = MIN_POINTS, minArea = MIN_AREA } = {}) {
  return (points?.length || 0) >= minPoints && polygonArea(points) >= minArea;
}

const round4 = (v) => Math.round(v * 10000) / 10000;

// 发给接口的圈选摘要：{bbox, area}，四位小数
export function lassoSummary(points) {
  const box = polygonBBox(points);
  if (!box) return null;
  return {
    bbox: { x: round4(box.x), y: round4(box.y), w: round4(box.w), h: round4(box.h) },
    area: round4(polygonArea(points)),
  };
}

// 收圈弹性：从 0.94 弹到略大于 1 再落回 1（p: 0..1）
export function springScale(p) {
  if (p >= 1) return 1;
  const q = Math.max(0, p);
  return 1 - 0.06 * Math.exp(-5 * q) * Math.cos(3 * Math.PI * q);
}

// ───────────────────────── 画布绘制小工具 ─────────────────────────

function tracePath(ctx, pts, closed) {
  ctx.beginPath();
  pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  if (closed) ctx.closePath();
}

function sizeOf(img) {
  return {
    width: img?.naturalWidth || img?.videoWidth || img?.width || 0,
    height: img?.naturalHeight || img?.videoHeight || img?.height || 0,
  };
}

// 用蒙版把 patch 贴到 base 上（只换蒙版内），返回新 canvas，尺寸跟 base 一样。严格圈选用。
export function compositeWithMask(base, patch, mask, createCanvas) {
  const { width, height } = sizeOf(base);
  const out = createCanvas(width, height);
  const octx = out.getContext('2d');
  octx.drawImage(base, 0, 0, width, height);
  const tmp = createCanvas(width, height);
  const tctx = tmp.getContext('2d');
  tctx.drawImage(patch, 0, 0, width, height);
  tctx.globalCompositeOperation = 'destination-in';
  tctx.drawImage(mask, 0, 0, width, height);
  octx.drawImage(tmp, 0, 0);
  return out;
}

// ───────────────────────── Lasso ─────────────────────────

export class Lasso {
  constructor(canvas, { onChange, onBegin, onEnd } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.onChange = onChange;
    this.onBegin = onBegin;
    this.onEnd = onEnd;
    this.rect = null;        // 图片在 canvas 里的显示区域（CSS 像素，相对 canvas 左上角）
    this.enabled = true;
    this.shape = null;       // 闭合好的圈：[[nx, ny], ...]
    this.stroke = null;      // 正在画的笔画
    this.begun = false;      // 这一笔是否已经报过 onBegin
    this.mode = null;        // 'pointer'（鼠标在画布上拖）| 'follow'（按住圈选键跟着指针走）| 'api' | null
    this.pointerId = null;
    this.lastPointer = null; // 指针最近一次在 canvas 坐标里的位置（不管有没有在画）
    this.closeAt = -Infinity;
    this.raf = 0;
    this.lastFrame = 0;
    this.view = canvas.ownerDocument?.defaultView || (typeof window !== 'undefined' ? window : null);
    this.reducedMotion = !!this.view?.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;

    this.handlers = {
      down: (e) => this.onPointerDown(e),
      move: (e) => this.onPointerMove(e),
      up: (e) => this.onPointerUp(e),
      lost: (e) => this.onPointerUp(e),
      track: (e) => this.onWindowPointerMove(e),
    };
    canvas.addEventListener('pointerdown', this.handlers.down);
    canvas.addEventListener('pointermove', this.handlers.move);
    canvas.addEventListener('pointerup', this.handlers.up);
    canvas.addEventListener('pointercancel', this.handlers.up);
    canvas.addEventListener('lostpointercapture', this.handlers.lost);
    this.view?.addEventListener?.('pointermove', this.handlers.track, { passive: true });
    if (canvas.style) {
      canvas.style.touchAction = 'none';
      canvas.style.pointerEvents = 'auto';
    }
    if (typeof ResizeObserver !== 'undefined') {
      this.resizeObserver = new ResizeObserver(() => this.redraw());
      this.resizeObserver.observe(canvas);
    }
    this.updateCursor();
  }

  // ── 状态 ──
  get drawing() { return this.mode !== null; }
  get hasShape() { return !!this.shape; }
  get points() { return (this.shape || this.stroke || []).map((p) => [p[0], p[1]]); }

  bbox() {
    return this.shape ? lassoSummary(this.shape).bbox : null;
  }

  area() {
    return this.shape ? lassoSummary(this.shape).area : 0;
  }

  // 额外：直接拿到 {bbox, area}，没有圈时是 null（就是 /api/translate、/api/edit 要的 lasso 字段）
  toJSON() {
    return this.shape ? lassoSummary(this.shape) : null;
  }

  setImageRect(rect) {
    if (rect && rect.width > 0 && rect.height > 0) {
      this.rect = { left: +rect.left || 0, top: +rect.top || 0, width: +rect.width, height: +rect.height };
    } else {
      this.rect = null;
    }
    this.updateCursor();
    this.redraw();
  }

  setEnabled(on) {
    this.enabled = !!on;
    if (this.canvas.style) this.canvas.style.pointerEvents = this.enabled ? 'auto' : 'none';
    if (!this.enabled) this.clear();
    this.updateCursor();
  }

  updateCursor() {
    if (this.canvas.style) this.canvas.style.cursor = this.enabled && this.rect ? 'crosshair' : '';
  }

  // ── 画圈（0–1 坐标） ──
  begin(nx, ny) {
    if (!this.enabled) return;
    this.startStroke(this.mode || 'api', [clamp01(nx), clamp01(ny)]);
  }

  extend(nx, ny) {
    if (!this.stroke) return;
    const p = [clamp01(nx), clamp01(ny)];
    const prev = this.stroke[this.stroke.length - 1];
    if (this.stroke.length >= MAX_POINTS || !shouldSample(prev, p, this.rect)) return;
    this.stroke.push(p);
    // 真拖出一段看得见的路径才算开始圈（点一下、按键时光标抖一下都不算：手柄 L 短按本身也是一次鼠标点击）
    if (!this.begun && this.strokeExtent() >= BEGIN_MIN_EXTENT) { this.begun = true; this.onBegin?.(); }
    this.schedule();
  }

  // 正在画的笔画外框长边（0–1）
  strokeExtent() {
    const box = polygonBBox(this.stroke);
    return box ? Math.max(box.w, box.h) : 0;
  }

  end() {
    if (!this.stroke) {
      this.releasePointer();
      this.mode = null;
      this.begun = false;
      return false;
    }
    const pts = this.stroke;
    const begun = this.begun;
    this.stroke = null;
    this.begun = false;
    this.releasePointer();
    this.mode = null;
    if (!begun) { this.schedule(); return false; } // 只是点了一下 / 按键时光标抖了一下：不报 onEnd，旧圈原样保留
    const valid = isValidShape(pts);
    if (valid) {
      // 新圈有效才替换旧圈；误触（点一下）不会把已经圈好的弄丢
      this.shape = pts;
      this.closeAt = this.now();
      this.onChange?.(this.toJSON());
    }
    this.onEnd?.(valid);
    this.schedule();
    return valid;
  }

  // on：从当前指针位置开始画，指针移动就延伸（给「按住圈选键」/ 手柄 L 长按用）；off：收圈。
  // 鼠标已经在画布上拖着画（手柄 L 本身也是鼠标左键）时 on 什么都不做，保证同一时间只有一条路径在画。
  followPointer(on) {
    if (on) {
      if (!this.enabled || this.mode) return false;
      this.mode = 'follow';
      this.stroke = null;
      const p = this.lastPointer;
      if (p && this.rect && isInsideRect(p.x, p.y, this.rect)) {
        this.startStroke('follow', toImagePoint(p.x, p.y, this.rect).map(clamp01));
      }
      this.schedule();
      return true;
    }
    if (this.mode !== 'follow') return false;
    return this.end();
  }

  clear() {
    const wasDrawing = !!this.stroke && this.begun;
    const hadShape = !!this.shape;
    this.begun = false;
    this.stroke = null;
    this.shape = null;
    this.releasePointer();
    this.mode = null;
    if (wasDrawing) this.onEnd?.(false);
    if (hadShape) this.onChange?.(null);
    this.schedule();
  }

  startStroke(mode, point) {
    this.mode = mode;
    this.stroke = [point];
    this.begun = false; // onBegin 等第一笔真正移动时再报
    this.schedule();
  }

  releasePointer() {
    if (this.pointerId !== null) {
      try { this.canvas.releasePointerCapture?.(this.pointerId); } catch { /* 已经释放了 */ }
      this.pointerId = null;
    }
  }

  // ── 指针 ──
  canvasPoint(e) {
    const r = this.canvas.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }

  onPointerDown(e) {
    if (!this.enabled || !this.rect || this.mode) return;
    if (e.button !== 0) return;
    const p = this.canvasPoint(e);
    this.lastPointer = p;
    if (!isInsideRect(p.x, p.y, this.rect)) return; // 起点必须在图片上
    e.preventDefault?.();
    try { this.canvas.setPointerCapture?.(e.pointerId); } catch { /* 有的指针不能捕获 */ }
    this.pointerId = e.pointerId;
    this.startStroke('pointer', toImagePoint(p.x, p.y, this.rect).map(clamp01));
  }

  onPointerMove(e) {
    if (this.mode !== 'pointer' || e.pointerId !== this.pointerId || !this.rect) return;
    // 合并事件里藏着更细的轨迹，取出来画得更顺
    const events = typeof e.getCoalescedEvents === 'function' ? e.getCoalescedEvents() : [];
    for (const ev of events.length ? events : [e]) {
      const p = this.canvasPoint(ev);
      const [nx, ny] = toImagePoint(p.x, p.y, this.rect);
      this.extend(nx, ny);
    }
  }

  onPointerUp(e) {
    if (this.mode !== 'pointer' || e.pointerId !== this.pointerId) return;
    this.end();
  }

  onWindowPointerMove(e) {
    if (!this.enabled) return;
    const p = this.canvasPoint(e);
    this.lastPointer = p;
    if (this.mode !== 'follow' || !this.rect) return;
    if (!this.stroke) {
      // 指针还没进到图片里：等它进来再落第一笔
      if (isInsideRect(p.x, p.y, this.rect)) this.startStroke('follow', toImagePoint(p.x, p.y, this.rect).map(clamp01));
      return;
    }
    const [nx, ny] = toImagePoint(p.x, p.y, this.rect);
    this.extend(nx, ny);
  }

  // ── 导出 ──
  makeCanvas(width, height) {
    const doc = this.canvas.ownerDocument || globalThis.document;
    const c = doc.createElement('canvas');
    c.width = width;
    c.height = height;
    return c;
  }

  smoothPathOn(width, height) {
    return chaikin(this.shape || [], { closed: true }).map(([x, y]) => [x * width, y * height]);
  }

  // 原尺寸原图 + 红色闭合线（线宽 = 图宽 0.8%）→ JPEG dataURL。没有圈时就是原图。
  markedImage(img, { quality = 0.92 } = {}) {
    const { width, height } = sizeOf(img);
    if (!width || !height) throw new Error('图片还没加载好，没法画圈选标记');
    const out = this.makeCanvas(width, height);
    const ctx = out.getContext('2d');
    ctx.fillStyle = '#ffffff'; // 透明 PNG 转 JPEG 会变黑，先铺白底
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(img, 0, 0, width, height);
    if (this.shape) {
      ctx.strokeStyle = MARK_COLOR;
      ctx.lineWidth = Math.max(2, width * MARK_WIDTH_RATIO);
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      tracePath(ctx, this.smoothPathOn(width, height), true);
      ctx.stroke();
    }
    return out.toDataURL('image/jpeg', quality);
  }

  // 蒙版：圈内不透明白、圈外全透明、边缘先外扩 dilate 像素再羽化 feather 像素。
  // 可以直接拿去 destination-in 合成（见 compositeInside）。
  maskCanvas(width, height, { dilate = 12, feather = 16 } = {}) {
    const out = this.makeCanvas(width, height);
    if (!this.shape) return out;
    const pts = this.smoothPathOn(width, height);
    const solid = this.makeCanvas(width, height);
    const sctx = solid.getContext('2d');
    sctx.fillStyle = '#ffffff';
    sctx.strokeStyle = '#ffffff';
    sctx.lineJoin = 'round';
    sctx.lineCap = 'round';
    tracePath(sctx, pts, true);
    sctx.fill();
    if (dilate > 0) {
      sctx.lineWidth = dilate * 2;
      sctx.stroke();
    }
    const octx = out.getContext('2d');
    if (feather <= 0) {
      octx.drawImage(solid, 0, 0);
      return out;
    }
    if ('filter' in octx) {
      octx.filter = `blur(${feather / 2}px)`;
      octx.drawImage(solid, 0, 0);
      octx.filter = 'none';
      return out;
    }
    // 不支持 ctx.filter 的浏览器：一圈圈往外描、透明度叠加，近似羽化
    const steps = 8;
    octx.globalCompositeOperation = 'lighter';
    octx.lineJoin = 'round';
    for (let k = steps; k >= 1; k -= 1) {
      octx.strokeStyle = `rgba(255,255,255,${1 / steps})`;
      octx.lineWidth = 2 * (Math.max(0, dilate) + (feather * k) / steps);
      tracePath(octx, pts, true);
      octx.stroke();
    }
    octx.globalCompositeOperation = 'source-over';
    octx.drawImage(solid, 0, 0);
    return out;
  }

  // 额外：严格圈选用。把 newImg 按蒙版贴回 baseImg（只换圈内），返回 dataURL（默认 PNG）
  compositeInside(baseImg, newImg, { dilate = 12, feather = 16, type = 'image/png', quality = 0.92 } = {}) {
    const { width, height } = sizeOf(baseImg);
    const mask = this.maskCanvas(width, height, { dilate, feather });
    return compositeWithMask(baseImg, newImg, mask, (w, h) => this.makeCanvas(w, h)).toDataURL(type, quality);
  }

  // ── 显示 ──
  now() {
    return this.view?.performance?.now?.() ?? globalThis.performance?.now?.() ?? Date.now();
  }

  redraw() {
    this.render(this.now());
    this.schedule();
  }

  schedule() {
    const raf = this.view?.requestAnimationFrame;
    if (!raf) { this.render(this.now()); return; } // 没有动画帧（比如 Node 测试）就只画一次
    if (this.raf) return;
    this.raf = raf.call(this.view, (t) => this.frame(t));
  }

  frame(t) {
    this.raf = 0;
    const closing = t - this.closeAt < CLOSE_ANIM_MS;
    const busy = closing || this.drawing;
    const flowing = !!this.shape && this.enabled && !!this.rect && !this.reducedMotion;
    if (!busy && flowing && t - this.lastFrame < FLOW_FRAME_MS) {
      this.schedule();
      return;
    }
    this.lastFrame = t;
    this.render(t);
    if (busy || flowing) this.schedule(); // 没有圈、没在画、也没在弹：停帧
  }

  syncSize() {
    const c = this.canvas;
    const dpr = this.view?.devicePixelRatio || 1;
    const cssW = c.clientWidth || 0;
    const cssH = c.clientHeight || 0;
    const w = Math.max(1, Math.round(cssW * dpr));
    const h = Math.max(1, Math.round(cssH * dpr));
    if (c.width !== w) c.width = w;
    if (c.height !== h) c.height = h;
    return { dpr, cssW, cssH };
  }

  toCss(points, closed) {
    const r = this.rect;
    return chaikin(points, { closed }).map(([x, y]) => [r.left + x * r.width, r.top + y * r.height]);
  }

  render(t) {
    const ctx = this.ctx;
    if (!ctx) return;
    const { dpr, cssW, cssH } = this.syncSize();
    ctx.setTransform?.(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect?.(0, 0, cssW, cssH);
    if (!this.rect || !this.enabled) return;
    // 真开始圈了才把旧圈换成正在画的笔画；点一下时的小抖动不让旧圈闪一下
    const strokeShown = this.stroke && this.begun && this.stroke.length >= 3;
    if (this.shape && !strokeShown) this.drawShape(this.shape, t);
    if (this.stroke) this.drawStroke(this.stroke);
  }

  drawShape(points, t) {
    const ctx = this.ctx;
    const pts = this.toCss(points, true);
    const p = (t - this.closeAt) / CLOSE_ANIM_MS;
    const s = springScale(p);
    const burst = p < 1 ? (1 - p) * 18 : 0;
    ctx.save();
    if (s !== 1) {
      const box = polygonBBox(pts);
      const cx = box.x + box.w / 2;
      const cy = box.y + box.h / 2;
      ctx.translate(cx, cy);
      ctx.scale(s, s);
      ctx.translate(-cx, -cy);
    }
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    tracePath(ctx, pts, true);
    ctx.fillStyle = 'rgba(242,179,61,0.10)';
    ctx.fill();
    // 外发光 + 底线
    ctx.shadowColor = 'rgba(242,179,61,0.75)';
    ctx.shadowBlur = 16 + burst;
    ctx.strokeStyle = 'rgba(242,179,61,0.9)';
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.shadowBlur = 0;
    // 流动虚线
    ctx.setLineDash?.([10, 8]);
    ctx.lineDashOffset = this.reducedMotion ? 0 : -(t / 1000) * 36;
    ctx.strokeStyle = GOLD2;
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.setLineDash?.([]);
    ctx.restore();
  }

  drawStroke(points) {
    const ctx = this.ctx;
    const pts = this.toCss(points, false);
    if (!pts.length) return;
    ctx.save();
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    if (pts.length >= 2) {
      // 提示会自动闭合：尾巴到起点的淡虚线
      const head = pts[pts.length - 1];
      ctx.setLineDash?.([4, 6]);
      ctx.strokeStyle = 'rgba(255,210,122,0.35)';
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(head[0], head[1]);
      ctx.lineTo(pts[0][0], pts[0][1]);
      ctx.stroke();
      ctx.setLineDash?.([]);
      tracePath(ctx, pts, false);
      ctx.shadowColor = 'rgba(242,179,61,0.8)';
      ctx.shadowBlur = 14;
      ctx.strokeStyle = GOLD2;
      ctx.lineWidth = 2.6;
      ctx.stroke();
    }
    // 笔头的小金点
    const [hx, hy] = pts[pts.length - 1];
    ctx.shadowBlur = 10;
    ctx.fillStyle = GOLD;
    ctx.beginPath();
    ctx.arc(hx, hy, 4, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  // 额外：拆掉监听（热重载 / 卸载时用）
  destroy() {
    const c = this.canvas;
    c.removeEventListener('pointerdown', this.handlers.down);
    c.removeEventListener('pointermove', this.handlers.move);
    c.removeEventListener('pointerup', this.handlers.up);
    c.removeEventListener('pointercancel', this.handlers.up);
    c.removeEventListener('lostpointercapture', this.handlers.lost);
    this.view?.removeEventListener?.('pointermove', this.handlers.track);
    this.resizeObserver?.disconnect();
    if (this.raf) this.view?.cancelAnimationFrame?.(this.raf);
    this.raf = 0;
  }
}
