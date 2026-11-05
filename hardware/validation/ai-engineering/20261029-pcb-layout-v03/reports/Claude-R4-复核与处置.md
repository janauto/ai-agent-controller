# Claude R4 局部审查与修复回归

2026-10-30。真实 Claude CLI 第四轮已完成，耗时 645.866 秒、退出码 0；[原始审查](claude-main-electrical-r4-review.md)、[执行记录](claude-main-electrical-r4-execution.json)保留。审查输入是检查点 43 的实际 LINE/VIA 与焊盘；不是最终整板验收。下表是 Codex 修复后的原生和独立检查结果，**不冒称 Claude 已再次验收检查点 44**。

| R4 发现 | 实际处理 | 回归证据与状态 |
|---|---|---|
| VBAT 旧底层四段悬空，J2.1 未接入 | 显式删除旧孤段及无效 VSYS 尾段；J2.1 经两端各两枚并联过孔、底层 0.5 mm 线接回 C11.1/U5.C2 | 保存重开后 VBAT 全部铜同组，原生 VBAT 连接错误为 0；已修复 |
| U2.12 到 3V3 过孔缺短线 | 底层 0.2 mm 线连接 (17.2,42.6) 至 (16.7005,42.1005) | 实际铜图确认 U2.12 与该过孔相连；局部已修复，不能据此称整个 3V3 完成 |
| U6 地斜线间距余量偏小 | 该短地线由 0.3 改为 0.25 mm，位置不变 | 原生圆角焊盘实际净距约 0.19623 mm，大于原 0.15200122 mm 规则；未放宽规则 |
| 马达负线靠近边缘，输入缺板框 | 以当前原生板框独立测量 | 最小铜到边缘约 0.600001 mm，大于约 0.3 mm 规则；仅关闭此次二维边缘证据不足 |
| R5 VSYS、扬声器、控制、电源全网等仍未完成 | 保留为未布线事项 | 未关闭；禁止制造放行 |

此外补齐 USB 插座两段底层 GND 连接。当前为 **65 件、264 LINE、61 VIA；158 条连接错误、1 条 USB 差分错误、0 条原生间距错误**。

- [保存重开实际快照](../snapshots/main-r7-claude-r4-repaired-reopened-readback.json)、[检查点 44](../checkpoints/44-main-r7-hand-solder-claude-r4-fixes-WIP.epro2)
- [R4 修复计划](../snapshots/main-r7-claude-r4-repair-plan-r4.json)、[实际铜和器件保持](main-r7-claude-r4-repair-parity.json)、[USB 地连接保持](main-r7-usb-ground-parity.json)
- [最终铜/铺铜/孔间距审计](main-r7-claude-r4-final-audit.json)：冲突列表为空；整体仍因差分错误失败。
- [实际净距测量](main-r7-r4-clearance-measurements.json)、[16 项局部连接及全网检查](main-r7-local-connections-final.json)

独立全网检查仍为 **false**：所有被检查的 GND 焊盘已同组，但另有无焊盘孤立地铜 `pour.55fd0d313825fcb8.1`；GND、3V3、VSYS、VBUS_FUSED、USB_VBUS_RAW、USB_D_PLUS、USB_D_MINUS 的原生与几何分组记录尚未一致。不得将局部 16/16 代替全网通过，不得删去这些结果制造通过。下一步处理孤岛、核对原生连接错误对象与几何分组，完成 USB/其余供电及控制线；保持原设计规则。

封装下焊球/裸露焊盘仍需焊膏、对位及热风工艺；没有实板焊接、上电、热或功能通过证据。
