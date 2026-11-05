# 当前主板工作台

**[整理后的主板与封装交付入口](../交付/20261102-双层主板-待放行/README.md)** · [归档 ZIP](../交付/20261102-双层主板-待放行.zip)。2026-11-02：独立单主板 EPRO2、24 种在用封装 ELIBZ2、BOM/CPL、候选 Gerber 和验收说明。仍然暂缓发板。

3 套历史制造包与 61 个旧原生文件已移入 archive-manufacturing / archive-checkpoints，原路径为兼容链接；下文历史位置仍可访问。内容哈希保持不变，当前恢复点 57 未覆盖。

更新：2026-11-01。**R8 采购与封装修订候选包已生成；用户要求保留原生零警告，13 项库匹配警告尚未清除，暂缓发版；实际 Fable 5.1 三轮复核已完成，硬件验收未完成。实体焊接、上电、USB/负载测试未执行。** 按键板暂停，当前 R5 原理图为准，旧 REV_A 为历史。

| 项目 | 当前状态 |
|---|---|
| 原生工程 | AI控制器v0.1，工程 UUID `fcdb968b44ed42aea16e526ed94a0932` |
| 主板 | `PACK_V03_MAIN_R7_HAND_SOLDER`，UUID `fee77b071a08564b`，旧 R6 保留 |
| 原理图 | `PACK_V03_R5_USB_KEYS`，UUID `f19e527e8683d485` |
| 外形 / 叠层 | 24 × 94.5 × 1.2 mm，双层铜 |
| 终版保存重开 | 65 个元件对象、913 段线、170 过孔，PCB DRC 零错误，40 个有效网络全部连通 |
| 手焊空间 | 同面外形/焊盘包络小于 1 mm 的器件对为 0；最小约 1.0067 mm |
| 制造丝印 | 全部 65 位号保留，CAM 离阻焊开窗 ≥0.15 mm，板外墨量 0 |
| 采购 / 装配 | 32 组 BOM、61 件采购器件；J5–J8 四组焊线焊盘不采购、不进入贴装坐标 |
| Claude | 旧 R8–R8d 主审为 Opus 5.5；本轮实际 Fable 5.1 三轮复核，13 器件库警告、备选元数据清理及实测仍开放 |
| 通过边界 | B 类受控装配/上电、C 类普通 USB/负载使用、D 类产品资格仍待实测 |

- **[当前候选文件入口](../validation/ai-engineering/20261029-pcb-layout-v03/manufacturing/20261101-main-r7-r8-candidate/README.md)**：Gerber ZIP、BOM、CPL、制板与装配说明、首板验收清单及校验值。
- [本轮库属性与采购证据](../validation/ai-engineering/20261029-pcb-layout-v03/reports/20261101-库属性警告闭环.md)
- [原生恢复点 57](../validation/ai-engineering/20261029-pcb-layout-v03/checkpoints/57-main-r7-procurement-r8-20261101.epro2)
- [93 帧真实截图 GIF r17](../validation/ai-engineering/20261029-pcb-layout-v03/demonstration/PCB-layout-progress-r17.gif) · [长图](../validation/ai-engineering/20261029-pcb-layout-v03/demonstration/PCB-layout-progress-long-strip-r17.png) · [逐帧来源](../validation/ai-engineering/20261029-pcb-layout-v03/demonstration/frames-r17.json)
- [Fable 5.1 独立复审记录](../validation/ai-engineering/20261029-pcb-layout-v03/reports/20261101-Fable51独立复审.md)
- [全程任务记录](../validation/ai-engineering/20261029-pcb-layout-v03/任务归档.md) · [失败与修复](../validation/ai-engineering/20261029-pcb-layout-v03/失败与修复.md) · [原生检查点清单](../validation/ai-engineering/20261029-pcb-layout-v03/checkpoints/manifest.json)

原生项目包含旧 PCB 和未完成的按键板。用户保留原生零警告要求，当前暂不投板；清零并重新验收后才可评估对应主板 ZIP；不要从历史板或未处理丝印的直接导出替代。U5 细间距 BGA 和底部焊盘 IC 需钢网与热风/回流，不能仅凭 1 mm 器件间距承诺烙铁能够焊到隐藏焊点。

历史研究、脚本、截图和机器报告保留原位置；旧原生文件和制造包已归档，原路径兼容链接保留证据链。`manufacturing/20261101-main-r7-candidate` 与 `...-prototype` 是中间候选；旧 `...-release` 保留为 R7 历史包；当前 R8 为 `20261101-main-r7-r8-candidate`，尚未放行。历史目录整理见[记录](../../docs/engineering/项目档案/20261030-目录整理/任务归档.md)。


## 2026-11-02 12:26 状态补充：仍暂缓发板

当前原生工程为R9元数据清理基线。USB多余线段已恢复至已归档基线，保存重开DRC 0、全部网络及16项局部连通通过；原理图仍有13个器件的库匹配警告。当前恢复文件为[R9主板HOLD](../validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-native-zero/R9-main-usb-restored-HOLD.epro2)，完整[执行与验证记录](../validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-native-zero/任务归档.md)。此前打样候选仍未放行，不能依据本目录名称下单。

侧边栏的“01主板待放行-R7R9-双层”是当前主板；“02当前原理图-R9-13项未闭环”是对应原理图；99开头为试验，不用于交付。官方最小复现工程与截图已独立核验，新增附件发送等待用户确认；不包含整机工程。
