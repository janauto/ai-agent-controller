# Rhino 8 评测运行日志

- started_at：2026-11-05T06:15:59Z
- 运行方式：源脚本放在 `runs/rhino/`，通过 scratchpad 下指向本目录的 ASCII 软链接 `rr/` 调用 `rhinocode script <scratch>/rr/<脚本>.py`。

## 环境探针（不计入题目 attempts）
- probe 1：`rhinocode script` 直接给 iCloud 路径（含空格、`~`、中文）→ 只打印用法、exit 0、脚本未执行。改为 ASCII 路径后可执行。
- probe 2：同一脚本经 ASCII 路径运行成功；`_-Export "路径" _Enter _Enter` 能写出 STEP（AP214 头，ST-Developer）。日志文件写入有约 5–10 s 延迟（导出耗时），需轮询而不是立即读。

## T1
- 第 1 次：一次成功。IsSolid=True，包围盒 (-1.9,-1.9,-5.6)–(25.9,96.4,1.2)，与带孔主板布尔求交返回空（体积 0）。STEP 1 个 MANIFOLD_SOLID_BREP。

## T2
- 第 1 次：脚本跑通但倒圆失败（CreateFilletEdges 返回非闭合）。原因：`Surface.CreateExtrusion` 拉伸由 4 段拼成的截面曲线，得到的是**一张带折角的单面**（帽体只有 3 个面），"顶面相邻边"其实是端面边界，倒圆对象错了。导出了未倒圆实体。
- 第 2 次：拉伸后调用 `Faces.SplitKinkyFaces` 拆面（帽体 6 面），按"中点 Z 最高的面"取外圆柱面及其 4 条相邻边倒圆 0.3 成功；合并顶柱和两条 L 形截面（腿+钩一次拉伸）后 IsSolid=True，包围盒 (-11,-7.5,-3.5)–(11,7.5,0.9)。

## T3
- 第 1 次：两次放样（LoftType.Normal）+ 封口成功（外 145441.7 mm³，内腔 112942.2 mm³），但 `CreateBooleanDifference(外, 内腔)` 返回 0 个结果。原因：内腔完全被外实体包住、表面不相交，Rhino 布尔差不处理这种"纯内部空腔"。
- 第 2 次：改为先 `CreateBooleanUnion([内腔, USB 盒])` 得到工具体（穿出外表面），再从外实体一次减去。壳体闭合，体积 32419.5（= 外 − 内腔 − USB 口 80，核对一致）。Z=0 用两个大盒求交分壳，前/后壳均闭合，包围盒 Z 0…22.571 / −22.571…0；主板（X−12、Y+2.5、板底 Z=−0.6，含孔）与两半壳布尔求交为空。
- 备注：`inputs/id07-parameters.json` 中 `dxf_to_assembly.bottom_z = -7.4`，与考题 T3 写的板底 Z=−0.6 不一致；按考题用 −0.6。

## T4
- 只改 `tray_params.json`（clearance 0.5、wall 2.0、输出名）和 `shell_params.json`（wall 1.6、输出名）后重跑同一 `tray.py` / `shell.py`。各参数文件版本存于 `params_archive/`。
- 托架第 1 次（T4）：成功，包围盒 (-2.5,-2.5,-5.6)–(26.5,97,1.2)，与主板求交为空。
- 外壳第 1 次（T4）：成功，壳体 26343.2 mm³（= 外 − 内腔 − USB 64），两半壳闭合，与主板求交为空。

## 已知问题
- 光滑放样在截面之间有外凸：外形包围盒 X ±25.579、Z ±22.571，略超过最大截面 50×44 的 ±25/±22（Y=30 附近过冲约 0.57 mm）。这是 LoftType.Normal 的固有行为，没有做修正。
- 主板干涉只用布尔求交判断（结果为空 = 体积 0），没有另算最小间隙。

- finished_at：2026-11-05T06:25:03Z
