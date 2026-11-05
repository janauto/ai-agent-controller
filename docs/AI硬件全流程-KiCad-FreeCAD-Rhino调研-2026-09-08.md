# AI 硬件全流程：KiCad、FreeCAD、Rhino 操作案例与工具选型

调研日期：2026-09-08。适用环境：本机 Apple Silicon Mac。

建议以 **KiCad + Konnect、FreeCAD + neka-nat/freecad-mcp、Rhino 8 + RhinoMCP** 作为第一轮候选，用 **KiCad StepUp** 衔接 PCB 与机械结构。先做小型往返验证，再把可重复的操作封装为项目 Skill。这是根据官方接口、上游案例、发布包与本机版本作出的选型建议，尚非本机联调通过的结论。

本次查阅了官方文档、项目 README、文件树、部分源码/Skill、发布和包元数据；未安装第三方 MCP、未运行其模型生成代码、未改动产品 CAD。案例的公开演示与实板/实物验证分别表述。

## 1. 本机已具备什么

| 项目 | 本次检查结果 | 含义 |
|---|---|---|
| CPU 架构 | arm64 | 优先选择 Apple Silicon 或 universal 发布包 |
| KiCad | 10.0.6 | 从 app 元数据及 `kicad-cli version` 双重确认 |
| FreeCAD | 1.1.3 | app 元数据确认；插件目录要注意 1.1 的版本分区 |
| Rhino | 8.34，build 8.34.26223.11002 | app 元数据确认；符合 RhinoMCP 面向 Rhino 8 的条件 |
| uvx | `/opt/homebrew/bin/uvx` | 可作为 Python MCP 启动入口 |
| Codex MCP CLI | `codex mcp add --help` 可运行 | 已核对本地命令格式 |
| 三者的 MCP | 当前工具列表没有对应入口；Codex 配置未发现相应名称 | 软件已安装不能推定 AI 控制桥已连通 |

本机 KiCad CLI 的真实路径为：

```text
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
```

结合当前项目的 [结构堆叠与制造约束](</Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/docs/结构堆叠-CMF-制造约束.md>)，现阶段仍需选定关键器件、验证握持与行程、建立可量测结构 CAD。下面的路线服务于这一阶段，不把已有外观图或网页模型视为工程实体。

## 2. 每套软件一个可核对的 AI 操作案例

### KiCad：从固件生成 Audio Remote 配套 PCB

`blwfish/kicad-mcp` 的公开案例让 AI 读取本地固件项目，并生成配套电路板。页面给出原理图和 PCB 截图，标注 **80 × 65 mm、2 层、29 个器件**。这与你的语音/按键控制器方向有较强关联。[案例原页](https://github.com/blwfish/kicad-mcp/blob/main/docs/examples/audio-remote/README.md)

其工具采用 MCP 接收任务，PCB 操作交给 KiCad 自带 Python 子进程，原理图使用另一套文件操作库；作者称自己在 Mac 上使用。适合作为“固件引脚定义—原理图—PCB”的流程参考。[工具与架构](https://github.com/blwfish/kicad-mcp)

**证据边界：** 该案例公开页提供的是提示词、截图和板参数，未提供足够材料证明此板已通过实板功能、射频、功耗和可靠性测试。固件解析也只覆盖明确列出的 MCU 模组与项目格式，不能推广为“任意固件自动生成正确 PCB”。[固件输入范围](https://github.com/blwfish/kicad-mcp/blob/main/docs/FIRMWARE_FRONTEND_SCOPE.md)

**选型判断：** 把它列为贴近你场景的案例与备用方案；主线优先试 Konnect，因为后者针对 KiCad 10 IPC，并提供 Codex Skill 安装入口。这个优先级是对依赖与维护方向的判断，不是两者成功率实测排名。

### FreeCAD：自然语言建法兰，以及从二维图建零件

`neka-nat/freecad-mcp` 公布了法兰、玩具车、二维图转零件的 GIF 演示；二维图案例还附有输入图和对话分享链接。它可以建立/修改对象、执行 FreeCAD Python、读取对象信息并返回视图。[案例和工具](https://github.com/neka-nat/freecad-mcp)

对你最有价值的迁移是：生成 PCB 支架、螺钉柱、电池托架、USB-C 固定件，随后改参数、重算并测量。**这些是建议的应用任务，不是上述仓库已经完成你的产品结构的证据。**

**证据边界：** 演示说明 AI 可以参与几何操作。是否保留可维护的草图约束、参数关系和特征树，要检查实际文件；不能仅凭成功显示一个实体认定模型可持续迭代。二维图中缺失的尺寸必须标成假设。

### Rhino：通过对话创建方块犀牛并连续修改

`jingcheng-chen/rhinomcp` 保留的演示提示依次要求：创建由方块组成的犀牛、把头部改为红色、将选定对象绕 Z 轴旋转 90°。仓库同时展示双向读取/创建几何的演示。[演示提示记录](https://github.com/jingcheng-chen/rhinomcp/blob/main/docs/demo_chats/create_rhinoceros_lego_blocks.txt)、[项目演示](https://github.com/jingcheng-chen/rhinomcp)

当前工具还覆盖视口截图、Rhino 脚本，以及 Grasshopper 组件查找、连线、滑块和求解。因此，可以作为 AI 驱动外形探索和参数化变体的入口。[中文使用说明](https://github.com/jingcheng-chen/rhinomcp/blob/main/README.zh-CN.md)

**证据边界：** 方块演示验证的任务层次比较基础，不能据此认定 AI 已能自动完成你的握持曲面、分型、拔模和精密装配。你的复杂外形应通过分步建模、曲面检查、尺寸回读与实体样件逐项验证。

## 3. 推荐与备选工具

| 工具 | 性质与作用 | 对本机的建议 | 已知限制 |
|---|---|---|---|
| [Konnect](https://github.com/mixelpixx/Konnect) | KiCad MCP，原理图、PCB 操作、检查与导出；附 Skill | **KiCad 第一候选**。查到 v0.11.1 的 macOS universal PCM 包和 arm64 独立程序 | README 自标 Beta；原理图文件编辑与 PCB IPC 是不同通道 |
| [blwfish/kicad-mcp](https://github.com/blwfish/kicad-mcp) | Mac 使用案例、固件导入、PCB 生成与自动布线集成 | 适合单独验证 Audio Remote 类流程 | 依赖 `pcbnew` 路线；固件输入覆盖有限 |
| [Seeed-Studio/kicad-mcp-server](https://github.com/Seeed-Studio/kicad-mcp-server) | 电路分析、网络追踪、PCB 检查与代码生成辅助 | 适合已有板卡的分析/复核候选 | README 明确原理图编辑实验性，线段可能没有形成正确电连接 |
| [neka-nat/freecad-mcp](https://github.com/neka-nat/freecad-mcp) | 外部 MCP + FreeCAD 内部工作台桥接 | **FreeCAD 第一候选**；案例和接口较直接 | 要在 FreeCAD 启动 RPC；GUI 操作可能超时卡住 |
| [blwfish/freecad-mcp](https://github.com/blwfish/freecad-mcp) | 建模、状态检查、故障诊断、CAM 等 | 第二候选；作者在 macOS 开发 | README 指定 CAM 需要 weekly 开发版，不能直接把 CAM 能力套到本机 1.1.3 |
| [RhinoMCP](https://github.com/jingcheng-chen/rhinomcp) | Rhino 8 插件 + Python MCP；含 Grasshopper 操作 | **Rhino 第一候选**；支持 macOS，查到 0.3.2 发布包 | 需 Rhino 运行并执行 `mcpstart`；避免多个客户端抢同一桥接 |
| [KiCad StepUp](https://github.com/easyw/kicadStepUpMod) | FreeCAD 工作台；PCB、器件模型、板框与机械数据交换 | **建议一并验证**；是电路与结构之间的重要衔接工具 | 不提供 AI 推理；也不自动解决全部 ECAD/MCAD 差异 |
| [FreeCAD AI](https://github.com/ghbalf/freecad-ai) | FreeCAD 内置聊天工作台，带 enclosure 等内部 Skill | 如果想直接在 CAD 内聊天，可单独试验 | 作者标注 Alpha；内部 Skill 与本工作台工具绑定 |

Konnect 的发布版本和 macOS 资产核对见 [v0.11.1](https://github.com/mixelpixx/Konnect/releases/tag/v0.11.1)。本次还检查了该 tag 的 README，确认其中已有 `--client codex` 说明；没有仅凭主分支文档推定发布包具备此入口。

不必同时装多个控制同一软件的 MCP。先用一套完成小任务，故障归因和版本回滚会更清楚。

## 4. 现成 Skill：哪些可以复用，哪些需要改

**Skill 用来规定步骤、输入与验收；MCP/API 提供实际操作软件的接口。** 装一个 Skill 不会自动建立 CAD 连接；只装 MCP 也不意味着 AI 理解制造约束。[Codex Skill 文档](https://learn.chatgpt.com/docs/build-skills)

| Skill 来源 | 能复用的内容 | 接入判断 |
|---|---|---|
| [Konnect 内置 Skill](https://github.com/mixelpixx/Konnect/tree/main/crates/konnect/assets/skills) | 原理图、PCB、库、审查、制造输出等指导 | 优先与 Konnect 配套验证；仓库提供 `konnect init --client codex` |
| [KiCad PCBA Engineering Skills](https://github.com/tsukimori-dev/kicad-pcba-engineering-skills) | 需求、原理图、布局、库、ERC/DRC、交付审查 | 值得复用检查框架；自动化封装为 PowerShell，Mac 路径和依赖要适配；全套存在相邻 Skill 依赖 |
| [Potapovrg/kicad-skill](https://github.com/Potapovrg/kicad-skill/blob/main/SKILL.md) | KiCad 检查与生成流程示例 | 写明 WSL → Windows KiCad 10；不能原样当成本机已验证流程 |
| [FreeCAD AI 内部 Skill](https://github.com/ghbalf/freecad-ai/tree/master/skills) | 外壳、齿轮、紧固孔、热熔嵌件等建模步骤 | 可借鉴。它调用内部工具，不能直接复制到另一套 MCP 就认定可用 |
| [grasshopper-script-nodes](https://github.com/DariyXYZ/grasshopper-script-nodes) | Rhino/GH 的 Python、C# 节点脚本；API 查证与常见误区 | 值得借鉴；环境检测和安装说明以 Windows 为基础，需要 Mac 适配 |

特别检查了 FreeCAD AI 的 [enclosure/SKILL.md](https://github.com/ghbalf/freecad-ai/blob/master/skills/enclosure/SKILL.md)：文件从普通 Markdown 标题开始，使用其工作台的 `create_body`、`pad_sketch` 等工具，且带默认壁厚、柱径和孔径。移入 Codex 时既要处理 Skill 元数据与工具映射，也要用真实紧固件和工艺数据替换默认值。模板尺寸不能自动成为产品公差。

你本机还已有两个可用于后段交付的 Skill，文件已检查存在：

- [dvt-exploded-model-visualizer](/Users/linxiansheng/.codex/skills/dvt-exploded-model-visualizer/SKILL.md)：基于真实 STEP/装配模型制作爆炸、透视及结构评审页面。
- [patent-drawing-dwg-cleanup](/Users/linxiansheng/.codex/skills/patent-drawing-dwg-cleanup/SKILL.md)：从 CAD/线稿生成或清理可编辑专利附图；DWG 转换和审查仍受实际可用工具约束。

本次只检查这些已有技能的范围，没有执行其交付流程。它们适合接在工程 CAD 之后。

## 5. Mac 调用入口与版本策略

下面是后续安装时可采用的入口，**本次没有执行注册/安装命令**。已在本地验证 `codex mcp add --help` 的格式，并核对 [官方 MCP 文档](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)。注册服务器、安装软件内插件、验证连接，是三个独立步骤。

### KiCad / Konnect

1. 从官方仓库 [v0.11.1 发布页](https://github.com/mixelpixx/Konnect/releases/tag/v0.11.1) 选择 macOS PCM 包，在 KiCad 的 Plugin and Content Manager 中从文件安装；也可选 arm64 独立程序。
2. 核对安装后可执行文件的真实路径。以下 `/absolute/path/to/konnect` 是占位符，必须替换。
3. 按所选版本说明启用 KiCad API，打开专用测试 PCB，并确认 CLI 路径。
4. 再注册 MCP 与配套 Skill：

```bash
codex mcp add konnect -- /absolute/path/to/konnect --client codex
/absolute/path/to/konnect init --client codex
/absolute/path/to/konnect status --client codex
```

上述安装入口来自 [Konnect v0.11.1 README](https://github.com/mixelpixx/Konnect/blob/v0.11.1/README.md)。正式试验时记录服务端路径、版本、软件版本及测试结果；不要只记一个仓库名。

### FreeCAD / neka-nat

先将对应源码版本的 `addon/FreeCADMCP` 安装到 FreeCAD 实际用户工作台目录，重启后选择 MCP Addon，执行 Start RPC Server。上游给出的 Mac 1.1 目录是 `~/Library/Application Support/FreeCAD/v1-1/Mod/`；以软件实际用户数据目录为准。[工作台说明](https://github.com/neka-nat/freecad-mcp#install-addon)

本次 PyPI 查询版本为 **freecad-mcp 0.1.22**，要求外部 Python **≥ 3.12**。这指 MCP 服务端环境；在 FreeCAD 内运行的插件使用 FreeCAD 自己的解释器，两者不要混装。[包元数据](https://pypi.org/project/freecad-mcp/)、[源码依赖](https://github.com/neka-nat/freecad-mcp/blob/main/pyproject.toml)

候选注册形式为：

```bash
codex mcp add freecad -- /opt/homebrew/bin/uvx --python 3.12 --from freecad-mcp==0.1.22 freecad-mcp
```

还要匹配插件与 MCP 服务端版本，并做连接测试；固定 PyPI 版本本身不能替代匹配验证。

### Rhino / RhinoMCP

在 Rhino Package Manager 中搜索 `rhinomcp`，安装后重启 Rhino；在 Rhino 命令行执行 `mcpstart`。本次查询 MCP 包为 **0.3.2**，要求外部 Python **≥ 3.10**。[中文安装说明](https://github.com/jingcheng-chen/rhinomcp/blob/main/README.zh-CN.md)、[包元数据](https://pypi.org/project/rhinomcp/)

```bash
codex mcp add rhino --env RHINO_MCP_HOST=127.0.0.1 -- /opt/homebrew/bin/uvx --from rhinomcp==0.3.2 rhinomcp
```

先只用一个客户端连接。该项目的 Rhino 端桥接默认使用本机回环 TCP，README 说明该连接无鉴权，不适合直接暴露公网。[桥接与配置](https://github.com/jingcheng-chen/rhinomcp#architecture)

## 6. 优先避免的工程与集成坑

| 坑 | 为什么会发生 | 建议做法 |
|---|---|---|
| KiCad 旧版 Python 教程失效 | SWIG `pcbnew` 绑定已弃用，官方计划在 11.0 移除 | 新集成优先 IPC；依赖旧绑定的项目固定在已验证版本，并保留迁移计划。[官方说明](https://dev-docs.kicad.org/en/apis-and-binding/pcbnew/) |
| 误以为 KiCad 10 IPC 可完全无界面运行 | 9/10 的 IPC 需要运行中的 GUI，导出还要使用 CLI | 分开验证 PCB IPC、原理图文件操作与 CLI；不能把其中一个成功当作全部成功。[官方范围](https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/for-addon-developers/) |
| 原理图“看起来接上了”却不导通 | 图形线段、引脚端点和实际网络不一定一致 | 同时验 ERC 与实际 netlist，核查关键引脚网络；不凭截图验收。[Seeed 已知限制](https://github.com/Seeed-Studio/kicad-mcp-server#editing-limitations) |
| GUI 和外部文件编辑互相覆盖 | 原理图文件编辑不一定同步到打开的编辑器 | 明确每一步谁负责保存；文件写入后重新加载核对，避免 GUI 再保存旧状态 |
| FreeCAD 工作台装了却找不到 | 1.0/1.1 用户目录不同，RPC 未启动 | 查询实际目录、重启软件、查看桥接日志；先读取状态再写模型 |
| FreeCAD 操作超时后继续重试 | GUI 运算可能仍在执行，工具层已经超时 | 用 `get_rpc_status` 检查；卡死时先恢复软件和检查已有对象，不重复堆叠命令。[上游故障说明](https://github.com/neka-nat/freecad-mcp#gui-dispatch-timeouts) |
| Rhino Python 版本/API 混用 | 外部 MCP Python 与 Rhino 内部脚本运行时不是同一个概念 | 先探测执行工具实际支持的运行时；查对应 RhinoCommon API，再运行最小样例 |
| 把 rhino3dm 当成完整 Rhino | 文件读写与几何内核运算覆盖不同 | 简单文件操作可用 rhino3dm；依赖完整 Rhino/GH 的工作走 Rhino 插件或适合的平台服务。[McNeel 说明](https://developer.rhino3d.com/en/guides/compute/compute-python-getting-started/) |
| 在 Mac 本地照抄 Rhino.Compute 服务端部署 | 官方 FAQ 当前说明服务端不支持 macOS | 本机优先 Rhino 内插件；若将来部署 Compute，再按官方 Windows/Linux 条件规划。[官方 FAQ](https://developer.rhino3d.com/guides/compute/compute-faq/) |
| 生成了 STEP 就认为仍有全部参数 | 几何交换与原生建模历史是不同交付物 | 同时交付 `.FCStd`、`.3dm`/`.gh`、生成脚本及参数；STEP 用于交接，不代替源文件 |
| Rhino 与 FreeCAD 反复修改同一外壳 | 两边的参数/历史并不会自动合并 | 外观主曲面保留在 Rhino；结构零件保留在 FreeCAD；按版本交换接口几何，避免双向随意覆盖 |
| ERC/DRC 通过即认为产品能用 | 规则检查只验证已表达、已配置的约束 | 补齐数据手册、封装、回流路径、电源、天线、装配、固件和实物测试证据 |

表中未引用软件专属资料的行是本项目建议的工程工作约定，不能理解为已做过本机故障复现。

## 7. 面向你的硬件产品，如何串成全流程

建议把目前单手语音控制器作为后续验证对象，但先做一个小板和简单支架，再扩展到整机。既有 C 键位布局、主壳包络与堆叠假设来自当前项目文件；尺寸冻结仍以白模和工程核查为准。

```mermaid
flowchart TD
    A[需求与验收指标] --> B[器件选型与接口定义]
    A --> C[Rhino / Grasshopper 外形与握持变体]
    B --> D[KiCad 原理图与 PCB]
    B --> E[FreeCAD 内架与装配结构]
    C --> E
    D <--> F[KiCad StepUp 板框与器件机械数据]
    F <--> E
    B --> G[固件与上位机]
    D --> H[打板 / 打印 / 装配]
    E --> H
    G --> H
    H --> I[实测与故障记录]
    I --> B
```

StepUp 上游明确提供 PCB/器件载入、板框推拉、模型位置同步与干涉检查；FreeCAD 官方文档也指出完整数据交换存在差异，不能把此图理解为无损自动同步所有设计语义。[StepUp 功能与视频](https://github.com/easyw/kicadStepUpMod)、[FreeCAD 工作台说明](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/KicadStepUp_Workbench.md)

| 阶段 | AI 可承担的工作 | 每轮保留的证据/文件 |
|---|---|---|
| 需求与方案 | 拆解语音、点击、圈画、供电和连接状态；识别缺失指标 | PRD、验收条件、假设清单 |
| 元器件 | 查数据手册、比较模组、建立引脚/电压/总线映射 | 料号、数据手册版本、原理图符号与封装对应表、BOM |
| 外形与人机 | Rhino/GH 生成握持与键位变体，提取截面和包络 | `.3dm`、`.gh`/脚本、参数表、白模测试记录 |
| 电路与 PCB | 生成/修改原理图和 PCB、检查、导出 | `.kicad_pro/.kicad_sch/.kicad_pcb`、网络表、ERC/DRC 报告 |
| 结构与装配 | 建内架、柱位、支撑、走线和电池空间，检查干涉 | `.FCStd`、STEP、图纸、尺寸与间隙检查记录 |
| 固件与上位机 | 代码、构建、烧录、日志分析、测试脚本 | 引脚映射、源码、构建版本、日志与测试结果 |
| 打样验证 | 生成测试计划、归纳实测、定位失败环节 | 电流/电压/时序实测、装配问题、可靠性与体验记录 |
| 工程发布 | 整理可追踪发布包、检查版本一致性 | Gerber、钻孔、BOM、CPL、CAD、固件、验收清单 |

固件环节无需强求每件事都有 MCP。例如选用 ESP32 系列后，官方 `idf.py` 已能构建、烧录和监视串口，Agent 可以直接调用 CLI；芯片尚未选定时不应先锁死 SDK。[ESP-IDF 官方入口](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/tools/idf-py.html)

建议建立一份跨软件接口表，记录统一单位、坐标原点与轴向、PCB 基准面、板框、孔位、连接器位置/朝向、关键器件最大高度、禁布/净空区和机械版本号。**首次重点验证“一个接口位置改变，PCB 与结构都能更新并复测”**，比一次生成整机更能暴露后续返工点。

## 8. 安装后的四项最小验收

以下都是建议执行的验收任务，**本次尚未执行**。

| 对象 | 最小任务 | 通过条件 |
|---|---|---|
| KiCad | 新建简单低压测试板；放置、连线、移动一个器件；检查并导出 | 项目重新打开正常；网络与预期一致；ERC/DRC 无未解释问题；保存、撤销和导出可复测 |
| FreeCAD | 建一个带孔支架；改变孔距和厚度；重算并导出 STEP | 草图/特征可编辑；几何有效；尺寸回读符合参数；原生文件重开后能再次修改 |
| Rhino | 建参数化截面外形；改一个尺寸；截图、保存、重开 | 修改确实作用于目标对象；保存 `.3dm` 与可重建参数/脚本；单位与测量正确；需要实体时检查闭合 |
| StepUp 往返 | 导入测试 PCB，修改板框/接口位置，再检查两边 | 坐标、朝向、孔位和板厚一致；变更版本可追踪；不存在未解释干涉 |

KiCad 的检查命令格式已从本机 10.0.6 的帮助核对。实际使用时替换占位路径，并先创建报告目录：

```bash
KICAD_CLI='/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
"$KICAD_CLI" sch erc --format json --exit-code-violations \
  -o /absolute/path/to/reports/erc.json /absolute/path/to/board.kicad_sch
"$KICAD_CLI" pcb drc --format json --schematic-parity --refill-zones \
  --exit-code-violations -o /absolute/path/to/reports/drc.json \
  /absolute/path/to/board.kicad_pcb
```

不要通过批量忽略错误或放宽规则制造“通过”。未解决项要具体到对象、来源和处理决定。

可用于后续启动的任务描述：

> 为本机 KiCad 10.0.6、FreeCAD 1.1.3、Rhino 8.34 配置并验证一套 AI 操作链。优先候选为 Konnect、neka-nat/freecad-mcp、jingcheng-chen/rhinomcp 和 KiCad StepUp。先读取各软件实际路径与既有配置，在独立测试文件中依次完成连接、读取、创建、修改、保存重开、尺寸/网络检查和导出；记录服务端/插件版本、运行命令、日志及失败原因。四项最小验收通过后，再将已验证步骤整理为适合这台 Mac 的项目 Skill，并接入当前控制器设计。

## 9. 调研快照与复核边界

下面是本次 GitHub API 返回的主分支快照，便于以后定位文档变化，不代表推荐直接跟踪主分支升级：

| 仓库 | 本次主分支 commit |
|---|---|
| Konnect | `d4d1ddabb71e8b074fc677115993e80a1eb8339d` |
| neka-nat/freecad-mcp | `3da6db5f71a7b74d1b69d295d1ba89233ad622b5` |
| jingcheng-chen/rhinomcp | `a71aeb75c193ad04990e281d52b3cc42df58ed08` |
| blwfish/kicad-mcp | `654d6b70eb2dd6daef6355ac2d86e1c3dca9aeba` |

本机验证范围限于安装版本/路径、Codex CLI 格式、KiCad CLI 版本和 ERC/DRC 参数，以及已有技能文件的范围。未做第三方 MCP 启动、几何建模、工程规则实际检查、CAM、FEM、采购或打样。本报告提供可审查的工具选型与验证路线；整机可制造性和性能需要后续样件与实测闭环。
