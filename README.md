# AI Agent 控制器项目入口

当前工程重点是 **PACK V0.3 修订版主板：ESP32-S3、双层铜、24 × 94.5 × 1.2 mm**。2026-11-01 R8 采购/封装修订已生成候选包：PCB DRC 0、40 网络连通、BOM 32 组 61 件；原理图库匹配警告由 17 降至 13，尚未按零警告要求放行。[当前候选文件入口](hardware/validation/ai-engineering/20261029-pcb-layout-v03/manufacturing/20261101-main-r7-r8-candidate/README.md)。旧 R7 打样包保留为历史，不代替本轮修正。按键板暂缓；实体焊接、上电、USB/负载与产品资格未实测。

| 要找的内容 | 入口 |
|---|---|
| 当前主板、原生检查点、真实验证状态 | [当前主板工作台](hardware/当前主板/README.md) |
| 当前产品交互、已采用的 C 背键方向 | [产品交付说明](00-交付说明.md) |
| 硬件选型和需求来源 | [硬件方案](hardware/README.md) |
| 工程规范、接口、知识库和踩坑记录 | [工程工作台](docs/engineering/README.md) |
| 每次任务的来源、过程与证据 | [全程归档索引](docs/engineering/09-项目全程归档与AI-EDA踩坑.md) |
| 早期 ID01 图稿和调研 | [历史资料归档](archive/README.md) |
| 已制作的十分类知识库包 | [资料整合目录](知识库整理/2026-10-28/AI_Agent控制器_资料_整合版) |
| 本次目录迁移和恢复方法 | [目录整理记录](docs/engineering/项目档案/20261030-目录整理/任务归档.md) |

`hardware/validation/ai-engineering/` 保存原生 CAD 检查点、机器检查、真实截图和布线回放。这里的失败版本与中间记录保留稳定路径，便于恢复和复核。`engineering/rev-a/`、`prototype/`、`output/`、`reference/` 和既有知识库包保留各自工程路径；其历史结果不会自动成为当前主板的验收结果。

新增工程任务继续按 [AGENTS.md](AGENTS.md) 归档；不要再把实验脚本、临时截图和阶段报告放在根目录。
