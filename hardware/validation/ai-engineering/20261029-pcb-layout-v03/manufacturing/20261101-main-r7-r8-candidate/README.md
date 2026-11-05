> 2026-11-02 E19状态：此目录为历史冻结R8候选，不对应当前R9E19走线/覆铜。当前恢复点和未放行条件见 [R9E19 HOLD索引](../20261102-main-r9-e19-HOLD/README.md)。不得将旧CAM直接用于当前板。

# PACK V0.3 R7 主板 / R8 采购与封装修订候选包

**状态：候选，尚未按“原理图零警告”条件放行。** 原理图电气错误 0，但仍有 13 项自建封装与平台库匹配警告（主板 9 项、外部按键 4 项）；见[逐项差异清单](库属性匹配差异清单.md)。没有关闭规则或删除供应商编号。[Claude R8–R8d 复审](../../reports/claude-main-electrical-r8d-final-review.md)已完成，复审范围内电气、焊盘和 CAM 发现已关闭；用户已明确拒绝差异豁免，保留原生零警告要求并暂缓发版；[Fable 5.1 独立复审](../../reports/20261101-Fable51独立复审.md)已完成三轮独立审查与反馈复核；[实际处置与未关闭项](../../reports/20261101-Fable51反馈处置.md)保留可见，当前 13 项警告与实物测试未关闭。

主板原生 DRC 0；40 网络连通、16 关键连接通过；61 件采购元件的 SCH/PCB/器件实体 MPN 与供应商编号、BOM 导出已核对。4 组焊线焊盘 J5–J8 不作为采购件。按键板不在本包内。双层、24×94.5×1.2 mm、手工烙铁与热风装配基线保持。

本轮修复：R15/R16/R19/R20 的阻值单位；C11/R17/R18/D1 的旧器件实体；R18 75V 属性；U10 库中 CT 开路 20 ms 复位时间；D1 按 Littelfuse 原厂推荐增大焊盘。未移动器件或改变信号路由。

| 文件 | 用途 |
|---|---|
| [候选 Gerber ZIP](PACK-V03-R7-R8-双层主板-候选Gerber.zip) | 暂缓投板的冻结主板制造数据 |
| [采购 BOM](assembly/BOM-采购清单-UTF8.csv) | 32 组、61 件，按 Manufacturer Part / Supplier Part 采购 |
| [贴装坐标](assembly/CPL-mm-UTF8.csv) | 61 件，单位 mm，原生旋转约定 |
| [BOM/封装/料号对照](assembly/BOM-footprint-MPN-crosscheck.csv) | 每个位号的实际封装及器件实体 |
| [制板装配说明](制板与装配说明.md) | 板厂、双面装配及检查要求 |
| [首板测试](首板验收清单.md) | 尚未实测的上电/USB/电池/负载验收 |
| [Gerber 预览](Gerber-双面制造预览.png) | 制造数据渲染，非实物或原生截图 |
| [原生检查点 57](../../checkpoints/57-main-r7-procurement-r8-20261101.epro2) | 当前工程及可恢复库 |
| [Claude 逐项反馈处置](../../reports/20261101-Claude-R8反馈处置.md) | 原始审查、补证及纠正 |
| [93 帧阶段 GIF](../../demonstration/PCB-layout-progress-r17.gif) | 非连续录屏，包含真实失败与修复 |
| [SHA256](SHA256.json) | 文件校验值 |
| [暂缓发版状态](RELEASE-HOLD.json) | 用户零警告要求与未通过门槛，release_approved=false |

打开原生工程选择 `PACK_V03_MAIN_R7_HAND_SOLDER`，PCB UUID `fee77b071a08564b`。历史板与暂停的按键板仍在原生工程内，不得混用。旧检查点 55 与原打样包未覆盖。

`native-gerber/`、原生 BOM/CPL 保留原件。`cam-gerber/` 仅处理丝印，保持位号；铜/阻焊/锡膏/板框/钻孔未被 CAM 修改。ZIP 排除与完整 PTH 重复的 Via 钻孔文件，保留 IPC-D-356A 飞针网表。采购使用 BOM 的真实 MPN，不用 CPL 的描述性库标题。

未开展实焊、上电、负载、USB 或射频测试，不能用本次数字验收代替。

最终 PCB 快照 SHA256：`c969cdd3e393ad8bf2b143095e3beefc3cfe4964ac5e1dcbb7096db6b35d38d9`。原生检查点 SHA256：`6da7a824e558c21b7bdab0c7c5f406971883772a45efc53e042fe3e69fb2939c`。
