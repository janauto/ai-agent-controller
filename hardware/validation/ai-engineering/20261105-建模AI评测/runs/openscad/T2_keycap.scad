// T2 语音背键键帽（独立零件坐标，键帽中心在原点）
// 帽体：两同轴圆柱面（轴线 ∥Y，过 X=0,Z=-(R-t)）之间的薄壳，|X|≤L/2、|Y|≤W/2 裁切

// ===== 命名参数 =====
R        = 40;    // 外圆柱半径
t        = 0.9;   // 壳厚
L        = 22;    // X 向长
W        = 15;    // Y 向宽
post_d   = 2.0;   // 中心顶柱直径
post_len = 3.5;   // 顶柱下端 Z=-post_len
fillet   = 0.3;   // 顶面与 4 个侧面交线的倒圆半径
leg_x    = 9.0;   // 卡扣腿截面中心 |X|
leg_sx   = 1.0;   // 腿截面 X
leg_sy   = 2.0;   // 腿截面 Y
leg_bot  = -2.5;  // 腿底 Z
hook_sx  = 0.4;   // 钩向外凸出
hook_sy  = 2.0;
hook_sz  = 0.6;
arc_fn   = 1440;  // 大圆柱分段（整圆计），R=40 时弦高 ≈0.0001 mm
fil_n    = 24;    // 每段倒圆弧分段，r=0.3 时弦高 <0.001 mm
$fn      = 96;    // 顶柱圆分段

zc = -(R - t);    // 圆柱轴线 Z
ri = R - t;

function arcpts(c, r, a0, a1, n) = [for (i = [0:n]) let(a = a0 + (a1 - a0) * i / n) c + r * [cos(a), sin(a)]];

// --- XZ 截面：|x|≤L/2，上边界为外圆，x=±L/2 与外圆的拐角倒圆 fillet；下边界放到很低处 ---
a  = L/2;
fc = [a - fillet, zc + sqrt((R - fillet)^2 - (a - fillet)^2)];   // 倒圆圆心（右侧）
ang_t = atan2(fc[1] - zc, fc[0]);                                // 倒圆与外圆切点的极角（相对轴线）
module xz_profile() {
    nbig = max(4, ceil((180 - 2*ang_t) / (360 / arc_fn)));
    pts = concat(
        [[a, -10]],
        arcpts(fc, fillet, 0, ang_t, fil_n),                             // 右倒圆：从侧面切点到外圆切点
        arcpts([0, zc], R, ang_t, 180 - ang_t, nbig),                    // 外圆弧
        arcpts([-fc[0], fc[1]], fillet, 180 - ang_t, 180, fil_n),        // 左倒圆
        [[-a, -10]]
    );
    polygon(pts);
}

// --- 绕圆柱轴线回转的 (ρ, y) 截面：ρ∈[R-t, R]，|y|≤W/2，ρ=R 处两角倒圆（即顶面与 Y 向侧面的倒圆）---
module rho_y_profile() {
    b = W/2;
    pts = concat(
        [[ri, -b]],
        arcpts([R - fillet, -b + fillet], fillet, 270, 360, fil_n),
        arcpts([R - fillet,  b - fillet], fillet, 0, 90, fil_n),
        [[ri, b]]
    );
    polygon(pts);
}

module cap_body() {
    half = asin(a / ri) + 2;   // 回转角度只需覆盖 |X|≤L/2，再留 2°
    intersection() {
        // 回转体：rotate_extrude 绕 Z 轴，再转成绕 Y 轴，并让角度区间对称于 +Z
        translate([0, 0, zc]) rotate([90, 0, 0]) rotate([0, 0, 90 - half])
            rotate_extrude(angle = 2 * half, $fn = arc_fn) rho_y_profile();
        // XZ 截面沿 Y 拉伸（rotate([90,0,0]) 把 2D 的 y 映射到 Z）
        rotate([90, 0, 0]) linear_extrude(W + 2, center = true) xz_profile();
    }
}

module post() {
    // 向上伸进壳体内（X=0 处壳 Z 0…t），顶在 Z=t/2，不穿出顶面
    translate([0, 0, -post_len]) cylinder(d = post_d, h = post_len + t/2);
}

module leg(s) {   // s=+1 右腿，-1 左腿
    top = -0.6;   // 腿顶伸入壳内：X 8.5…9.5 范围内壳底 ≤ -0.935、顶面 ≥ -0.244
    translate([s * leg_x - leg_sx/2, -leg_sy/2, leg_bot]) cube([leg_sx, leg_sy, top - leg_bot]);
    // 钩：向外凸出 hook_sx，Z leg_bot…leg_bot+hook_sz；向内多 0.1 与腿重叠融合
    hx0 = s > 0 ? leg_x + leg_sx/2 - 0.1 : -(leg_x + leg_sx/2 + hook_sx);
    translate([hx0, -hook_sy/2, leg_bot]) cube([hook_sx + 0.1, hook_sy, hook_sz]);
}

union() {
    cap_body();
    post();
    leg(1);
    leg(-1);
}
