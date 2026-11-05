## 检查点 32：电源回路与双面地铜修复（2026-10-30）

完成 D1/U9 显式接地，以及 U8/U5 电源回路调整。R4 移至 B 面 (4.5,74.5)、180°；移走穿过 U8 EP 投影的 VSYS 支路，VIN 引出由 0.2 增至 0.3 mm，增加两处 EP 周边地过孔、U5 近端地过孔及顶层去耦回地。当前 308 LINE/67 VIA，仍为双层板。

电源改线后出现接地断开，保留 `32-FAILED-power-ground-islands.epro2` 和截图 56。加顶层地铜后连通恢复，但独立检查发现 U8 左排三处铺铜间距约 0.253 mm，小于原 0.254 mm 规则。新增只禁止铺铜的顶层避让区 X10.02–11.17/Y59–62 mm，未放宽规则、未删除走线。

[完整铜间距](phase32-complete-spacing.json)、[21 项连接及全网分组门禁](phase32-full-net-gate.json)、[铜/器件保持](phase32-relief-copper-parity.json)通过。原生与几何分组一致；原生仍有 85 条连接性记录，整板 release 门禁为 false。原生恢复点为 `../checkpoints/32-power-ground-repaired-WIP.epro2`，实际截图为 `../screenshots/57-power-ground-and-pour-relief-WIP.png`。

Claude 第二轮[实际复审](claude-phase32-review.md)确认阶段证据成立，并指出报告追溯范围不够明确，已作以下补充：

- 上述铜/器件保持报告仅比较避让区步骤的走线、过孔及器件属性，不表示铺铜形状保持不变。电源 r2 的 29 条显式删除、R4 位移和新增走线由另份[电源交易比对](power-ground-revision-transaction.json)验证；其后加顶层地铜的线/孔保持由[铺铜步骤比对](top-ground-retained-copper-parity.json)验证。
- VIN 0.3 mm 指 U8.5 至 C17.1；U8.6 是 EN 支路，其 0.2 mm 线不属于主 VIN 路径。
- 间距检查器现附输入快照与计划 SHA-256、活动规则完整数值、原生图元计数、U8 三处实际铺铜间距。[复算报告](phase32-complete-spacing-provenance.json)通过；U8.6/8/10 实际间距分别为 0.384114/0.532445/0.491340 mm，要求仍为 0.254 mm。历史报告另行保留。
- 五处窄接触未计入连通，阶段连通不依赖它们；仍需在最终 DFM 处理中检查细颈。

这不是整板或实板验收。USB、扬声器敏感线隔离、控制网、四块键板、库属性/封装、最终机械同步、制造文件和硬件测试仍未完成。R4 位移的机械同步仍待执行。
