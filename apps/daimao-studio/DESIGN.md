# AI品胜手柄工作台 · 设计约定（开发用唯一事实源）

> 版本 1.0.0 · 2026-12-10 · 对应《文稿脚本01》03–09 段与 `docs/engineering/项目档案/20261209-脚本01交互与上位机拆解/上位机功能需求.md`。
> 本文件是前后端并行开发的契约：接口、状态、文件归属以这里为准。改契约先改这里。

## 0. 一句话

「AI品胜手柄」的电脑端上位机：**把人说的话（加上圈出来的位置）翻译成 AI 能执行的任务，派给 AI 工具，结果回到眼前，由人点头。**
全屏网页 + 本机零依赖 Node 服务，真调百炼接口：语音识别 → 大模型翻译 → 生图 / 改图（或把文字投进桌面编程工具）。

## 1. 已实测的接口事实（2026-12-10，用户自己的百炼密钥）

| 能力 | 接口 | 模型（默认） | 实测 |
|---|---|---|---|
| 语音识别 | `POST {base}/api/v1/services/aigc/multimodal-generation/generation`，`input.messages[0].content=[{audio:"data:audio/wav;base64,..."}]`，`parameters.asr_options={language:'zh',enable_itn:true}` | `qwen3-asr-flash` | 200，661 ms，「帮我把背景改成五彩斑斓的黑。」 |
| 翻译（流式） | `POST {base}/compatible-mode/v1/chat/completions`，`stream:true`，`enable_thinking:false` | `qwen3.8-flash`（备选 `qwen-flash` 更快、`qwen-plus`） | 首字 0.67 s，全文 1.5 s |
| 生图（同步） | `POST {base}/api/v1/services/aigc/multimodal-generation/generation`，`input.messages[0].content=[{text}]`，`parameters={n:1,size:'1024*1024',watermark:false,prompt_extend:false}` | `qwen-image-2.0`（备选 `qwen-image-2.0-pro`、`qwen-image-3.0`、`wan2.7-image`、`z-image-turbo`） | 200，1.8 s；结果在 `output.choices[0].message.content[].image`（OSS 临时 URL，**必须马上下载**） |
| 改图（同步） | 同上接口，`content=[{image:"data:image/jpeg;base64,..."},{text}]` | `qwen-image-2.0` | 200，3.7–4.4 s；红线圈选标记法有效（模型按圈改、并去掉红圈） |
| 模型列表 | `GET {base}/compatible-mode/v1/models` | — | 200，197 个模型 |

- `base` 默认 `https://dashscope.aliyuncs.com`，可在设置里改（用户的专属域名也通，但只核实过 models 和 chat）。
- DeepSeek 直连 v1 不做（`deepseek-flash` 流式拿到 0 字）；需要时用百炼托管的 `deepseek-v4.1-flash` 等，走同一个兼容接口。

## 2. 目录与文件归属

```
apps/daimao-studio/
  DESIGN.md                 本文件（主线程维护）
  README.md                 使用手册（主线程最后写）
  package.json              {"type":"module","scripts":{"start":"node server/main.mjs","test":"node --test test/*.test.mjs"}}，engines node>=20，零依赖
  启动AI品胜手柄工作台.command      双击启动（主线程写）
  samples/*.wav             示例语音（已生成，16 kHz 单声道 WAV，macOS Tingting 合成）
  server/                   ← 服务端 Agent 负责
    main.mjs  app.mjs  http-util.mjs  config.mjs  secrets.mjs  store.mjs  translate.mjs
    providers/dashscope.mjs  providers/sse.mjs
    deliver.mjs  osascript.mjs  wav.mjs           （由 11-18 版网页上位机（呆毛-上位机-20261118/1-网页上位机） 改编）
  test/*.test.mjs           ← 服务端 Agent 负责（node:test，全部 mock fetch，不调真实接口）
  tools/e2e-real.mjs        ← 服务端 Agent 负责（真实接口端到端脚本，只在手动运行时调用）
  public/                   ← 前端 Agent 负责
    index.html  css/app.css  js/*.js
```

## 3. 服务端

### 3.1 运行

- `node server/main.mjs [--port 8930] [--open] [--data-dir <dir>]`；只监听 `127.0.0.1`。环境变量 `DAIMAO_PORT`、`DAIMAO_HOME` 同效。
- 数据目录默认 `~/.daimao-studio/`：`config.json`、`sessions/<id>.json`、`images/<versionId>.<png|jpg>`、`logs/YYYY-MM-DD.log`。目录权限 0700，配置文件 0600。
- `--open`：服务起来后用 Chrome 应用模式打开（`open -na "Google Chrome" --args --app=<url> --start-fullscreen`），没有 Chrome 就 `open <url>`。端口被占且是本应用在跑（`GET /api/state` 有 `app:'daimao-studio'`）就直接打开不再起服务。

### 3.2 安全底线

- 只听 127.0.0.1；所有 `/api/*` 校验 `Host` 是 `127.0.0.1:<port>` 或 `localhost:<port>`（防 DNS 重绑定）；非 GET 请求若带 `Origin`，必须与 Host 同源，否则 403（防别的网页借浏览器打本机接口——`/api/deliver` 会模拟键盘）。
- 密钥只存 macOS 钥匙串（service `daimao-studio`，account `DASHSCOPE_API_KEY`），读取顺序：本应用钥匙串 → 环境变量 `DASHSCOPE_API_KEY`。**任何接口、日志、错误信息都不回显密钥**；对外只给 `{has, source, last4}`。日志写盘前把 `sk-[A-Za-z0-9_-]{8,}` 替换成 `sk-***`。
- 请求体上限 32 MB；静态文件路径做规范化，禁止 `..` 越界。

### 3.3 配置（`config.mjs`，读盘先 normalize，坏值回默认并记 issues）

```js
{
  version: 1,
  provider: { baseUrl: 'https://dashscope.aliyuncs.com' },
  models: { translate: 'qwen3.8-flash', image: 'qwen-image-2.0', edit: 'qwen-image-2.0', asr: 'qwen3-asr-flash' },
  image: { size: '1024*1024', strictLasso: false },          // size 白名单见 3.6
  asr: { language: 'zh', hotwords: 'AI品胜手柄, 品胜, 五彩斑斓的黑, 生图软件, 提示词, 圈选, Claude Code, Cursor, Codex' },
  brief: '',                                                  // 当前作品说明（可空），翻译时作为背景
  stage: 1,                                                   // 当前剧情档位 1–5
  confirmApply: { '1': false, '2': false, '3': true, '4': true, '5': true },   // 应用前确认
  tools: [ /* 见 3.4 */ ],
  defaultImageTool: 'image-api',
  defaultCodeTool: 'claude-code',
  keys: {                                                     // KeyboardEvent.code，可多绑
    talk: ['Space', 'KeyV'], execute: ['Enter', 'NumpadEnter'], cancel: ['Escape', 'KeyS'],
    lasso: ['KeyL'], cycle: ['KeyR'], compare: ['KeyC'],
  },
  handle: { V: 'talk', L: 'execute-or-lasso', R: 'cycle', S: 'cancel', claimMic: false },
  audio: { deviceId: '', preferBoardMic: true, boardMicNames: ['Held-key microphone', 'AI KEY Mic POC'] },
  ui: { recordingMode: false, showCues: true, fontScale: 1 },
}
```

`PUT /api/config` 接受**部分**对象，深合并后 normalize 再原子写盘（tmp + rename）。

### 3.4 派活工具

```js
{ id: 'image-api', name: '我的生图软件', kind: 'image-api', note: '百炼 qwen-image，结果回到工作台', enabled: true }
{ id: 'claude-code', name: 'Claude Code', kind: 'desktop', aliases: ['claude','克劳德'], app: { bundleId: 'com.apple.Terminal', name: '终端' }, launch: { command: 'claude', workdir: '', newWindow: true }, send: 'return', enabled: true }
{ id: 'cursor', name: 'Cursor', kind: 'desktop', aliases: ['cursor','光标'], app: { bundleId: 'com.todesktop.230313mzl4w4u92', name: 'Cursor' }, launch: { command: '', workdir: '', newWindow: false }, send: 'return', enabled: true }
{ id: 'frontmost', name: '当前窗口', kind: 'desktop', aliases: ['前台'], app: {}, launch: {}, send: 'none', enabled: true }
```

`kind:'desktop'` 走 `deliver.mjs`（切前台 → 剪贴板粘贴 → 按 send 回车，动态文本全走 osascript argv）。`image-api` 由前端调 `/api/generate` 或 `/api/edit`。

### 3.5 接口（全部 JSON；错误统一 `{ok:false, error:{message, kind, step?}}` + 合适的 HTTP 码；message 一律中文大白话）

| 方法 路径 | 请求 | 响应 |
|---|---|---|
| GET `/api/state` | — | `{ok, app:'daimao-studio', version, config, issues, keys:{dashscope:{has,source,last4}}, session, platform:'darwin', dataDir}` |
| PUT `/api/config` | 部分 config | `{ok, config, issues}` |
| POST `/api/keys` | `{key}` | 存钥匙串并立刻用 `GET /models` 试一次 → `{ok, keys, check:{ok, ms, error?}}` |
| DELETE `/api/keys` | — | `{ok, keys}` |
| GET `/api/keys/sources` | — | 本机可导入的来源（**只给变量名和 last4**）：环境变量、旧版钥匙串 `voice-coding-bailian`/`DASHSCOPE_API_KEY`、`~/.config/*/*.env` 与 `~/.env` 里含 `DASHSCOPE_API_KEY=` 的文件。`{ok, sources:[{id, label, path?, last4}]}` |
| POST `/api/keys/import` | `{sourceId}` 或 `{text}`（粘贴 / 选择的 .env 文本） | 解析出 `DASHSCOPE_API_KEY`（支持 `export`、引号、注释），存钥匙串并试连 → `{ok, keys, check}` |
| POST `/api/check` | — | 逐项自检：`{ok, results:{key, models, translate, image, edit, asr}}`，每项 `{ok, ms, model, detail}`；models 列表里找不到所配模型就标出来；translate 真跑 1 句（几分钱以内）；image/edit/asr 只核对模型在列表里，不花钱 |
| GET `/api/models` | — | `{ok, chat:[...], image:[...], asr:[...]}`（按名字规则分组，缓存 10 分钟） |
| POST `/api/asr` | `{wavBase64}` 或 `{pcmBase64, sampleRate}` | `{ok, text, ms, audioMs, model}`；空识别 → kind `empty` |
| POST `/api/translate` | `{utterance, stage, lasso?:{bbox:{x,y,w,h}(0–1), area(0–1)}, baseVersionId?}` | **SSE**（见 3.7） |
| POST `/api/generate` | `{prompt, utterance?, tag?}` | `{ok, version}` 并把它设为会话最新版本（不改 currentId） |
| POST `/api/edit` | `{baseVersionId, instruction, utterance?, markedImage?: dataURL, lasso?:{bbox, area}}` | `{ok, version}`；有 markedImage 就用它当输入图，否则读 baseVersionId 的原图 |
| POST `/api/import-image` | `{dataUrl, name?}` | 把用户拖进来的图存成一版 `kind:'import'` 并设为 current → `{ok, version, session}` |
| POST `/api/session/current` | `{versionId}` | 采用 / 撤销都靠它 → `{ok, session}` |
| POST `/api/session/new` | — | `{ok, session}` |
| GET `/api/sessions` | — | 最近 50 个会话摘要 `{id, createdAt, updatedAt, versions, cover}` |
| POST `/api/session/open` | `{id}` | 切换到该会话 → `{ok, session}` |
| POST `/api/deliver` | `{toolId, text, send?}` | `{ok, steps, dryRun}`（`DAIMAO_DRY_RUN=1` 时只算步骤） |
| GET `/api/log` | `?after=seq` | `{ok, entries:[{seq, ts, level, text}]}` |
| GET `/files/<name>` | — | 图片原样返回（`Cache-Control: private, max-age=31536000, immutable`） |
| GET `/samples/<name>.wav` | — | 示例语音 |
| 其余 GET | — | `public/` 静态文件，`/` → `index.html` |

**session 结构**（`store.mjs`，每次改动原子写 `sessions/<id>.json`；启动时打开最近一次会话，没有就新建）：

```js
{ id, createdAt, updatedAt, currentId: null | versionId,
  versions: [{ id, parentId, kind: 'generate'|'edit'|'import', prompt, utterance, tag, model, ms,
               createdAt, url: '/files/<id>.png', width, height, lasso: null | {bbox, area} }],
  turns: [{ ts, utterance, tag, text }] }   // 最近 20 轮，给翻译做上下文
```

### 3.6 生图 / 改图细节（`providers/dashscope.mjs`）

- 统一 `multimodalGenerate({baseUrl, apiKey, model, content, parameters, timeoutMs, signal})`，返回 `{imageUrl, usage, requestId, ms}`；拿到 URL 立即下载成 Buffer（URL 会过期），`store` 存盘，宽高从 PNG/JPEG 头读。
- 生图 parameters：`{n:1, size, watermark:false, prompt_extend:false}`；size 白名单 `1024*1024`（默认）、`1328*1328`、`1664*928`（横 16:9）、`928*1664`（竖）。研究结果回来后可能修正白名单。
- 改图 parameters：`{n:1, watermark:false, prompt_extend:false}`。
- 圈选改图的最终指令（服务端拼）：
  `图中红色线圈出的区域就是要修改的位置。${instruction}。只改动红圈内的对象，红圈以外的内容保持原样；输出图片里不要出现红色圈线。`
  无圈选：`${instruction}。没提到的部分保持原样。`
- 错误映射：401/403 → `auth`「百炼密钥无效或没有这个模型的权限」；429 → `rate`「被限流了，等几秒再试」；`DataInspectionFailed` / 内容审核 → `moderation`「内容被安全审核拦下，换个说法试试」；超时 → `timeout`；网络 → `network`；其他 4xx → `request`（带 code）；5xx → `server`（重试 1 次）。
- 超时：生图 / 改图 120 s，ASR 45 s，翻译首字 15 s。

### 3.7 翻译（`translate.mjs`，脚本 03 段「人类迷惑发言翻译官」）

SSE 事件（`Content-Type: text/event-stream`，每条 `event: <name>\ndata: <json>\n\n`）：

| event | data |
|---|---|
| `tag` | `{tag}`，tag ∈ `生成` `修改` `派活` `编程` `反问`（模型第一行；解析不出时按有无作品图兜底：有图→修改，无图→生成） |
| `delta` | `{text}`（第一行标签之后的正文增量） |
| `done` | `{tag, text, ms, firstMs, model, target?, targetSaid?, retried?}`；`派活` 时 `target` 是匹配到的工具 id（按工具 name/aliases 在正文和原话里找，找不到用 defaultImageTool）；`编程` 只在原话里找桌面工具，找不到用 defaultCodeTool。`targetSaid=true` 表示原话里点名了它：前端按点名的派；为 false 时前端优先用「派给」下拉框里手选的目标 |
| `error` | `{message, kind}` |

客户端断开时中止上游请求。翻译结束后把这一轮写进 `session.turns`。

标签纠偏（服务端，实测后补）：
- 第 1 档（翻译官）不看画面：`【当前作品】` 一律写「无」，提示词是拿去别的工具用的。
- 没有作品图时模型给了 `修改` → 改成 `生成`（「改成」两个字容易误导模型）。
- 有圈选、有作品图，模型仍给 `反问` → 这次输出不发给前端，中断后在对话末尾追加一句纠正说明（「用户已经圈选了区域……按[修改]输出」）重翻一次；`done` 带 `retried: true`。
- `【当前作品】` 为「无」时写成「无（还没有作品图：画面类需求一律按[生成]写成完整的生图提示词）」。

系统提示词（照抄，可微调措辞但不改规则）：

```
你是「AI品胜手柄」里的「人类迷惑发言翻译官」。用户用口语提需求，常常模糊、夸张、自相矛盾，例如「五彩斑斓的黑」「低调地炸一下」「简单一点但要有设计感」「再高级一点」。你的工作是把它翻译成 AI 工具能直接执行的指令。

先判断这句话属于哪一类。第一行只输出一个标签（带方括号），第二行起输出正文，不要任何客套话、不要解释、不要 Markdown 列表：
[生成] 要一张新图。当前没有作品图时，所有画面需求都归这一类。正文是一段完整的中文生图提示词：主体、背景、构图、光线、色彩、材质、风格、氛围，80～160 字。把模糊词翻译成具体、看得见的描述，保留用户原意里的硬约束（例如「黑」必须是主色调）。画面本身就是作品：满幅构图，不要写成贴在墙上的海报、相框、样机或展示照，除非用户明确要这种效果。
[修改] 在当前作品图上改。正文是一条改图指令，讲清三件事：改哪里、改成什么样、哪些保持不变，40～120 字。用户圈选了区域时，用「圈选区域内的……」指代，不去猜圈外；用户说「整体」或没指明位置时，针对整张图。
[派活] 用户只是让你把刚才的提示词或结果交给某个工具去执行，例如「把刚才的提示词交给我设置的生图软件，生成一张图」。正文只写一行：要交给的工具名（用户没说就写「默认生图工具」）。
[编程] 写代码、改程序、跑命令一类的需求。正文是一段清楚的编程任务说明，交给编程 Agent 执行。任务要用到作品图时，写明【作品文件】里给出的目录和文件名，不要假设图在当前目录。
[反问] 用户说了「这里」「这个」「那块」之类的指代，但【圈选】是「无」、上下文也看不出指什么。【圈选】是「有」时，这些指代就是圈选区域，一律按[修改]写，不要反问。正文用一句俏皮又礼貌的话反问，例如：请问您说的「这里」具体是哪里？先圈出来，我马上改。

「我再简单补充两句」「再……一点」这类话，默认是在当前作品的上一版基础上继续改。
```

用户消息（服务端按 session 和请求拼）：

```
【剧情档位】第 N 档
【作品说明】<brief 或「无」>
【当前作品】有（v<序号>），它的提示词：<prompt> ／ 无
【圈选】有：在画面<左上/正上/右上/左侧/中间/右侧/左下/正下/右下>，x <a>%–<b>%，y <c>%–<d>%，约占画面 <e>% ／ 无
【最近几轮】1. 原话：… → <tag>：…（最多 4 轮）
【作品文件】<数据目录>/images，家目录写成 ~（v1=<文件名>，…，最近 12 版；会话里没有版本时整行省略。提示词会逐字上屏，录屏时不能露出用户名）
【这句原话】<utterance>
```

## 4. 前端

### 4.1 技术

纯 ES modules，无构建、无外部依赖、无 CDN（离线可用）；Chrome 桌面版为准。中文界面。设计稿 1920×1080，全部尺寸随视口缩放（`clamp()` / `vw`），1280×720 也不挤。

### 4.2 视觉语言（沿用灵动岛 POC，录屏友好）

暖黑舞台 `--stage:#0e0d0c` `--stage2:#171513`，文字 `--ink:#f3efe7` `--ink2:#b9b1a5` `--ink3:#7c746a`，主强调金 `--gold:#f2b33d` `--gold2:#ffd27a`，辅助 `--coral:#ff7a59`（错误/取消）`--mint:#5fd3b5`（完成）；弹簧缓动 `cubic-bezier(.2,1.25,.32,1)`。标题字 `"Avenir Next","PingFang SC"`，正文 `"PingFang SC"`，等宽 `"SF Mono",Menlo`。大字、高对比、留白足，镜头拍屏幕也看得清。不要通用模板感：有品牌记号（一根金色「呆毛」弧线）、有质感的卡片描边与微光。

### 4.3 布局

```
┌ 顶栏 ─ 呆毛记号 + 「AI品胜手柄工作台」 │ 档位条 [1 翻译官][2 派活][3 双键][4 圈选][5 手柄] │ 麦克风● 百炼● 手柄○ │ ⚙ ⛶ ┐
│                               ⌒ 灵动岛 HUD（顶部居中，浮在内容上）                                  │
├─────────────── 左：翻译区 ───────────────┬──────────────── 右：画布 ────────────────┤
│ 人类原话（大字，引号）                      │ 当前作品图（contain 居中）                    │
│ ───────────                              │ 圈选层（canvas，金色描边+微光+半透明填充）      │
│ AI 提示词（标签徽章 + 逐字流式 + 光标）      │ 候选横幅：「新版本 v3 · 执行键采用 · 取消键退回 · 按住 C 看原图」 │
│ 派给：我的生图软件 ▾   [复制] [派活 ▶]      │ 版本条：v1 v2 v3 …（点选回看，当前版本金框）    │
├──────────────────────────────────────────┴───────────────────────────────────────┤
│ 任务流程：听 ● 0.7s → 译 ● 1.5s → 派 ● 我的生图软件 → 做 ● 2.1s → 采用 ●            │
│ 按键提示（随档位）                                    提词卡（可点，点了就当成这句话跑一遍）│
└──────────────────────────────────────────────────────────────────────────────────┘
```

- **档位 1** 只有左右分屏：左「人类原话」，右「AI 提示词」（脚本镜 28），没有画布；按钮只有「复制」，执行键＝复制。
- **档位 2–5**：如上图。
- 没有作品图时画布显示空状态：「说一句话，生成第一张图」+ 「拖入一张图当作品」。支持拖拽 / 选择图片 → `/api/import-image`。
- 「也可以打字」输入框放在原话卡底部（录屏模式隐藏），回车＝当成一句话跑。
- 设置抽屉（右侧滑出）：连接与密钥（导入来源列表、粘贴密钥、选择 .env 文件、自检）、模型、派活工具（改名「我的生图软件」、增删桌面工具）、按键（点一下再按键即可绑定）、手柄（WebHID 连接、四键动作、接管麦克风开关）、麦克风（设备选择、手柄麦优先）、画面（尺寸、严格只改圈内）、演示（应用前确认按档位、录屏模式、提词、字号）、预跑（用 samples 里的示例语音跑整条链路）、日志、历史会话。
- 首次没有密钥：全屏欢迎页「导入百炼密钥」，列出 `/api/keys/sources` 的发现，一键导入；或粘贴 / 选文件；成功后自检并进入工作台。
- 全屏：⛶ 按钮和 `F` 键（Fullscreen API）。

### 4.4 剧情档位

| 档 | 片段 | 开放的能力 | 默认派活 | 应用前确认 | 提词卡（点了就跑） |
|---|---|---|---|---|---|
| 1 翻译官 | 03 第一次造物 镜26–30 | 说/打字 → 翻译分屏 → 复制 | 不能派活（遇到「派活」标签提示「第一次造物还不会派活：复制、切窗口、粘贴吧」） | — | 帮我把背景改成五彩斑斓的黑／简单一点，但要有设计感／低调地炸一下 |
| 2 派活 | 04 第二次造物 镜33–36 | + 派活、画布、版本 | **翻译完自动派活**；「派活」标签用上一条提示词 | 否 | 帮我把背景改成五彩斑斓的黑／把刚才的提示词交给我设置的生图软件，生成一张图 |
| 3 双键 | 05 第三次造物 镜44–47 | 输入键说、执行键派（发送前确认） | 否，等执行键（「派活」标签例外：语音指令本身就是确认） | 是 | 来一张发布会主视觉，科技感再强一点，来点宇宙大爆炸的感觉／但是不要太复杂，低调地炸一下 |
| 4 圈选 | 06 第四次造物 镜48–54 | + 鼠标圈选 | 同 3 | 是 | 我再简单补充两句，整体不错，再高级一点就好了／就这里啊（没圈 → 反问彩蛋）／（先圈）把这个放大一点 |
| 5 手柄 | 09 镜76–79 | 全部 + 手柄 WebHID + 编程投递 | 同 3 | 是 | （先圈）把这个放大一点／让 Claude Code 写个脚本，把这些版本图批量导出成 1080p |

提词卡下方小字标注出处（如「镜27」），录屏模式默认隐藏，`T` 键切换。

### 4.5 状态机（`js/flow.js` 唯一写状态的地方）

`phase`：`idle` → `listening` → `transcribing` → `translating` → `ready`（有提示词待派）→ `dispatching` → `candidate`（有待采用结果）/ `idle`；任一步失败 → `error`（显示在流程条对应节点，3 秒后回 `ready` 或 `idle`）。

动作（键盘 / 手柄 / 屏幕按钮最终都调这些）：

- `talkDown()`：正在圈选 → 忽略并在 HUD 提示「圈完再说」（9 月定的「圈画与说话互斥」）；`dispatching` → 提示「AI 正在干活，稍等」；否则开始录音（中止进行中的翻译）。
- `talkUp()`：停录 → `/api/asr` → 原话上屏 → `runUtterance(text)`。
- `runUtterance(text)`（提词卡、打字也走这里）：`/api/translate` 流式上屏 → `ready` → 按档位决定是否自动 `dispatch()`；`反问` 只显示，不派。
- `execute()`：`candidate` → 采用；`ready` 且档位 ≥ 2 → `dispatch()`；档位 1 → 复制提示词。
- `dispatch()`：目标是桌面工具或标签为 `编程` → `/api/deliver`；`生成` → `/api/generate`；`修改` → 有作品图才改（有圈选就先在前端把红线画进当前图导出 JPEG 0.92，作为 `markedImage`），没有作品图就改走生成；`派活` → 用上一条「生成/修改」提示词重走一遍。结果版本：本档需要应用前确认 → `candidate`，否则直接 `/api/session/current` 采用并提示「已更新到 vN · 取消键可撤销」。
- `cancel()`，按顺序只做第一件成立的事：正在录音 → 丢弃；正在预跑 → 停下预跑（同时中止当前这一步，被中止的那句不算跑通）；正在翻译/派活 → 中止请求；有圈选 → 清掉圈；有候选 → 退回（保留在版本条里、变暗）；有未派的提示词 → 清空；否则 → 撤销到上一版（current 指向 parent），HUD 提示。
- 忙碌守卫（`BUSY_PHASES` = 在听 / 听懂中 / 翻译中 / 派活中）：这期间采用、退回、导入图、换会话、切档一律拦下并在 HUD 说明原因，只有取消键能打断；说话键、提词卡、打字可以顶掉正在听和正在翻译的那句（走和取消键同一条收尾路径）。派活结果回来时会话已经换了 → 丢弃结果，不塞进新会话。
- 没有画布的档（第 1 档）里，残留的候选和回看不算数：回车是复制、Esc 不碰候选；切回有画布的档再恢复。
- 「再派一次」：上一次派活的底图和圈会记下来；没在回看、也没画新圈时，沿用原底图和原圈再改一版，不拿刚出的候选当底图。
- 横幅和 HUD 上的键帽按 `executeStep()` / `cancelStep()` 的真实返回值来画，回车和 Esc 实际做什么就写什么。
- `cycleTarget()`：在启用的工具之间轮换「派给」目标。
- `compare(down)`：按住时画布显示上一版（候选时显示当前版）。
- 严格圈选（`image.strictLasso`）：结果回来后前端把新图按圈选蒙版（外扩 12 px、羽化 16 px）贴回旧图，只换圈内；默认关。

### 4.6 输入映射（`js/input.js`）

- 键盘：按 `config.keys` 的 `KeyboardEvent.code` 匹配；焦点在输入框时只认 `Escape`；`talk` / `lasso` / `compare` 是按住型（keydown 开始、keyup 结束，忽略 repeat）。`Digit1`–`Digit5` 切档，`KeyF` 全屏，`KeyT` 提词，`Comma` 设置。
- 修饰键：带 ⌘ 的组合一律留给浏览器；按着 ⌃/⌥ 时只认「按键设置」里绑定的动作键（固定键带修饰键不管）。修饰键可以单独绑成动作键（如右 Option＝说话）；双键道具发 ⌃⌥Y 这类组合时，录键记成 Y。录键时按 Esc＝取消录键；给「取消」录键时 Esc 就绑 Esc。一个动作最多绑 6 个键。录键途中切分区＝放弃这次录键。
- 焦点停在「派给」下拉框上时：方向键、Tab 等归下拉框；命中动作键或固定键时先失焦再照常处理（选完也会自动失焦）。
- 手柄（WebHID，复用 `11-18 版网页上位机 aikey-frames.js` 与 `controller.js`）：过滤器 `{vendorId:0xcafe, productId:0x4031, usagePage:0xff00, usage:1}`；按 `config.handle` 把 V/L/R/S 的按下/松开翻译成动作。`execute-or-lasso`：按下 450 ms 内松开＝`execute()`，超过 450 ms＝圈选（按住期间指针移动即画圈，松开收圈）。手柄同时是 HID 鼠标，L 也是鼠标左键，所以在画布上「按住 L 拖动」本来就能画圈，两条路径要去重。
- 接管手柄麦克风（`handle.claimMic`，默认关）：开了才 `claim()`，说话时 `record(true/false)`；接管期间手柄不能当鼠标——界面要写明。
- 有手柄键按着时不发 CLAIM：固件在 CLAIM 时把按着的键记进 blocked，上报帧里这个键变成 0，主机会看到一个假的「松开」。这时记成「待接管」，手柄键全部松开后再补发（`claimHandleMic(true)` 立即返回 false，结果从 `onHandleState` 通知）。接管掉了时（固件收回、回前台没接上），第 5 档这一句按住 V 用系统默认麦照常录完，松手收音后再重新接管，页面在后台时不发；下一句才走手柄麦。
- 手柄当鼠标用（没接管）而工作台没焦点（在后台、或别的应用在前台）时，手柄 L / R 按下不算数（它们兼做鼠标左右键，多半是在终端、Finder 里点鼠标；否则可能付费派活或往终端再粘贴一次）；V、S 不是鼠标键，照常处理——投递后终端在前台，也能按住 V 说下一句、按 S 取消。已接管时手柄不是鼠标，全部照常。
- 页面上的大「按住说话」按钮（档 1–2 显示，档 3–5 收起到角落）。
- 标准游戏手柄（Gamepad API）作为备用：A＝说话（按住）、B＝取消、X＝圈选（按住）、Y＝执行、RB＝切目标。

### 4.7 录音（`js/recorder.js`，改编自 11-18 版网页上位机（呆毛-上位机-20261118/1-网页上位机））

`getUserMedia({audio:{deviceId, echoCancellation:false, noiseSuppression:false, autoGainControl:false, channelCount:1}})` → 16 kHz → PCM16 WAV → `/api/asr {wavBase64}`。设备：设置里选的 → 若 `preferBoardMic` 且开了「接管手柄麦」（`handle.claimMic`）且存在名字匹配 `boardMicNames` 的设备就用它 → 系统默认。量产固件的「Held-key microphone」是闸门型麦：固件只在 HOST 已接管、收到 RECORD、并且手柄 V 按住时才放音，其余时间送静音，所以它只在第 5 档、已接管、`handleRecord(true)` 回 OK 时才会被选上（POC 的「AI KEY Mic POC」不受此限）。按住不足 0.35 s 视为误触，不发识别；录音峰值 < 0.002 视为静音，不发识别，直接提示「录到的是静音」和怎么换麦。录音时 HUD 显示实时电平波形。

### 4.8 圈选（`js/lasso.js`）

覆盖在画布图片上的 canvas；坐标一律存成相对图片的 0–1。`begin(x,y)` / `extend(x,y)` / `end()` → 自动闭合，点数 < 8 或面积 < 0.3% 视为误触。笔画外框长边不到图片的 3%（`BEGIN_MIN_EXTENT`）时还不算「开始圈」：手柄 L 短按时陀螺仪光标的抖动不会弹「圈太小了」。提供 `bbox()`、`area()`、`markedImage(img) → dataURL`（原图 + 红色 `#ff2828` 线宽 = 图宽 0.8% 的闭合曲线）、`maskCanvas(w,h)`。显示：金色描边 + 流动虚线 + 10% 金色填充 + 外发光；收圈时一次弹性动画。说话时圈保留（脚本镜 54 要拍到「指着哪」）。

### 4.9 灵动岛 HUD（`js/hud.js`）

顶部居中胶囊，状态：待命「AI品胜手柄 · 待命」/ 在听（电平波形）/ 听懂中 / 翻译中 / 派给 XX / 完成 2.1 s / 出错（珊瑚色）。按键时弹出键帽（「输入键」「执行键」「V」「L 长按·圈选」等）0.8 s。

### 4.10 录屏模式

`ui.recordingMode`：字号 ×1.15，隐藏设置按钮、打字框、日志、提词卡（除非手动 `T`），隐藏所有密钥信息；HUD 与流程条保留。

### 4.11 前端模块接口（两位前端开发者并行写，必须严格按这里对接）

**界面侧（UI 开发者）**：`index.html`、`css/app.css`、`js/main.js`（启动、装配）、`js/api.js`（fetch 与 SSE 读取）、`js/flow.js`（状态机，4.5）、`js/view.js`（渲染）、`js/hud.js`、`js/settings.js`（设置抽屉与欢迎页）、`js/cues.js`（档位与提词数据）。

**设备侧（设备开发者）**：`js/recorder.js`、`js/mic.js`、`js/aikey-frames.js`、`js/controller.js`、`js/input.js`、`js/lasso.js`，以及 `test/web-*.test.mjs`（纯逻辑单测，Node 下跑，不依赖 DOM）。

```js
// js/mic.js —— 纯函数
export const DEFAULT_BOARD_MIC_NAMES = ['Held-key microphone', 'AI KEY Mic POC'];
export function isBoardMic(label, names) → boolean
export function pickMic(devices, { deviceId = '', preferBoardMic = true, boardMicNames, gateOpen = true }) → { deviceId: string, label: string, isBoard: boolean }
  // gateOpen=false 时跳过闸门型手柄麦（GATED_BOARD_MIC_NAMES = ['Held-key microphone']）
  // 规则：deviceId 存在于列表 → 用它；否则 preferBoardMic 且有板载麦 → 板载；否则 '' 表示系统默认

// js/recorder.js
export async function listMics({ requestPermission = false } = {}) → MediaDeviceInfo[]（只含 audioinput）
export class Recorder {
  constructor({ onLevel /* (0..1) => void */ } = {})
  get running → boolean
  async start({ deviceId = '' } = {}) → { label, sampleRate }      // 失败抛 Error（中文 message）
  async stop() → null | { wavBase64, durationMs, sampleRate }        // < 350 ms 返回 null
  async cancel() → void
}

// js/lasso.js —— 一个实例绑定画布上方的 <canvas>
export class Lasso {
  constructor(canvas, { onChange /* (lasso) => void */, onBegin, onEnd /* (valid:boolean) */ } = {})
  setImageRect(rect)            // {left, top, width, height}：图片在 canvas 坐标里的实际显示区域（contain 后），点只能落在图内
  setEnabled(on)                // 关掉时不响应指针，也清掉现有圈
  get drawing → boolean         // 正在画
  get hasShape → boolean        // 有闭合的圈
  get points → Array<[nx, ny]>  // 相对图片 0–1
  begin(nx, ny); extend(nx, ny); end() → boolean
  followPointer(on)             // on：从当前指针位置开始画，指针移动即延伸（给「按住圈选键」用）；off：收圈
  clear()
  bbox() → { x, y, w, h }       // 0–1
  area() → number               // 0–1，多边形面积占比
  markedImage(img /* HTMLImageElement, 已加载 */, { quality = 0.92 } = {}) → string  // dataURL(JPEG)，原尺寸，红线 #ff2828
  maskCanvas(width, height, { dilate = 12, feather = 16 } = {}) → HTMLCanvasElement  // 白=圈内
  redraw()                      // 尺寸变化后重画
}
// 自带指针交互：enabled 时在 canvas 上 pointerdown（左键）开始，move 延伸，up 结束；用 setPointerCapture。

// js/input.js
export class InputRouter {
  constructor({ getConfig /* () => config */, actions, onKey /* ({source:'keyboard'|'handle'|'gamepad', key, label, down}) => void */ })
  // actions: { talkDown, talkUp, execute, cancel, lassoDown, lassoUp, cycle, compareDown, compareUp,
  //            setStage(n), toggleFullscreen, toggleCues, openSettings }
  attach(target = window)       // 键盘 + Gamepad 轮询
  detach()
  get handle → { supported, connected, claimed, name, phase, text }
  async connectHandle()         // 必须在用户手势里调用（requestDevice）；也会尝试 navigator.hid.getDevices() 自动重连
  async disconnectHandle()
  async claimHandleMic(on)      // 接管 / 交还
  async handleRecord(on)        // 说话时开关固件麦克风闸门（仅已接管时有效）
  onHandleState(fn)             // 订阅手柄状态变化
}
// 键盘：焦点在 input/textarea/select/contenteditable 时只处理 Escape；按住型动作忽略 e.repeat；匹配用 e.code。
// 手柄 L 的 execute-or-lasso：按下记时，450 ms 到点仍按着 → lassoDown()；松开时若已进入圈选 → lassoUp()，否则 → execute()。
```

`flow.js` 里 `lassoDown()` 调 `lasso.followPointer(true)`，`lassoUp()` 调 `lasso.followPointer(false)`；鼠标直接在画布上拖也能画（Lasso 自带）。两条路径同一时间只允许一条在画。

## 5. 验收（真实接口）

1. 档 1：说 / 点「帮我把背景改成五彩斑斓的黑」→ 3 秒内右栏出现提示词，意思接近脚本镜 28；执行键＝复制成功。
2. 档 2：先说上一句，再说「把刚才的提示词交给我设置的生图软件，生成一张图」→ 流程条依次亮，出图。
3. 档 3：按住输入键说话，翻译出来后不派；按执行键才派；候选需执行键采用。
4. 档 4：「我再简单补充两句，整体不错，再高级一点就好了」→ 在上一版基础上改；圈住对象说「把这个放大一点」→ 圈内对象变大；没圈说「就这里啊」→ 反问。
5. 档 5：WebHID 连上后 V/L/R/S 生效（无实物时用键盘同名键验证）；「让 Claude Code …」→ 投递到终端（`DAIMAO_DRY_RUN=1` 可只看步骤）。
6. 刷新页面后会话、版本、档位都还在；取消键能逐级撤销。
7. 预跑：用 `samples/*.wav` 跑通 识别→翻译→生图→改图，记录各段耗时。

## 6. 不在本应用范围

- 原生「屏幕圈选」浮层 `sharingType = .none` 导致录屏录不到（镜 53/77 若要圈选**任意屏幕内容**）：本应用的画布圈选在网页里，录屏能录到；但圈别的软件窗口仍要改原生程序。
- 手柄光标（陀螺仪鼠标）由固件负责。
