# FreeCAD 1.1.3 运行日志

源文件：`build.py`（单一脚本，参数块在顶部，命令行切换 T1/T2/T3 与改参）。每次运行输出见 `run_T*_*.log`。

| 题 | 次 | 结果 | 说明 |
|---|---|---|---|
| T1 | 1 | 成功 | 一次通过；干涉 0。 |
| T2 | 1 | 不合格（未报错） | `makeCylinder` 求差后外圆柱面被接缝劈成两块，脚本只取到其中一块，只倒圆了 3 条边+接缝边，倒圆不完整；默认 `BoundBox` 对倒圆后的 B 样条面偏松，ZMax 显示 1.297。 |
| T2 | 2 | 成功 | 改为 XZ 截面（两段三点圆弧 + 两条竖线）沿 Y 拉伸，顶面单一圆柱面 4 条边；包围盒改用 `optimalBoundingBox()`，ZMax=0.9。 |
| T3 | 1 | 不合格（未报错） | 默认 `makeLoft`（maxDegree=5）过冲，Y≈64.6 处内腔压住主板棱边 (X=±12, Z=±0.6)，干涉 0.0053 mm^3。 |
| T3 | 2 | 成功 | `LOFT_MAX_DEGREE=3`，干涉 0。 |
| T4 | 1 | 成功 | T1 改参 → T4_tray.step。 |
| T4 | 2 | 成功 | T3 改参 → T4_front/back.step。 |

诊断（不计 attempts）：`diag/probe_t3.py` 用 `distToShape` 和 `pcb.cut` 体积差定位干涉；`diag/probe_t3b.py` 扫描 maxDegree 5/4/3/2 × wall 2.0/1.6，发现 ≤3 阶均无干涉。另：`common()` 结果的 BoundBox 出现 (-74,…,64) 这种与实际不符的值，不可信，改用体积差与最小距离判断。
