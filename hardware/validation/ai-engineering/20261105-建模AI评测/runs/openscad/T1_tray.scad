// T1 主板托架（T4 用 -D clearance=0.5 -D wall=2.0 复跑同一文件）
// 坐标：PCB 的 DXF 坐标，主板底面 Z=0，单位 mm

// ===== 命名参数 =====
clearance = 0.3;     // 板框到内轮廓的偏移
wall      = 1.6;     // 侧墙厚
floor_t   = 1.6;     // 底板厚（考题中的 floor；floor 是 OpenSCAD 内置函数名，故改名）
gap       = 4.0;     // 板底到底板顶面的距离
pcb_t     = 1.2;     // 板厚
boss_d    = 4.4;     // 螺柱外径
boss_hole_d = 1.6;   // 螺柱盲孔径
boss_hole_bottom = -5.0; // 盲孔底 Z
usb_x0 = 7;  usb_x1 = 17;   // USB 开口 X 范围
mode = "tray";       // "tray" 输出托架；"check" 输出托架与主板的相交体（自检用）
$fn = 128;           // 圆分段：r=2.2 时弦高 ≈0.0007 mm

pcb_outline = [[2,0],[0,9.5],[0,94.5],[24,94.5],[24,9.5],[22,0]];
mount_holes = [[5,14.5],[19,14.5],[12,72.5]];
mount_d = 2.2;

z_bot = -(gap + floor_t);

module outer2d() offset(delta = clearance + wall) polygon(pcb_outline);  // 尖角偏移
module inner2d() offset(delta = clearance) polygon(pcb_outline);

module tray() {
    difference() {
        union() {
            // 侧墙：外轮廓-内轮廓，Z z_bot…pcb_t
            translate([0,0,z_bot]) linear_extrude(pcb_t - z_bot)
                difference() { outer2d(); inner2d(); }
            // 底板：外轮廓填满，Z z_bot…-gap
            translate([0,0,z_bot]) linear_extrude(floor_t) outer2d();
            // 螺柱 Z -gap…0
            for (p = mount_holes) translate([p[0], p[1], -gap]) cylinder(d = boss_d, h = gap);
        }
        // 盲孔 Z boss_hole_bottom…0（向上多切 0.01 保证开口干净，上方无材料）
        for (p = mount_holes)
            translate([p[0], p[1], boss_hole_bottom]) cylinder(d = boss_hole_d, h = -boss_hole_bottom + 0.01);
        // USB 通口：−Y 侧墙，X 7…17，Z -gap…pcb_t，贯穿墙厚
        translate([usb_x0, -(clearance + wall) - 1, -gap])
            cube([usb_x1 - usb_x0, (clearance + wall) + 1 + 0.5, pcb_t - (-gap) + 1]);
    }
}

module pcb() {
    linear_extrude(pcb_t) difference() {
        polygon(pcb_outline);
        for (p = mount_holes) translate(p) circle(d = mount_d);
    }
}

if (mode == "check") intersection() { tray(); pcb(); }
else tray();
