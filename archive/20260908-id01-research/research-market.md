# 2026_09 AI 键盘：替代电脑的手柄与穿戴设备市场调研与市场规划

面向「AI 键盘」（单手握持、语音 + 惯性指向 + 圈画的 AI Agent 控制器）的立项与市场规划 · 资料截止 2026-09-08 · 全部数据来源公开渠道

本报告的三条自律规则：严格区分「已发生的事实」与「机构预测」（预测标〔预测〕，自建估算标〔推算〕）；同一指标不同机构口径冲突时并列给出、不取平均；查不到就写「待核实」，全篇共 20 余处。数据源上剔除自动生成的报告营销站，对二手汇总站点的数字一律标注来源等级。

调研分四条线并行：① 试图替代手机/电脑的 AI 穿戴与手持整机；② 单手输入设备（空中鼠标、演示器、和弦键盘、语音鼠标、空间控制器）；③ 需求侧——语音指挥 AI 编程 Agent 的采用数据；④ 市场规模、中国玩家与认证合规。规划部分基于用户已确认的三个前提：首发用户为 AI 编程开发者，首发市场为海外（Kickstarter → 亚马逊），项目性质为个人/独立项目而非品胜内部立项。

---

## 一、核心结论（按对决策的影响力排序）

1. **「一个设备替代电脑全部功能」这条路线在 2024–2026 年全军覆没，「替代电脑的某一种使用姿态」才是被验证的路线。** Humane AI Pin（$699 + 订阅）2025-02 停服、HP 以 1.16 亿美元只买走团队与系统；Rabbit R1 售出约 13 万台但日活仅约 5,000（2024-09），2025 年下半年陷入欠薪罢工；Apple Vision Pro（$3,499）累计约 60 万台，2026-04 报道苹果已停止后续投入；OpenAI × Jony Ive 设备推迟到 2027-02 之后。与之相对，Meta 与 EssilorLuxottica 的智能眼镜 2025 年出货超 700 万副（同比约 +200%），它的定位恰恰是「手机的延伸」而非替代。**AI 键盘必须把自己定义为「替代坐在键鼠前的姿态」，而不是「替代电脑」。**

2. **「按住说话指挥 Agent」这个交互已被头部厂商在软件层验证，但硬件形态仍是空白。** Claude Code 于 2026-03 上线 Voice Mode（`/voice` 命令），机制是按住空格键 push-to-talk、松开转写；OpenAI 于 2026-07 把 GPT-Live 全双工语音接入 Codex 与 ChatGPT 桌面版，并披露 Codex + ChatGPT Work 周活超 1,000 万。检索全网（含中文「AI 编程 手柄」「智能体 遥控器」等关键词）仅找到两个 DIY 同构案例：Hackster.io 上的开源「Vibe Pad」四键盒子（发布日期待核实），以及 V2EX 开发者把 Switch Joy-Con / Apple TV 遥控器改造成 Vokie 语音触发器（2026-08）。加上 YC W26 的 Button Computer（别在衣服上的一键对话）。**没有任何量产商品占住「AI Agent 控制器」这个品类。**

3. **需求基本盘足够大，但真正的目标人群是「重度 Agent 用户」这一小截。** 全球开发者约 2,700 万（Evans Data，待核实口径）；Stack Overflow 2025 调查 84% 在用或计划用 AI 工具、31% 已在用 Agent；GitHub Copilot 付费订阅 470 万（2026-01）；Cursor ARR 约 40 亿美元（2026-05）；Claude Code 年化收入 25 亿美元（2026-05）。按 27M × 31% 〔推算〕约 800 万 Agent 使用者；其中愿为「站着说话」买硬件的，本报告以 1–3% 估算 SAM 约 8–25 万台（产品生命周期），首年 SOM 定 1,500–3,000 台（见第五节）。

4. **单手输入设备的生死规律只有一条：绑定高频真实场景的活，靠「更酷交互」卖的死。** 活着的：Logitech Spotlight（商务演示，$129.99，2026-06 出到第二代）、讯飞 AI 鼠标（中文语音输入，¥400 档，京东天猫品类销冠）、Azeron（硬核游戏定制，累计 13 万用户）、Meta Neural Band（AI 眼镜配套）。死掉或边缘化的：DataHand（2008 停产）、Razer Tartarus（停产无继任）、TapXR（状态待核实）、和弦键盘 CharaChorder X 众筹达成率 1,120% 但仅 1,829 名支持者。**AI 键盘的场景绑定必须写死：站立、大屏、指挥 Agent。**

5. **资本正在流向语音软件层，硬件的护城河只能在形态本身。** Wispr Flow 2026-08 完成 2.8 亿美元 B 轮、估值 20 亿美元，超过本报告所有硬件公司；Elgato Stream Deck 7.4 加入 MCP 支持自称「AI Controller」。语音识别、转写、Agent 能力都会被 Claude Code / Codex / Wispr 标准化并免费化。**AI 键盘不应自建任何语音或 Agent 能力，只做「开放的物理层」：扳机 PTT、拇指左右键、圈画指点、触觉确认，通过 HID + 开放 SDK/MCP 接入所有 Agent。**

6. **定价锚点在 $149–199，早鸟 $119–129；中国市场不宜首发，因为品类锚点是 ¥199–400 的语音鼠标。** 可比价：Spotlight 2 $129.99（无语音）、Stream Deck $119.99、Plaud NotePin $159、Tap Strap 2 约 $200、Mudra Link $200、Twiddler 4 $229、Azeron Cyro $268。讯飞 AI 鼠标主力价 ¥400 出头、咪鼠 S5 ¥199、新科 M9 ¥108——若在中国首发，「AI + 语音 + 输入设备」会被直接对标到百元级鼠标。

7. **Kickstarter 是最匹配的首发渠道，且中国团队在此已成主流。** 2025 年硬件众筹 TOP100 中国项目占近 70%、深圳占约 50%，AI 硬件是最大品类（约 30%）；千万美元级项目从 2024 年 1 个增至 2025 年 7 个。可比小众输入设备的众筹规模：CharaChorder X $112,004 / 1,829 人；MBox DS21（六轴陀螺仪演示器 + 鼠标 + 遥控三合一，$55–79）远超 2,000 美元目标、2026-11 发货。**目标区间定 15–30 万美元、1,500–3,000 台，不做千万级叙事。**

8. **麦克风隐私是本品类的高压线，也是 AI 键盘的天然优势。** Friend 项链 2024 年因「陌生人被监听」的广告引发大规模负面舆论；Bee / Limitless / Plaud 都是「常开录音」形态。AI 键盘的语音只在扳机按住时采集、松开即停、不存音频，**「物理 push-to-talk = 硬件级隐私开关」应作为核心卖点而非合规脚注。**

9. **纯惯性（IMU）光标的精度是最大的技术风险，且不能用 VR 手柄的表现来推定。** Vision Pro 坚持两年「无手柄」后，visionOS 27 发布 74 页第三方体感控制器规范，侧面证明纯手势/纯惯性在精确操作上不够；Meta 从 Touch 手柄走向 EMG 腕带。AI 键盘的交互设计已把「双击扳机居中 / 重设参考姿态」和「圈画而非点选」作为补偿手段，方向正确，但小目标点击、漂移、圈画抖动必须在真实大屏上验证后才能开众筹。

10. **AI 键盘的重量与体积在「悬空手持」这一档里是最重的，这是被低估的风险。** Spotlight 2 实测 125 × 30 × 13.5 mm、52.5 g，MX Ink 29 g，MBox DS21 的手持核心 35 g——这些都是站着举起来用的设备。AI 键盘的首版目标 116 × 52 × 46 mm、100–120 g，包络体积约为 Spotlight 2 的 5 倍、Joy-Con 的 2.7 倍，重量约 2 倍，而姿态要求更苛刻（站立、悬空、单手、长时）。握把型的可比对象（Quest Touch Plus、Azeron Cyro）几乎都在坐姿或手臂有支撑时使用。**建议把 20–30 分钟站立任务筛查提为第一优先验证，并准备 80 g 与 120 g 两档配重白模做对照。**

11. **「AI 键盘」这个名字会把产品锚到错误品类。** 讯飞语音键盘、¥100 级「AI 键盘」在中国电商是廉价品类；英文「AI keyboard」搜索结果全是软件输入法。建议对外品类名用「AI Agent 控制器 / push-to-talk controller for AI agents」，「AI 键盘」仅作内部项目代号。

---

## 二、品类地图：四条「用一个设备替代电脑」的路线

| 路线 | 代表产品（价格 / 发布） | 替代了电脑的什么 | 当前状态（2026-09） | 对 AI 键盘的启示 |
|---|---|---|---|---|
| A. 全新形态 AI 原生整机 | Humane AI Pin（$699 + $24/月，2024-04）；Rabbit R1（$199，2024-04）；OpenAI × io 设备（未发布） | 试图替代显示 + 输入 + 计算 | Humane 2025-02 停服；Rabbit 约 13 万台售出、日活约 5,000、2025 下半年欠薪；io 推迟至 2027-02 后 | 不做通用助理硬件；不自带屏幕、不自带计算 |
| B. 眼镜显示 + 腕带/指环输入 | Meta Ray-Ban Display + Neural Band（$799，2025-09）；Even Realities G2 + R1 指环（2025-11）；Android XR 眼镜（Google/Samsung/XREAL Aura，2026 秋）；Apple 眼镜〔预测 2027 末〕 | 替代「掏手机看通知」与部分输入 | Meta 眼镜 2025 年出货 >700 万副；Display 版售罄、暂停扩区；中国厂商占带显示 AI 眼镜全球 71% 份额（Omdia） | 这是唯一被验证的成功模式：做延伸不做替代；EMG 腕带 3–5 年内可能降维打击手持控制器，需关注 |
| C. 单手输入设备 | Logitech Spotlight 2（$129.99，2026-06）；讯飞 AI 鼠标（¥400 档）；Twiddler 4（$229）；Azeron Cyro（$268）；MX Ink（2024-09）；空中飞鼠（¥30–100 / $15–30） | 替代键鼠的某一种使用姿态 | 场景绑定的活得好，炫技的死；空中飞鼠已是白牌红海 | AI 键盘属于本路线，必须靠场景（站立 + 大屏 + Agent）而非「更快打字」立足 |
| D. 软件层语音 | Wispr Flow（估值 $2B，2026-08）；Claude Code Voice Mode（2026-03）；OpenAI GPT-Live for Codex（2026-07）；Superwhisper；Talon / Serenade（RSI 社区） | 替代打字 | 资本与用户量最集中；官方厂商正快速标准化 | 不与之竞争，做它们的物理入口；护城河只能在硬件形态 |

补充一个边界参考：AI 录音/记忆挂坠（Plaud NotePin $159、Bee $49.99 被亚马逊收购、Limitless、Omi、Friend 2.0 $249）验证了「硬件 + 订阅」模式——Plaud 软件 ARR 破 1 亿美元、累计出货超 200 万台、2026 年目标营收 5 亿美元。但它们全是「常开录音」形态，与 AI 键盘的 push-to-talk 隐私模型相反。

---

## 三、产品形态图鉴（按形态原型分组）

下面按**形态原型**而非市场层级重排，因为对工业设计决策有用的是「它长什么样、多重、怎么握」。每个产品都附官方或权威页面与原始产品图链接；HTML 阅读版内嵌了缩略图，Markdown 版按本库规则只保留链接。凡页面未标注尺寸或重量的，一律写明「未标注」，不做估算。


### A · 手持棒状／笔状：以指向为主，极轻

这一档全部在 30–55 g。它们只承担指向与少量按键，没有麦克风阵列与大电池，是 AI 键盘重量目标最需要对照的一组。

| 产品 | 形态 | 尺寸／重量／价格 | 出处 | 原始产品图 |
|---|---|---|---|---|
| [Logitech Spotlight 2](https://www.logitech.com/en-us/shop/p/spotlight-2-presenter-remote) | 长条棒状，单手拇指操作，顶部力度感应键 + 触觉反馈 | 125 × 30 × 13.5 mm · 52.5 g · $129.99 | [官方页面](https://www.logitech.com/en-us/shop/p/spotlight-2-presenter-remote) | [原图](https://resource.logitech.com/w_544,h_544,ar_1,c_fill,q_auto,f_auto,dpr_1.0/d_transparent.gif/content/dam/logitech/en/products/presenters/spotlight-2-presenter-remote/gallary/spotlight-2-graphite-lifestyle-gallery-2.jpg) |
| [Logitech MX Ink](https://www.logitech.com/en-us/products/vr/mx-ink-mr-stylus.html) | 笔式捏握，压感笔尖 + 压感主键，空中书写圈画 | 长 164 mm · 直径 18.2 mm · 29 g | [官方页面](https://www.logitech.com/en-us/products/vr/mx-ink-mr-stylus.html) | [原图](https://resource.logitech.com/w_692,c_lpad,ar_4:3,q_auto,f_auto,dpr_1.0/d_transparent.gif/content/dam/logitech/en/products/vr/mx-ink-mr-stylus/mx-ink-mr-stylus-01.png?v=1) |
| [MBox DS21](https://www.kickstarter.com/projects/ds21/ds21-modular-ergonomic-mouse-and-handheld-air-mouse) | 模块化：鼠标底座 + 可拆下的手持空中鼠标核心 | 合体 85 g · 手持核心 35 g · $55 早鸟／$79 | [官方页面](https://www.kickstarter.com/projects/ds21/ds21-modular-ergonomic-mouse-and-handheld-air-mouse) | [原图](https://i.kickstarter.com/assets/054/637/537/be5ed88b0f949bc5f0045101849238ee_original.jpg?anim=false&fit=cover&gravity=auto&height=873&origin=ugc&q=92&v=1785748436&width=1552&sig=IYIfN9s3YshhzgetXWFmnBu1V2pmEQH%2B6%2Fp0glQmmnI%3D) |
| [Rii MX3 空中飞鼠](https://www.amazon.com/Rii-Multifunction-Wireless-Keyboard-3-Gsensor/dp/B01CL3ZXGO) | 棒状遥控，正面按键、背面迷你键盘，六轴陀螺仪 | $15–30 · 白牌红海品类 | [官方页面](https://www.amazon.com/Rii-Multifunction-Wireless-Keyboard-3-Gsensor/dp/B01CL3ZXGO) | [原图](https://i5.walmartimages.com/seo/Rii-MX3-Multifunction-2-4G-Fly-Mouse-Mini-Wireless-Keyboard-Infrared-Remote-Control-3-Gyro-3-Gsensor-Google-Android-TV-Box-IPTV-HTPC-Windows-MAC-OS-P_7fb7b638-98c1-4c76-8eb4-ff5d62c7078c.73ff9a0f81a45c8effe5011da9747e6e.jpeg) |

### B · 手持握把型：掌握 + 扳机 — 与 AI 键盘同构

AI 键盘属于这一档。共同点是掌心承重、食指扳机、拇指操作台，代价是体积与重量成倍上升；Touch Plus 与 Cyro 通常在手臂有支撑或坐姿下使用，站立悬空的长时握持没有现成先例。

| 产品 | 形态 | 尺寸／重量／价格 | 出处 | 原始产品图 |
|---|---|---|---|---|
| [Meta Quest Touch Plus](https://www.meta.com/quest/accessories/quest-touch-plus-controller/) | 握把 + 食指扳机 + 独立拇指操作台，squeeze 侧键 | 官方页未标注尺寸重量 | [官方页面](https://www.meta.com/quest/accessories/quest-touch-plus-controller/) | [原图](https://i0.wp.com/www.roadtovr.com/wp-content/uploads/2023/09/Quest-3-14.jpg) |
| [Azeron Cyro](https://azeron.com/collections/cyro) | 3D 打印定制握把，霍尔摇杆 + 30 键，按掌围分档 | 掌围 18–20.5 / 20.5–24 cm 两档 · $268 起 | [官方页面](https://azeron.com/collections/cyro) | [原图](https://azeron.com/cdn/shop/files/fits-in-hand.2ade82cb.jpg?v=1745575615) |
| [Rabbit R1](https://www.rabbit.tech/rabbit-r1) | 掌中方块，屏幕 + 滚轮 + 摄像头，Teenage Engineering 设计 | $199 · 售出约 13 万台 · 日活约 5,000 | [官方页面](https://www.rabbit.tech/rabbit-r1) | [原图](https://www.rabbit.tech/_next/image?url=%2Fmedia%2Fr1%2Fr1_inhand_mobile.webp&w=3840&q=75) |

### C · 单手键盘／和弦：追求完全替代键鼠

这一档验证了「全替代」路线的天花板：产品能活很久，但用户始终是千人到十万人量级的极客与 RSI 群体。

| 产品 | 形态 | 尺寸／重量／价格 | 出处 | 原始产品图 |
|---|---|---|---|---|
| [Twiddler 4](https://www.mytwiddler.com/) | 掌握式和弦键盘 + 光学鼠标，1000+ 可编程和弦 | 官方未标注尺寸重量 · $229 | [官方页面](https://www.mytwiddler.com/) | [原图](https://www.mytwiddler.com/assets/tgimages/on-desk.jpg) |
| [CharaChorder X](https://www.kickstarter.com/projects/charachorder/charachorder-x-type-at-the-speed-of-thought) | 外挂和弦模块，加装于现有键盘 | 单侧外壳 59 × 23.25 × 16.15 mm · 众筹 $112,004 / 1,829 人 | [官方页面](https://www.kickstarter.com/projects/charachorder/charachorder-x-type-at-the-speed-of-thought) | [原图](https://i.kickstarter.com/assets/039/431/321/49a5de7cdb7b8ce9aebd3cb179846d7d_original.jpg?anim=false&fit=cover&gravity=auto&height=873&origin=ugc&q=92&v=1670618618&width=1552&sig=yJQCVCSZPW60YO7NLw2gDxScuvyrnVIGvOziYk7tLjo%3D) |

### D · 穿戴：腕带与指环 — 中长期的替代路径

这一档不需要握持，是 3–5 年内最可能侵蚀手持形态的方向。但目前它们都缺少物理扳机与行程感，「按住说话」的确定性触发仍是手持设备的优势。

| 产品 | 形态 | 尺寸／重量／价格 | 出处 | 原始产品图 |
|---|---|---|---|---|
| [Meta Neural Band](https://www.meta.com/emerging-tech/emg-wearable-technology/) | sEMG 肌电腕带，捏合／滑动／书写手势，无需摄像头看到手 | Vectran 材质 · IPX7 · 约 18 小时 · 随 $799 套装，不单卖 | [官方页面](https://www.meta.com/emerging-tech/emg-wearable-technology/) | [原图](https://storage.ghost.io/c/2a/2f/2a2f38f0-4b71-407a-9c7e-18a9e2541980/content/images/2025/09/David-wearing-Meta-Neural-Band-black.png) |
| [Mudra Link](https://mudra-band.com/products/mudra-link) | EMG 腕带，Meta Neural Band 的第三方平价替代 | 36 g · 宽 22 mm · 厚 10 mm · $200 | [官方页面](https://mudra-band.com/products/mudra-link) | [原图](https://mudra-band.com/cdn/shop/files/link_01_02B.png?v=1725545131) |
| [TapXR](https://shop.tapwithus.com/products/tapxr-wrist-worn-keyboard-airmouse-controller-for-vr-ar-mr-tablets-pc-laptops-smartwatch-smartphones-tvs-projectors) | 腕带式敲击输入，指节运动传感，兼作空中鼠标 | 腕围 ≥16 cm / <16 cm 两档 · 约 $200 | [官方页面](https://shop.tapwithus.com/products/tapxr-wrist-worn-keyboard-airmouse-controller-for-vr-ar-mr-tablets-pc-laptops-smartwatch-smartphones-tvs-projectors) | [原图](https://shop.tapwithus.com/cdn/shop/files/3d1ced98.jpg?v=1754933849) |
| [Even Realities R1](https://www.evenrealities.com/products/r1) | 控制指环，配 G2 眼镜使用 | 官方未标注尺寸重量 · 2025-11 | [官方页面](https://www.evenrealities.com/products/r1) | [原图](https://cdn.sanity.io/images/wfyhg2qw/production/6a52a20f9920488b3acfce4e7fb13fa99021b8e8-2800x2000.jpg?auto=format&fit=max&q=100&w=1400) |
| [Doublepoint WowMouse](https://www.doublepoint.com/) | 纯软件：复用智能手表传感器，捏合手势控光标 | 免费 App · 无新增硬件 | [官方页面](https://www.doublepoint.com/) | [原图](https://techcrunch.com/wp-content/uploads/2025/01/Doublepoint-WowMouse-for-Apple-Watch-CES-2025-Main-full.jpg?w=680) |

### E · 语音输入鼠标：中国独有、且真正跑通的品类

全球唯一「语音 + 输入设备」成规模销售的形态，也是 AI 键盘在中国上市时会被对标的价格锚点。注意它是坐姿桌面设备，与站立大屏场景并不重叠。

| 产品 | 形态 | 尺寸／重量／价格 | 出处 | 原始产品图 |
|---|---|---|---|---|
| [讯飞智能鼠标 AM50](https://mouse.iflytek.com/) | 鼠标 + 麦克风，语音打字、翻译、接入星火大模型 | 约 ¥399–449 · 京东天猫品类销冠 | [官方页面](https://mouse.iflytek.com/) | [原图](https://doc-fd.zol-img.com.cn/t_s2000x2000/g7/M00/03/0F/ChMkLGcLLVWIKPneAAG6mKBxgFsAAkQBwGI5JIAAbqw322.jpg) |
| [咪鼠 MiMouse S5](https://diy.zol.com.cn/936/9366021.html) | 同类语音鼠标的入门价位款 | ¥199 | [官方页面](https://diy.zol.com.cn/936/9366021.html) | [原图](https://doc-fd.zol-img.com.cn/t_s2000x2000/g7/M00/09/0D/ChMkK2d8uJCIdrKfAAJafW0Ks8EAAnnJgEwjNQAAlqV179.jpg) |

### F · AI 原生设备：成败案例

前两个是「试图替代手机」的反面教材，第三、四个是找到垂直场景后活下来的形态。四者都是常开或半常开录音，与 AI 键盘的物理 push-to-talk 隐私模型相反。

| 产品 | 形态 | 尺寸／重量／价格 | 出处 | 原始产品图 |
|---|---|---|---|---|
| [Humane AI Pin](https://techcrunch.com/2023/06/30/secretive-hardware-startup-humanes-first-product-is-the-ai-pin) | 磁吸胸针 + 激光手掌投影，无屏幕 | $699 + $24/月 · 2025-02 停服 | [官方页面](https://techcrunch.com/2023/06/30/secretive-hardware-startup-humanes-first-product-is-the-ai-pin) | [原图](https://techcrunch.com/wp-content/uploads/2023/06/Humane-Ai-Pin.2023.jpg) |
| [Plaud NotePin](https://www.plaud.ai/products/plaud-notepin) | 胶囊状可穿戴录音笔，硬件 + 订阅 | $159 + 订阅 $8.33–29.99/月 · 出货 >200 万台 | [官方页面](https://www.plaud.ai/products/plaud-notepin) | [原图](https://www.plaud.ai/cdn/shop/files/plaud-notepin-gray-0225.webp?v=1774430287) |
| [Friend 2.0](https://the-gadgeteer.com/2026/07/31/friend-ai-pendant-voice-wearable-249-price/) | AI 陪伴项链，2026-07 重发并加入语音对话 | $249（初代 $99） | [官方页面](https://the-gadgeteer.com/2026/07/31/friend-ai-pendant-voice-wearable-249-price/) | [原图](https://the-gadgeteer.com/wp-content/uploads/2026/07/Friend-AI-Pendant.jpeg) |

### G · AI Agent 触发器：与本项目交互同构，且全部未量产

这一组是需求最直接的证据。四个实体方案里三个是 DIY 或早期创业，唯一在售的 Stream Deck 是坐姿桌面设备、没有语音也没有指点；软件侧的 Claude Code 与 GPT-Live 已经把交互范式立住，缺的正是一个能拿在手里的物理层。

| 产品 | 形态 | 尺寸／重量／价格 | 出处 | 原始产品图 |
|---|---|---|---|---|
| [Vibe Pad](https://www.instructables.com/Vibe-Pad/) | 四键 BLE 盒子：语音激活／提交 prompt／新对话／系统语音输入 | DIY 开源，无零售 | [官方页面](https://www.instructables.com/Vibe-Pad/) | [原图](https://content.instructables.com/FE8/S8UR/MRCQBOD0/FE8S8URMRCQBOD0.jpg?auto=webp&frame=1&width=2100) |
| [Button Computer](https://www.ycombinator.com/companies/button-computer) | 别在衣服上的一键对话按钮，响应约 0.5 秒 | YC W26 · 1 人团队 · 价格未公布 | [官方页面](https://www.ycombinator.com/companies/button-computer) | [原图](https://www.ycombinator.com/media/?type=post&id=98398&key=user_uploads%2F1273646%2F22d485b8-deff-468f-bd83-70b758432e34&variant=large) |
| [Elgato Stream Deck](https://www.elgato.com/us/en/p/stream-deck) | 桌面宏键盘，7.4 起支持 MCP，官方自称 AI Controller | 15 键 · $119.99–149.99 | [官方页面](https://www.elgato.com/us/en/p/stream-deck) | [原图](https://pisces.bbystatic.com/image2/BestBuy_US/images/products/c8f4d14d-7ca4-4b0c-81ef-bc15f0d30e63.jpg;maxHeight=1920;maxWidth=900?format=webp) |
| [Wispr Flow](https://wisprflow.ai/) | 语音听写软件 — 资本正流向软件层的证据 | B 轮 $280M · 估值 $2B（2026-08） | [官方页面](https://wisprflow.ai/) | [原图](https://cdn.prod.website-files.com/682f84b3838c89f8ff7667db/6a551cd6562efd72c43c6dc6_flow-card%20(1).webp) |
| [Switch Joy-Con + Vokie](https://www.v2ex.com/t/1235562) | 开发者把游戏手柄改成 Agent 语音触发器，与本项目几乎完全同构 | V2EX 社区实验 · 2026-08 · 原帖仅有演示视频，无设备实拍 | [官方页面](https://www.v2ex.com/t/1235562) | 无（页面未提供实拍图） |
| [Claude Code Voice Mode](https://code.claude.com/docs/en/voice-dictation) | `/voice` 后按住空格 push-to-talk，松开转写插入 | 官方文档为纯文字页，无配图 | [官方页面](https://code.claude.com/docs/en/voice-dictation) | 无（页面未提供实拍图） |
| [OpenAI GPT-Live](https://openai.com/index/introducing-gpt-live/) | Codex 与 ChatGPT 桌面版的全双工语音 | 2026-07-23 · Codex + ChatGPT Work 周活 >1,000 万 | [官方页面](https://openai.com/index/introducing-gpt-live/) | [原图](https://images.ctfassets.net/kftzwdyauwt9/54glGpDpS58mKdx6Y3GobW/6ea5121851a36b8cf0505a96be2de994/bidi-art-card_16_9__1_.png?w=1600&h=900&fit=fill) |


### 重量与体积对照：AI 键盘在同类中偏重

只列官方或权威页面明确标注的数字，未标注的不填。AI 键盘一行是 design-brief 的首版名义目标，不是实测值。

| 设备 | 尺寸（mm） | 包络体积〔推算〕 | 重量 | 使用姿态 |
|---|---|---|---|---|
| **AI 键盘（本项目目标）** | 116 × 52 × 46 | 约 277 cm³ | 100–120 g | 站立悬空，单手长时握持 |
| Logitech Spotlight 2 | 125 × 30 × 13.5 | 约 51 cm³ | 52.5 g | 站立悬空，间歇按键 |
| Logitech MX Ink | 长 164 · 直径 18.2 | 约 43 cm³ | 29 g | 悬空书写 |
| Nintendo Joy-Con（右） | 102 × 35.9 × 28.4 | 约 104 cm³ | 52.1 g | 多为坐姿、手臂有支撑 |
| MBox DS21 手持核心 | 未标注 | — | 35 g | 站立指向 |
| Mudra Link（腕带对照） | 宽 22 · 厚 10 | — | 36 g | 佩戴，不握持 |
| CharaChorder X（单侧外壳） | 59 × 23.25 × 16.15 | 约 22 cm³ | 未标注 | 桌面外挂 |

包络体积按外接矩形或圆柱粗算，不扣除倒角与收腰，只用于量级比较。结论是：**AI 键盘的包络体积约为 Spotlight 2 的 5 倍、Joy-Con 的 2.7 倍，重量约为两者的 2 倍**，而它要求的却是这几款里最费力的姿态——站立、悬空、单手、长时。这不必然否定 100–120 g 的目标（掌带与配重可以改变力矩感受），但它把「20–30 分钟站立任务筛查」从 design-brief 里的第 4 项优先验证提到了第 1 项。

---

## 四、竞品矩阵（按与 AI 键盘的重叠度分三层）

### 4.1 第一层：交互同构（直接验证需求，但都未量产）

| 产品 | 形态 | 价格 | 输入模态 | 状态 | 与 AI 键盘的关系 |
|---|---|---|---|---|---|
| [Vibe Pad（Gokux，Hackster.io，日期待核实）](https://www.instructables.com/Vibe-Pad/) | 四键 BLE 盒子：语音激活 / 提交 prompt / 新对话 / Windows 语音输入 | DIY，无零售 | 按键 → BLE 键盘协议 | 开源，未商业化 | 检索到的唯一「专为 vibe coding 设计」的实体硬件；证明需求，无指点能力 |
| [Switch Joy-Con / Apple TV 遥控 + Vokie（V2EX 开发者，2026-08）](https://www.v2ex.com/t/1235562) | 消费手柄改造为语音触发器 | 自制 | 物理键触发语音 | 社区实验 | 与 AI 键盘几乎完全同构；目标用户已在自发拼凑 |
| [Button Computer（YC W26）](https://www.ycombinator.com/companies/button-computer) | 别在衣服上的一键对话按钮，响应约 0.5 秒 | 未公布 | 单键 PTT | 1 人团队早期 | 通用语音 AI 入口，不含指点/圈画，非大屏场景 |
| [Claude Code Voice Mode（2026-03）](https://code.claude.com/docs/en/voice-dictation) | 软件：`/voice` 后按住空格 PTT | 免费（是否计额度待官方核实） | 键盘 | 已向 Pro/Max/Team/Enterprise 开放 | 交互范式相同，但绑死在键盘上——AI 键盘就是把这颗空格键搬到手里 |
| [Elgato Stream Deck 7.4 + MCP（2025–2026）](https://www.elgato.com/us/en/p/stream-deck) | 桌面宏键盘，官方重定位「AI Controller」 | $119.99 起 | 按键触发 AI 动作 | 在售 | 坐姿、桌面、无语音无指点；价格锚点参考 |

### 4.2 第二层：输入形态相邻（定价与人体工学参照）

| 产品 | 价格 | 传感 / 模态 | 覆盖的电脑功能 | 销量证据 | 借鉴点 |
|---|---|---|---|---|---|
| [Logitech Spotlight 2（2026-06）](https://www.logitech.com/en-us/shop/p/spotlight-2-presenter-remote) | $129.99 | 惯性 + 力度感应键 + 触觉 | 翻页、数字高亮/放大、指针 | 品牌垄断中高端演示器 | 少控件、视线留在屏幕；触觉反馈做「情绪」功能（引导呼吸） |
| [MBox DS21（Kickstarter，2026）](https://www.kickstarter.com/projects/ds21/ds21-modular-ergonomic-mouse-and-handheld-air-mouse) | $55 早鸟 / $79 | 六轴陀螺仪 + 触控 | 空中鼠标 + 演示器 + 电视遥控 | 远超 $2,000 目标；11 月发货 | 三合一低价挤压单功能演示器；AI 键盘不能只是「带麦的演示器」 |
| [Meta Neural Band（随 Display $799）](https://www.meta.com/emerging-tech/emg-wearable-technology/) | 不单卖 | sEMG 肌电 | 捏合、滑动、书写手势 | 售罄、暂停扩区 | 中长期威胁：无需手持即可输入 |
| [Mudra Link](https://mudra-band.com/products/mudra-link) | $200 | EMG 腕带 | 手势光标 | 在售（Nasdaq: WLDS） | EMG 平价方案已存在 |
| [Doublepoint WowMouse](https://www.doublepoint.com/) | 免费 App | 手表 IMU 手势 | Mac 光标 | 复用现有硬件 | 「不需要新硬件」的反例；但精度与按键数不足以指挥 Agent |
| [Twiddler 4](https://www.mytwiddler.com/) | $229 | 和弦键 + 光学鼠标 | 键盘 + 鼠标全替代 | 四代小众长销 | 单手全替代的上限价格 |
| [Azeron Cyro](https://azeron.com/collections/cyro) | $268 起 | 霍尔摇杆 + 30 键，3D 打印定制 | 单手游戏 | 累计 13 万用户 / 130 国 | 小厂靠定制做出规模；大厂（Razer Tartarus）退出 |
| [Tap Strap 2 / TapXR](https://shop.tapwithus.com/products/tapxr-wrist-worn-keyboard-airmouse-controller-for-vr-ar-mr-tablets-pc-laptops-smartwatch-smartphones-tvs-projectors) | 约 $200 | 指节运动传感 | 可穿戴键盘 + 空中鼠标 | 状态待核实 | 低视觉负担；市场存在感已弱 |
| [CharaChorder X](https://www.kickstarter.com/projects/charachorder/charachorder-x-type-at-the-speed-of-thought) | 众筹 | 和弦模块 | 打字提速 | $112,004 / 1,829 人 | 极客品类的众筹天花板参考 |
| [讯飞 AI 鼠标 AM50 / Pro](https://mouse.iflytek.com/) | 约 ¥400 | 麦克风 + 光学鼠标 | 语音打字、翻译、大模型问答 | 京东天猫品类销冠（2019–2020 口径） | 中国唯一跑通的「语音 + 输入设备」品类；也是中国定价锚点 |
| [咪鼠 S5 / M5 AI；新科 M9；联想语音鼠标](https://diy.zol.com.cn/936/9366021.html) | ¥199 / ¥376 / ¥108 / 待核实 | 同上 | 同上 | 价格战中 | 中国市场入门款已到百元 |
| [空中飞鼠（Rii MX3 等）](https://www.amazon.com/Rii-Multifunction-Wireless-Keyboard-3-Gsensor/dp/B01CL3ZXGO) | $15–30 / ¥30–100 | 六轴陀螺仪 | 电视/机顶盒光标 | 白牌红海 | 惯性指向的成本底线；AI 键盘必须与之拉开明确差距 |

### 4.3 第三层：场景相邻（AI 伴侣 / 记录硬件）

| 产品 | 价格 | 模式 | 状态 | 教训 |
|---|---|---|---|---|
| [Plaud NotePin / NotePin S](https://www.plaud.ai/products/plaud-notepin) | $159 / $179 + 订阅 $8.33–29.99/月 | 常开录音 + AI 摘要 | 软件 ARR >$1 亿，出货 >200 万台 | 「硬件 + 订阅」成立；2025-09 回归中国后价格下探至百元级 |
| Bee | $49.99 | 常开录音手环 | 2025-07 被亚马逊收购 | 巨头用收购补穿戴版图 |
| Limitless | $99–499（版本对应待核实） | 常开录音挂坠 | 在售 | 同上 |
| [Friend 2.0](https://the-gadgeteer.com/2026/07/31/friend-ai-pendant-voice-wearable-249-price/) | $249（初代 $99） | AI 陪伴项链 | 2026-07 重发 | 隐私舆论风险的反面教材 |
| [Rabbit R1](https://www.rabbit.tech/rabbit-r1) | $199 | 掌机 + LAM | 13 万台售出、日活约 5,000 | 发布即缺功能、靠 OTA 补，口碑反噬 |
| [Humane AI Pin](https://techcrunch.com/2023/06/30/secretive-hardware-startup-humanes-first-product-is-the-ai-pin) | $699 + 订阅 | 激光投影胸针 | 已停服 | 定价与体验错位；试图替代手机 |

---

## 五、市场规模：自上而下与自下而上

### 5.1 外围市场（说明品类所处的盘子，不是本产品的可得市场）

| 指标 | 数值 | 来源 / 时间 | 等级 |
|---|---|---|---|
| 全球电脑鼠标市场 | 2026 年约 38.5 亿美元，2030 年 46.9 亿美元〔预测〕 | The Business Research Company | 二手报告 |
| 全球游戏手柄市场 | 2025 年 88.6 亿美元 → 2026 年 95.4 亿美元〔预测〕 | Research and Markets | 二手报告 |
| 中国游戏键鼠市场 | 2024 年 418.8 亿元 | 行业调研（格隆汇转载） | 待核实 |
| 全球 AI 眼镜出货 | 2025 年 870 万台（+322%），2026 年 >1,500 万台〔预测〕 | Omdia，2026-03 | 一手机构 |
| 全球智能眼镜 ASP | 2025 H2 360 美元 | Counterpoint，2026-02 | 一手机构 |
| 全球语音识别市场 | 2026 年 224.9 亿美元〔预测〕 | 二手汇总（Ringly.io） | 低 |
| 演示遥控器 / 空中鼠标专项规模 | 未取得权威当年数字 | — | 待核实 |

### 5.2 需求侧（本产品真正的分母）

| 指标 | 数值 | 来源 / 时间 |
|---|---|---|
| 全球开发者人口 | 约 2,700 万 | Evans Data 2025（口径待核实） |
| 中国程序员数量 | 约 940 万 | CSDN/知乎转载，一手出处待核实 |
| 使用或计划使用 AI 工具的开发者 | 84%；专业开发者 51% 每日使用 | Stack Overflow 2025 Developer Survey |
| 已使用 AI Agent 的开发者 | 31%；52% 认为 Agent 提升生产力 | 同上 |
| 高度信任 AI 输出准确性 | 仅 3.1%；66% 苦于「几乎对但不全对」 | 同上 |
| GitHub Copilot | 约 2,000 万总用户；470 万付费订阅（+75% YoY） | GitHub / 微软财报，2025-07 / 2026-01 |
| Cursor | ARR 约 40 亿美元（2026-05）；5 万+ 工程团队 | Sacra / Latka（二手） |
| Claude Code | 年化收入 25 亿美元（2026-05） | 二手汇总，待核实 |
| Codex + ChatGPT Work | 周活 >1,000 万；2026-07 全双工语音上线 | OpenAI / VentureBeat |
| 语音 vs 打字速度 | 约 150 wpm vs 约 40 wpm | 多来源引用斯坦福研究 |
| Wispr Flow | B 轮 2.8 亿美元、估值 20 亿美元 | TechCrunch，2026-08-17 |
| RSI 相关 | 约 50% 电脑工作者报告腕/手/颈肩 RSI 疼痛；CTS 终身诊断率约 6.7% | ergonomictrends 二手汇总，量级可信、精确数待核实 |

### 5.3 TAM / SAM / SOM〔推算〕

以下全部为自建估算，供定目标用，不是市场事实。

**TAM（理论上限）**：全球 Agent 使用者 ≈ 2,700 万 × 31% ≈ 840 万人；若把 Copilot 付费 470 万作为「愿为 AI 编程付费」的硬底，也在同一量级。

**SAM（愿意为「站起来、离开键盘、按住说话」买一件硬件的人）**：没有任何直接数据。本报告取 Agent 使用者的 1–3%，即 8–25 万人（产品生命周期内）。取值依据：Azeron 在硬核游戏这一更大的人群里 5 年累计 13 万用户；Twiddler / CharaChorder 一类「全替代」设备的支持者只有千人级；而 AI 键盘的场景更窄但人群付费能力更强（Cursor 60% 收入来自大企业）。

**SOM（首发 12 个月）**：Kickstarter 1,500–3,000 台，对应 15–30 万美元；上架亚马逊后第二个 12 个月累计 5,000–10,000 台。对照：CharaChorder X 1,829 人、MBox DS21 小几千人、Rabbit R1 首日预售 1 万台（但那是通用 AI 叙事顶峰期）。

**敏感性**：如果 Claude Code / Cursor / Codex 任一官方推出「配套遥控器」或与 Stream Deck 类厂商合作，SOM 上限翻倍但独立品牌的份额会被压缩；如果 Meta Neural Band 在 2027–2028 单卖并开放 PC 使用，手持形态的 SAM 会被腕带侵蚀。

---

## 六、用户画像与需求证据

**P1 站着指挥 Agent 的开发者（首发）。** 重度使用 Claude Code / Cursor / Codex，一天中大部分时间在「下指令 → 等 Agent 跑 → 审阅 → 纠偏」，打字已不是瓶颈，视线在大屏而非键盘。证据：Claude Code Voice Mode 与 Codex 全双工语音的存在；V2EX 开发者自制 Switch 手柄触发器；Vibe Pad 开源项目；「vibe coding → agentic engineering」的叙事转向（Karpathy，2026）。痛点：PTT 绑在空格键上，站起来就用不了；Agent 出错时要精确指出「这一块」——Stack Overflow 数据里 66% 的「几乎对但不全对」正是圈画指点的用武之地。

**P2 有 RSI 早期症状或想预防的重度键鼠用户（次要叙事）。** Talon / Serenade 社区证明「免手编程」需求真实但小众，用户画像是已受伤的资深工程师。AI 键盘不应做成医疗辅具，但「单手 + 语音 + 站立」的人体工学叙事可以作为第二卖点。

**P3 用 AI Agent 干活的非开发者「操作员」（第二曲线）。** Claude Cowork 2026-07 扩展到移动端与网页；ChatGPT Agent / Manus / 钉钉飞书智能体都在向「人布置任务、Agent 执行、人审阅」收敛。这一人群没有量化数据（待核实），首发不押注，但硬件层面不做任何只对开发者有意义的设计（例如不把按键刻成「git」）。

**P4 商务演示者（相邻，不主攻）。** Spotlight 已垄断，MBox 在低价端挤压；AI 键盘的扳机 + 圈画天然可做演示器，作为「顺带覆盖」的功能宣传即可，不作定位。

---

## 七、从成败案例提炼的八条约束

1. 不做通用助理硬件，不自带屏幕、不自带大模型、不收订阅费；一句话定位写死在「站立 + 大屏 + 指挥 Agent」。
2. 不发布任何靠 OTA 补齐的功能；众筹页展示的每个动作必须在真机上可复现（Rabbit / Humane 的死因）。
3. 复用用户已有的肌肉记忆：拇指 = 左右键、扳机 = 空格 PTT、圈画 = 演示器的高亮；不发明新手势语言（和弦键盘的天花板）。
4. 语音只在扳机按住时采集，音频不落盘、不上云（由宿主软件处理）；把物理 PTT 做成隐私卖点。
5. 硬件层开放：标准 HID + 一个开源桥接程序（macOS / Windows / Linux），提供 Claude Code hooks、Cursor、Codex、OpenClaw 的即插即用配置；不自建 Agent 能力。
6. 触觉只做状态确认（开麦、开画、居中），不做持续震动；重量目标 100–120 g 与 Spotlight（约 50 g）、Joy-Con（约 50 g）相比偏重，需用配重白模验证 20–30 分钟站立任务。
7. 定价一次到位在 $149–179，不做 $99 以下——那是空中飞鼠与 Bee 的价格带，会把产品拉进「遥控器」认知。
8. 首发只做右手版；左手版列为 stretch goal，避免 SKU 翻倍拖垮首批交付。

---

## 八、市场规划

### 8.1 定位声明

对外品类名：**AI Agent 控制器**（英文 the push-to-talk controller for AI agents）。一句话：站在大屏前，按住扳机把话说给 Agent，转一转手指到问题所在，画个圈让它改。它不替代电脑，它替代「坐在键盘前」。

### 8.2 三阶段路线（以 2026-09 为起点）

| 阶段 | 时间 | 目标 | 关键动作 | 通过标准 |
|---|---|---|---|---|
| Phase 0 验证 | 2026 Q4 – 2027 Q1 | 证明「站着指挥 Agent」比坐着快、且 30 分钟不累 | 20–50 台功能样机（现成 BLE 开发板 + IMU + 3D 打印壳）；开源桥接程序；找 30 位 Claude Code / Cursor 重度用户（Discord、r/ClaudeAI、Hacker News、V2EX）做 2 周日记式测试 | ≥60% 测试者一周后仍每天使用；圈画定位准确率在 65 寸屏 2.5 m 距离下 ≥90%；无人因疲劳弃用 |
| Phase 1 众筹 | 2027 Q2 上线，2027 Q4 发货 | 1,500–3,000 台，15–30 万美元 | Kickstarter 页面以「真机连续演示」为核心；早鸟 $119–129、正价 $149–179；Stretch goal：左手版、掌带配色；同步发布 SDK 与 MCP 配置 | 达成率 ≥150%；退款率 <5%；发货延迟 ≤1 季度 |
| Phase 2 常销 | 2028 起 | 累计 1 万台；开启第二曲线 | 亚马逊 + 官网；与 Wispr Flow / Superwhisper 做联合营销；Cowork / 操作员场景内容；评估中国上市（京东众筹 / 小米有品，¥899–999，避开 ¥400 鼠标锚点） | 亚马逊评分 ≥4.3；复购/推荐率；官方生态是否出现「配套硬件」 |

### 8.3 定价与成本结构〔推算〕

BOM 在 1,000–5,000 台批量下估计 25–40 美元：BLE MCU（nRF52840 / ESP32-S3 级）3–5、六轴 IMU 2–3、双 MEMS 麦 1–2、LRA 触觉 + 驱动 2–3、500–800 mAh 电池 2–3、扳机与按键 2–4、PCB 与贴装 5–8、PC/ABS + 弹性体外壳 5–8、掌带/线材/包装 3–4。模具、FCC/CE/SRRC 认证与首批工装另计 3–6 万美元一次性投入。零售 $149 对应约 4–5 倍 BOM，是硬件初创的常规结构；众筹早鸟 $119 仍有正毛利。以上必须在 Phase 0 结束后用真实报价重算。

### 8.4 渠道与传播

首发只在 Kickstarter，不同时上 Indiegogo 分流。传播抓手三个：一段 60 秒无剪辑真机视频（站立、语音、圈画、Agent 改代码全程）；与已自制 Switch 手柄方案的开发者合作做「从 DIY 到产品」的故事；把开源桥接程序先于硬件发布，让 Vibe Pad 一类 DIY 用户先用起来。中国市场留到 Phase 2，且以「海外众筹成功」作为国内背书，避免在国内被讯飞/咪鼠的价格带定义。

### 8.5 护城河（按可持续性排序）

1. 形态与人体工学的先发积累：握持、扳机行程、圈画键位置这些只能靠白模与用户测试堆出来，软件公司不会做。
2. 生态接入的广度：同时支持 Claude Code、Cursor、Codex、OpenClaw、Cowork 的开箱配置，成为「Agent 硬件层」的默认选项。
3. 隐私模型：物理 PTT 是常开录音类产品做不到的。
4. 社区：首批 3,000 名用户即是最好的需求源与传播源（Azeron 模式）。
专利（握持形态 + 扳机 PTT + 圈画映射的组合）可以申请，但对独立项目而言是防御而非进攻。

### 8.6 风险清单

| 风险 | 概率 | 影响 | 对策 |
|---|---|---|---|
| 官方（Anthropic / OpenAI / Cursor）推出配套硬件或与大厂合作 | 中 | 高 | 先发 + 开放兼容；把自己做成它们的「推荐配件」而非对手 |
| 纯 IMU 光标精度与漂移不达标 | 中高 | 高 | Phase 0 硬指标；备选方案是加光学/超声辅助或降级为「圈画优先、点选靠居中」 |
| EMG 腕带（Meta Neural Band 单卖、Mudra）降维打击 | 中（2027–2028） | 中 | 手持形态在「有物理扳机与触觉」上仍有差异；关注并预留腕带模式 |
| 众筹交付延期 / 供应链 | 中 | 中 | 只做右手单 SKU；深圳代工 + 小批量；发货前 100% 老化测试 |
| 场景过窄导致复购与口碑受限 | 中 | 中 | Phase 2 用操作员 / 演示场景横向扩 |
| 麦克风数据合规（PIPL、GDPR、各州生物特征法） | 低（PTT 形态） | 中 | 音频不落盘不上云；隐私说明写进众筹页 |
| 认证（FCC Part 15.247、CE RED、SRRC；CCC 是否适用需个案判定） | 低 | 中 | Phase 0 结束即委托检测机构预审 |
| 「AI 键盘」命名被锚到廉价品类 | 高 | 低 | 对外改用「AI Agent 控制器」 |

### 8.7 未来 90 天

前 30 天：冻结「站立 + 大屏 + Agent」定位与对外品类名；用现成 BLE 开发板 + IMU 搭 3 台功能样机；写好 macOS 桥接程序并接通 Claude Code Voice Mode 的 PTT 与 Cursor 的光标。30–60 天：招 30 名测试者（优先联系 V2EX Switch 手柄作者与 Vibe Pad 作者），跑两周日记式测试；同时做小、中、大手型的握持白模评估（对应 design-brief 里的五条优先验证）。60–90 天：汇总测试数据决定是否进入众筹准备；向检测机构做认证预审；用真实报价重算 BOM 与定价；拍第一版真机视频。

---

## 九、数据可信度与待核实清单

一手机构数据（Omdia、Counterpoint、Stack Overflow、GitHub 财报、TechCrunch/Bloomberg 报道的融资）可直接引用。二手汇总站点（Sacra、Latka、Ringly.io、ergonomictrends、mindstudio）的数字量级可信、精确值待核实。以下待核实项中最影响决策的五处：全球开发者人口口径（Evans Data 2,700 万）；中国程序员 940 万的一手出处；Claude Code 25 亿美元年化收入；讯飞 AI 鼠标近年真实销量；Limitless 各版本定价对应关系。TapXR 当前状态、Mudra 2026 出货、演示器专项市场规模、洛图科技 XR 出货口径（与 Omdia 相差近百倍，疑似单位或口径差异）、品胜 2024–2025 财务数据等亦标注待核实。中国市场「AI 编程手柄」检索为空既可能是先发窗口，也可能是需求未被验证，Phase 0 应至少包含 5 名中文开发者以做交叉判断。

---

## 来源

**路线 A / B：AI 穿戴与手持整机**
- [Humane's AI Pin is dead as HP buys startup's assets for $116M — TechCrunch](https://techcrunch.com/2025/02/18/humanes-ai-pin-is-dead-as-hp-buys-startups-assets-for-116m)
- [Rabbit Sells 130,000 R1 Units — Forbes](https://www.forbes.com/sites/johnkoetsier/2024/06/18/rabbit-sells-130000-r1-units-says-early-bugs-mostly-fixed/)
- [Rabbit says only 5,000 people use the R1 daily — 9to5Google](https://9to5google.com/2024/09/26/rabbit-5000-people-use-the-r1-daily/)
- [What's next for Rabbit? Employees say they haven't been paid — Yahoo Finance](https://finance.yahoo.com/news/next-rabbit-employees-haven-t-151201843.html)
- [OpenAI's Jony Ive-Designed Device Delayed to 2027 — MacRumors](https://www.macrumors.com/2026/02/10/openais-jony-ive-designed-device-delayed-to-2027/)
- [Meta Ray-Ban Display: AI Glasses With an EMG Wristband — Meta](https://about.fb.com/news/2025/09/meta-ray-ban-display-ai-glasses-emg-wristband/)
- [Meta pauses global launch of Ray-Ban Display glasses amid massive demand — Gulf News](https://gulfnews.com/technology/consumer-electronics/meta-pauses-global-launch-of-ray-ban-display-glasses-amid-massive-demand-1.500400404)
- [Ray-Ban maker EssilorLuxottica more than tripled Meta AI glasses sales — CNBC](https://www.cnbc.com/2026/02/11/ray-ban-maker-essilorluxottica-triples-sales-of-meta-ai-glasses.html)
- [Apple Has Given Up on the Vision Pro After M5 Refresh Flop — MacRumors](https://www.macrumors.com/2026/04/29/apple-vision-pro-m5-flop/)
- [Apple Glasses Reportedly Launching in 'Late 2027' — MacRumors](https://www.macrumors.com/2026/05/31/apple-glasses-late-2027-report/)
- [Intelligent eyewear with Gemini is coming this fall — Google](https://blog.google/products-and-platforms/platforms/android/android-xr-io-2026/)
- [XREAL AURA](https://www.xreal.com/us/aura)
- [Even Realities G2 + R1 controller ring — 9to5Google](https://9to5google.com/2025/11/12/even-realities-launches-g2-smart-glasses-r1-control-ring/)
- [Plaud says its software business topped $100M in ARR — TechCrunch](https://techcrunch.com/2026/06/16/plaud-says-its-software-business-topped-100m-in-arr-after-shipping-over-2m-ai-notetakers/)
- [Plaud Plans New Wearable, Eyes $500 Million in Sales — Bloomberg](https://www.bloomberg.com/news/articles/2026-06-16/plaud-plans-new-wearable-as-ai-note-taking-startup-eyes-500-million-in-sales)
- [Amazon acquires Bee — TechCrunch](https://techcrunch.com/2025/07/22/amazon-acquires-bee-the-ai-wearable-that-records-everything-you-say/)
- [Friend, the lonely AI wearable, returns at $249 — TechCrunch](https://techcrunch.com/2026/07/30/friend-the-lonely-ai-wearable-returns-with-a-new-voice-and-a-much-bigger-price-tag/)
- [Doublepoint WowMouse for Apple Watch — TechCrunch](https://techcrunch.com/2025/01/09/doublepoint-launches-free-apple-watch-app-to-control-devices-with-hand-gestures)
- [Mudra Link is a $200 Meta Neural Band alternative — UploadVR](https://www.uploadvr.com/mudra-link-is-a-200-meta-neural-wristband-alternative-for-any-device/)
- [Why Did the Rabbit R1 and Humane AI Pin Fail — Medium](https://medium.com/@thcookieh/why-did-the-rabbit-r1-and-humane-ai-pin-fail-at-launch-c108d6e2bebb)

**路线 C：单手输入设备**
- [Logitech Spotlight 2 — Logitech](https://www.logitech.com/en-us/shop/p/spotlight-2-presenter-remote)
- [MBox DS21 on Kickstarter — Notebookcheck](https://www.notebookcheck.net/Ergonomic-mouse-that-doubles-as-handheld-remote-launches-on-Kickstarter.1366867.0.html)
- [科大讯飞智能鼠标官网](https://mouse.iflytek.com/)
- [AI鼠标是怎么火的？价格大公开 — 腾讯新闻](https://news.qq.com/rain/a/20250413A06VOK00)
- [讯飞智能鼠标连续两年蝉联京东天猫 618 销冠 — 快科技](https://news.mydrivers.com/1/696/696235.htm)
- [咪鼠 S5 199 元 — 中关村在线](https://diy.zol.com.cn/936/9366021.html)
- [联想智能语音鼠标 — 联想](https://brand.lenovo.com.cn/brand/PPN00867.html)
- [Twiddler 4 — Tek Gear](https://www.mytwiddler.com/)
- [CharaChorder X Kickstarter — Kicktraq](http://www.kicktraq.com/projects/charachorder/charachorder-x-type-at-the-speed-of-thought/)
- [Azeron Cyro](https://azeron.com/collections/cyro)
- [Razer Tartarus V3 请愿 — Razer Insider](https://insider.razer.com/general-discussion-6/sigh-razer-tartarus-v3-84126)
- [Tap Strap 2 review — Tom's Guide](https://www.tomsguide.com/reviews/tap-strap-2-wearable-keyboard-and-mouse)
- [Rii MX3 — Amazon](https://www.amazon.com/Rii-Multifunction-Wireless-Keyboard-3-Gsensor/dp/B01CL3ZXGO)
- [Apple visionOS 27 第三方体感控制器规范 — VR.org](https://vr.org/articles/apple-visionos-27-third-party-motion-controller-specs-2026)
- [Elgato Brings AI Control to Stream Deck — Corsair](https://www.corsair.com/newsroom/press-release/elgato-brings-ai-control-to-stream-deck-launching-with-nvidia-project-g-assist-2)

**路线 D 与需求侧**
- [Wispr raises $280M at $2B valuation — TechCrunch](https://techcrunch.com/2026/08/17/wispr-raises-280m-at-2b-valuation-as-it-looks-beyond-dictation/)
- [Wispr Flow — Vibe Coding](https://wisprflow.ai/vibe-coding)
- [Claude Code Voice Mode (2026) — claudefa.st](https://claudefa.st/blog/guide/mechanics/voice-mode)
- [OpenAI brings GPT-Live full-duplex voice to Codex and ChatGPT desktop — VentureBeat](https://venturebeat.com/orchestration/agentic-coding-goes-hands-free-as-openai-brings-gpt-lives-full-duplex-voice-control-to-codex-and-chatgpt-on-the-desktop)
- [An Input Device Designed Specifically for Vibe Coding (Vibe Pad) — Hackster.io](https://www.hackster.io/news/an-input-device-designed-specifically-for-vibe-coding-b24ae38b3093)
- [开发者将 Switch 手柄接入 Vokie 实现语音触发 — 80aj.com](https://www.80aj.com/2026/08/19/ai-agent-switch-voice-control/)
- [Button Computer — Y Combinator](https://www.ycombinator.com/companies/button-computer)
- [Stack Overflow 2025 Developer Survey — AI](https://survey.stackoverflow.co/2025/ai)
- [GitHub Copilot subscriber count — CIO Dive](https://www.ciodive.com/news/github-copilot-subscriber-count-revenue-growth/706201/)
- [Cursor revenue — Sacra](https://sacra.com/c/cursor/)
- [Claude Code's $2.5B ARR — Context Studios](https://www.contextstudios.ai/blog/claude-code-25b-arr-what-it-means-for-builders)
- [Evans Data — Developer Population 2022-2027](https://evansdata.com/press/viewRelease.php?pressID=303)
- [我国程序员数量突破 940 万 — CSDN](https://blog.csdn.net/qq_43270074/article/details/145204712)
- [Claude Cowork expands to mobile and web — TechCrunch](https://techcrunch.com/2026/07/07/the-coding-agent-wars-are-spilling-into-the-rest-of-the-office-claude-cowork/)
- [Anthropic Remote Control for Claude Code — VentureBeat](https://venturebeat.com/orchestration/anthropic-just-released-a-mobile-version-of-claude-code-called-remote)
- [Programming by Voice May Be the Next Frontier — IEEE Spectrum](https://spectrum.ieee.org/programming-by-voice-may-be-the-next-frontier-in-software-development)
- [RSI and Carpal Tunnel statistics — Ergonomic Trends](https://ergonomictrends.com/rsi-statistics/)
- [ClawGo Launches an OpenClaw Companion — Yahoo Finance](https://finance.yahoo.com/sectors/technology/articles/clawgo-launches-openclaw-companion-betting-141600081.html)

**市场规模、渠道与合规**
- [Omdia: Global AI glasses shipments reach 8.7 million units](https://omdia.tech.informa.com/pr/2026/mar/global-ai-glasses-shipments-reach-8point7-million-units-with-mainland-china-emerging-as-the-fastest-growing-market)
- [Counterpoint: Global Smart Glasses Shipments Grew 139% YoY in H2 2025](https://counterpointresearch.com/en/insights/Global-Smart-Glasses-Shipments-Grew-139-Percent-YoY-in-H2-2025)
- [Mouse Global Market Report — The Business Research Company](https://www.thebusinessresearchcompany.com/report/mouse-global-market-report)
- [Gaming Controller Market — Research and Markets](https://www.researchandmarkets.com/report/gaming-controller)
- [2025 硬件产品众筹 TOP100：中国项目占 70% — AMZ123](https://www.amz123.com/t/yNRN6b5R)
- [上线半天拿下 1000 万美元的 AI 硬件众筹 — 人人都是产品经理](https://www.woshipm.com/share/6219533.html)
- [FCC Certification for BLE Devices — Compliance Testing](https://compliancetesting.com/fcc-certification-bluetooth-low-energy-ble/)
- [SRRC 认证与 3C 认证的区别 — CTC 华商检测](http://www.ctc-ccclab.com/fagui/158.html)
- [个人信息保护法与录音合规 — 汉盛律师事务所](https://www.hanshenglaw.cn/CN/08/99dc4c37cde74394.aspx)
