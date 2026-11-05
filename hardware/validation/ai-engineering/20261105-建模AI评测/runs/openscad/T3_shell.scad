// T3 收腰外壳（T4 用 -D wall=1.6 复跑同一文件）
// 放样：宽、深分别对 Y 做"自然三次样条"插值（C2 连续，端点二阶导为 0），
//       沿 Y 细分成薄片，每片 hull() 相邻两个椭圆截面，链式并集成实体。
// 选择输出：-D 'part="front"'（Z≥0）/ "back"（Z≤0）/ "whole" / "check_front" / "check_back"（与主板相交体，自检用）

// ===== 命名参数 =====
wall  = 2.0;
usb_w = 10;     // USB 口 X 向宽
usb_h = 4;      // USB 口 Z 向高
sec_y = [0, 30, 74, 100, 116];          // 外形截面 Y
sec_w = [46, 50, 30.8, 48, 40];          // 宽（X 全长）
sec_d = [40, 44, 25.3, 42, 30];          // 深（Z 全长）
y_step = 0.5;   // 放样细分步长（每段等分，保证截面 Y 恰为节点）
n_seg  = 160;   // 椭圆分段：半轴 25 时弦高 ≈0.012 mm
part   = "front";
// 装板检查（考题 T3 第 5 条的位姿）
pcb_dx = -12; pcb_dy = 2.5; pcb_bottom_z = -0.6; pcb_t = 1.2;
pcb_outline = [[2,0],[0,9.5],[0,94.5],[24,94.5],[24,9.5],[22,0]];
mount_holes = [[5,14.5],[19,14.5],[12,72.5]];

big = 200;

// ---------- 自然三次样条 ----------
// 返回节点二阶导 M（长度 n，M[0]=M[n-1]=0），Thomas 算法解三对角方程
function spl_M(xs, ys) =
    let(n = len(xs), m = n - 2,
        h  = [for (i = [0:n-2]) xs[i+1] - xs[i]],
        A  = [for (k = [0:m-1]) h[k]],
        B  = [for (k = [0:m-1]) 2 * (h[k] + h[k+1])],
        C  = [for (k = [0:m-1]) h[k+1]],
        D  = [for (k = [0:m-1]) 6 * ((ys[k+2] - ys[k+1]) / h[k+1] - (ys[k+1] - ys[k]) / h[k])],
        fw = _fwd(A, B, C, D, 1, [C[0] / B[0]], [D[0] / B[0]]),
        x  = _back(fw[0], fw[1], m - 2, [fw[1][m-1]]))
    concat([0], x, [0]);
function _fwd(A, B, C, D, k, cp, dp) =
    k >= len(B) ? [cp, dp] :
    let(den = B[k] - A[k] * cp[k-1])
    _fwd(A, B, C, D, k + 1, concat(cp, [C[k] / den]), concat(dp, [(D[k] - A[k] * dp[k-1]) / den]));
function _back(cp, dp, k, acc) =
    k < 0 ? acc : _back(cp, dp, k - 1, concat([dp[k] - cp[k] * acc[0]], acc));
function _seg(xs, x, i = 0) = (i >= len(xs) - 2 || x < xs[i+1]) ? i : _seg(xs, x, i + 1);
function spl_eval(xs, ys, M, x) =
    let(i = _seg(xs, x), h = xs[i+1] - xs[i], a = xs[i+1] - x, b = x - xs[i])
    M[i] * a*a*a / (6*h) + M[i+1] * b*b*b / (6*h)
    + (ys[i] / h - M[i] * h / 6) * a + (ys[i+1] / h - M[i+1] * h / 6) * b;

// Y 采样：各节点之间等分，节点本身必在列表中
function y_samples(xs) = concat(
    [for (i = [0:len(xs)-2]) let(n = max(1, ceil((xs[i+1] - xs[i]) / y_step)))
        for (j = [0:n-1]) xs[i] + (xs[i+1] - xs[i]) * j / n],
    [xs[len(xs)-1]]);

function ellipse3d(y, w, d) = [for (k = [0:n_seg-1]) let(a = 360 * k / n_seg) [w/2 * cos(a), y, d/2 * sin(a)]];

module loft(xs, ws, ds) {
    Mw = spl_M(xs, ws);
    Md = spl_M(xs, ds);
    ys = y_samples(xs);
    for (i = [0:len(ys)-2]) {
        y0 = ys[i]; y1 = ys[i+1];
        pts = concat(ellipse3d(y0, spl_eval(xs, ws, Mw, y0), spl_eval(xs, ds, Md, y0)),
                     ellipse3d(y1, spl_eval(xs, ws, Mw, y1), spl_eval(xs, ds, Md, y1)));
        hull() polyhedron(points = pts, faces = [[for (k = [0:len(pts)-1]) k]]);  // hull 只取点，免去面绕向问题
    }
}

// 内腔截面：宽深各减 2*wall，首尾截面 Y 内移 wall
in_y = [for (i = [0:len(sec_y)-1]) i == 0 ? sec_y[0] + wall : (i == len(sec_y)-1 ? sec_y[i] - wall : sec_y[i])];
in_w = [for (v = sec_w) v - 2*wall];
in_d = [for (v = sec_d) v - 2*wall];

module shell() {
    difference() {
        loft(sec_y, sec_w, sec_d);
        loft(in_y, in_w, in_d);
        // USB 口：中心 (X0,Z0)，沿 Y 贯穿底壁（Y 0…wall），多切入内腔 0.2
        translate([-usb_w/2, sec_y[0] - 1, -usb_h/2]) cube([usb_w, wall + 1.2, usb_h]);
    }
}

module pcb() {
    translate([pcb_dx, pcb_dy, pcb_bottom_z]) linear_extrude(pcb_t) difference() {
        polygon(pcb_outline);
        for (p = mount_holes) translate(p) circle(d = 2.2, $fn = 64);
    }
}

// 分壳切块：Y 范围必须覆盖 -1…117（首次运行用 cube(big) 居中，Y 只到 100，把 Y>100 的部分切掉了）
module front() intersection() { shell(); translate([-big/2, -50, 0]) cube([big, big + 100, big]); }
module back()  intersection() { shell(); translate([-big/2, -50, -big]) cube([big, big + 100, big]); }

echo(str("外形 W/D @Y=74: ", spl_eval(sec_y, sec_w, spl_M(sec_y, sec_w), 74), " / ", spl_eval(sec_y, sec_d, spl_M(sec_y, sec_d), 74)));
echo(str("外形 W @Y=68: ", spl_eval(sec_y, sec_w, spl_M(sec_y, sec_w), 68), "  内腔 W @Y=68: ", spl_eval(in_y, in_w, spl_M(in_y, in_w), 68)));
echo(str("内腔 Y 节点: ", in_y));

if (part == "front") front();
else if (part == "back") back();
else if (part == "whole") shell();
else if (part == "check_front") intersection() { front(); pcb(); }
else if (part == "check_back")  intersection() { back(); pcb(); }
else if (part == "check") intersection() { shell(); pcb(); }   // 整壳与主板相交（两半壳之并），自检用
else if (part == "echo") cube(0.001);
