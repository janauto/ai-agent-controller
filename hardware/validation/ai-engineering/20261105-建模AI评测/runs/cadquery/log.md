# CadQuery 2.8.0 运行日志

- 解释器：`~/.local/share/kb-cad-eval/venv/bin/python`，均在 `/private/tmp` 下运行；每次运行的终端输出存于 `logs/`。
- 源文件：`t1_tray.py`（T1/T4 托架）、`t2_keycap.py`（T2）、`t3_shell.py`（T3/T4 外壳）。参数在文件顶部，T4 通过命令行参数覆盖。

## T1（1 次运行，成功）
- `offset2D(..., kind="intersection")` 得尖角偏移；外轮廓拉伸 Z -5.6..1.2，减内腔 Z -4..1.2 得墙+底板；螺柱、盲孔（底 Z=-5.0）、USB 通口。自检：单实体、有效、与主板相交体积 0。

## T2（1 次运行，成功）
- 帽体 = (R 圆柱 − (R−t) 圆柱) ∩ 22×15 裁切盒；裁切盒 Z 下限要到 -4 左右，因为 X=±11 处壳体下沿约 Z=-1.58。
- `faces(">Z").edges().fillet(0.3)` 选中外圆柱面的 4 条边界边，在融合腿/柱之前倒圆。
- 腿顶不能拉到 Z=0：X=9 处帽体顶面约 Z=-0.13，会穿出；取 Z=-0.5（在壳材料内）。

## T3（2 次运行）
- 运行 1：`cq.Solid.makeLoft(ruled=False)` 放样；实体有效、分壳各 1 个实体，但两半壳与主板相交体积各 0.005320 mm³（非 0）。
- 诊断（独立临时脚本，不是交付源文件，未计入 attempts）：内腔在 Z=±0.6 处半宽最小 11.985 mm，位于 Y≈63（而不是截面最窄的 Y=74），默认弦长参数化导致截面之间收腰过冲。比较 OCCT ThruSections 参数化：默认/弦长 11.985、向心 13.113、等参 13.376（但 Y=110 外鼓到 53.8 宽）、Smoothing 12.397（整体形状变化较大）；所有方案均精确通过 5 个截面。
- 修复：放样改用底层 OCP `BRepOffsetAPI_ThruSections(isSolid=True, ruled=False)` + `SetParType(Approx_Centripetal)`，外/内腔同用。**使用 OCP 的位置：`t3_shell.py` 中 `smooth_loft()`；原因：CadQuery 的 makeLoft 不暴露参数化类型。** 并加入断言：相交体积 < 1e-9。
- 运行 2：两半壳单实体、有效、与主板相交体积 0。
- 装板变换：考题写板底 Z=-0.6，参数 JSON 写 -7.4；按考题用 -0.6。

## T4（2 次运行，成功）
- `t1_tray.py --clearance 0.5 --wall 2.0 --out T4_tray.step`：包围盒 X -2.5..26.5 Y -2.5..97.0，相交体积 0。
- `t3_shell.py --wall 1.6 --prefix T4`：两半壳单实体、有效、相交体积 0。

## 导出复核
- 7 个 STEP 重新导入均为 1 个有效实体。
