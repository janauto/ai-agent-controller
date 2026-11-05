export const sources = [
 {
  "id": "s3",
  "name": "Espressif · ESP32-S3-WROOM-1 / 1U 数据手册",
  "url": "https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf",
  "note": "N16R8 内存、模块尺寸、GPIO、供电与 USB；本次核对 v1.8。"
 },
 {
  "id": "layout",
  "name": "Espressif · ESP32-S3 硬件设计指南",
  "url": "https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/",
  "note": "供电、启动、USB 差分、模块与天线布局。"
 },
 {
  "id": "imu",
  "name": "ST · LSM6DSV16X 数据手册",
  "url": "https://www.st.com/resource/en/datasheet/lsm6dsv16x.pdf",
  "note": "六轴、SPI、480 Hz ODR、封装及工作电流。"
 },
 {
  "id": "mic",
  "name": "Infineon · IM69D130 数据手册",
  "url": "https://www.infineon.com/assets/row/public/documents/24/49/infineon-im69d130-datasheet-en.pdf",
  "note": "PDM、69 dB(A) SNR、声孔与时钟模式。"
 },
 {
  "id": "i2s",
  "name": "Espressif · ESP32-S3 I²S / PDM 驱动",
  "url": "https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/i2s.html",
  "note": "I2S0 的 PDM→PCM 接收、DMA 和采样配置。"
 },
 {
  "id": "coex",
  "name": "Espressif · Wi-Fi / Bluetooth 共存",
  "url": "https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/coexist.html",
  "note": "2.4 GHz 共用 RF；吞吐与 HID 抖动必须同测。"
 },
 {
  "id": "charge",
  "name": "TI · BQ24074 数据手册",
  "url": "https://www.ti.com/lit/gpn/BQ24074",
  "note": "单节 4.2 V 充电、PowerPath、4.4 V OUT、100 / 500 mA 输入模式。"
 },
 {
  "id": "reg",
  "name": "TI · TPS63802",
  "url": "https://www.ti.com/product/TPS63802",
  "note": "升降压、1.3–5.5 V 输入；3.3 V / 2 A 的适用条件。"
 },
 {
  "id": "gauge",
  "name": "Analog Devices · MAX17048 / MAX17049",
  "url": "https://www.analog.com/media/en/technical-documentation/data-sheets/MAX17048-MAX17049.pdf",
  "note": "单节电量估算、I²C、无需采样电阻；温补需要主机提供。"
 },
 {
  "id": "haptic",
  "name": "TI · DRV2605L",
  "url": "https://www.ti.com/product/DRV2605L",
  "note": "LRA / ERM 驱动、自动谐振跟踪与额定驱动配置。"
 },
 {
  "id": "lra",
  "name": "Precision Microdrives · C10-100",
  "url": "https://www.precisionmicrodrives.com/products/fb7e332c-199f-4922-ac22-857688f22351/c10-100-10mm-coin-lra",
  "note": "Ø10 × 3.7 mm、175 Hz；电压、安装和制动按电机规格校准。"
 },
 {
  "id": "switch",
  "name": "Alps Alpine · SKQGABE010",
  "url": "https://tech.alpsalpine.com/e/products/detail/SKQGABE010/",
  "note": "1.57 N、0.25 mm、5.2 × 5.2 × 1.5 mm，最小额定 10 μA / 1 V。"
 },
 {
  "id": "rf",
  "name": "Taoglas · FXP73.07.0100A",
  "url": "https://www.taoglas.com/datasheets/FXP73.07.0100A.pdf",
  "note": "2.4 GHz FPC、47 × 7 × 0.1 mm、100 mm 馈线、MHF I 接头。"
 },
 {
  "id": "reset-guide",
  "name": "Espressif · EN 复位与 RC 网络",
  "url": "https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html",
  "note": "EN / CHIP_PU 低有效；10 kΩ + 1 μF 为建议起点，复位低电平至少 50 μs。"
 },
 {
  "id": "led",
  "name": "Kingbright · APTF1616LSEEZGKQBKC",
  "url": "https://www.kingbrightusa.com/images/catalog/SPEC/APTF1616LSEEZGKQBKC.pdf",
  "note": "低电流 RGB，1.6 × 1.6 × 0.7 mm；光电参数在每色 2 mA 下标定，核对 V.9B。"
 },
 {
  "id": "switch-low",
  "name": "Alps Alpine · SKQGAFE010",
  "url": "https://tech.alpsalpine.com/e/products/detail/SKQGAFE010/",
  "note": "当前结构文档的背键候选：0.98 N、0.25 mm、5.2 × 5.2 × 1.5 mm。"
 }
];
export const sourceLink = (id,text='官方资料 ↗') => {const s=sources.find(s=>s.id===id);return `<a href="${s.url}" target="_blank" rel="noopener noreferrer">${text}</a>`;};

export const parts = [
 {
  "id": "mcu",
  "no": "01",
  "group": "计算与感知",
  "name": "主控与存储",
  "model": "ESP32-S3-WROOM-1U-N16R8",
  "qty": 1,
  "color": "#237a70",
  "spec": "16 MB Flash · 8 MB PSRAM",
  "size": "18 × 19.2 × 3.2 mm",
  "rail": "3.3 V",
  "bus": "SPI / PDM / USB / BLE / Wi-Fi",
  "status": "首版推荐",
  "cost": [
   28,
   45
  ],
  "source": "s3",
  "why": "保留你指定的 ESP32-S3。N16R8 给音频缓冲、双分区 OTA 和调试留余量；1U 外接天线便于在收腰壳体内独立安排射频位置。",
  "layout": "主板上半部，屏蔽罩朝内；主板按当前结构文档更新为 24 × 42 × 1 mm 预算。模块封装为官方尺寸，主板外形仅作空间假设。",
  "risk": "GPIO35 / 36 / 37 被 Octal PSRAM 占用。1U 必须接匹配天线，不能按带板载天线的 WROOM-1 使用。",
  "alternative": "空间允许且 RF 测试通过时，改 WROOM-1-N16R8 板载天线版以减少馈线装配；两者尺寸、布局不同，需重审 PCB。"
 },
 {
  "id": "imu",
  "no": "02",
  "group": "计算与感知",
  "name": "惯性指向",
  "model": "LSM6DSV16XTR",
  "qty": 1,
  "color": "#db713d",
  "spec": "六轴 · SPI · FIFO / 中断",
  "size": "2.5 × 3 × 0.83 mm",
  "rail": "3.3 V",
  "bus": "SPI2 + INT1",
  "status": "首版推荐",
  "cost": [
   18,
   32
  ],
  "source": "imu",
  "why": "陀螺仪测旋转，加速度计辅助姿态与静止判定。首轮采用 480 Hz 采样、±500 dps / ±4 g，再按动作饱和率调整。",
  "layout": "主板中部刚性区域，明确传感器轴向；避开螺钉应力点、充电热源和触觉电机。",
  "risk": "六轴不能长期观测绝对航向，也不能给出无漂移的空间位置。用相对空鼠映射、静止零偏校正与双击重设参考；不承诺 VR 级追踪。",
  "alternative": "如低成本 IMU 已有成熟驱动，可用实测漂移和抖动对比替换；不以“九轴”字样作为精度保证。"
 },
 {
  "id": "mic",
  "no": "03",
  "group": "计算与感知",
  "name": "语音采集",
  "model": "IM69D130",
  "qty": 1,
  "color": "#4581ad",
  "spec": "数字 PDM · 3.072 MHz 时 SNR 69 dB(A)",
  "size": "4 × 3 × 1.2 mm",
  "rail": "3.3 V",
  "bus": "I2S0 PDM RX",
  "status": "首版推荐",
  "cost": [
   9,
   18
  ],
  "source": "mic",
  "why": "单麦克风先验证说话距离、按键噪声和握持遮挡。PDM 数字接口免去独立模拟 CODEC；16 kHz / 16 bit / 单声道 PCM 足够作为首轮转写输入。",
  "layout": "前上缘独立声学小板，底部进音孔通过 PCB 开孔和密封声道通外壳；不把扳机图标当作麦克风开孔。",
  "risk": "PDM 设 3.072 MHz，以 I2S0 转成 48 kHz / 16 bit PCM，再经抗混叠低通与 3:1 抽取到 16 kHz；不要直接用落在模式间隙的 1.024 MHz。上电/开钟后预留约 50 ms 稳定期，再点亮可说话指示。",
  "alternative": "预留第二颗同型号及左右通道选择焊盘，默认不贴；只有远距/噪声测试不通过才升级双麦与算法。"
 },
 {
  "id": "keys",
  "no": "04",
  "group": "交互与反馈",
  "name": "四个实体输入",
  "model": "SKQGABE010 × 2 + SKQGAFE010 × 2",
  "qty": 1,
  "color": "#8b735d",
  "spec": "顶键 1.57 N / 背键 0.98 N · 标称 0.25 mm",
  "size": "每颗 5.2 × 5.2 × 1.5 mm",
  "rail": "3.3 V 上拉",
  "bus": "4 × GPIO",
  "status": "结构联调",
  "cost": [
   6,
   14
  ],
  "source": "switch-low",
  "why": "L / R、食指、无名指各用一个数字开关，无需矩阵、霍尔或压力 ADC。该型号微小负载额定适合 GPIO；按键语义由固件时序实现。",
  "layout": "保留 C 布局：语音 Y=90 mm；绘图在 +Z 指腹面，表面定位 Y=40 mm。顶控板与背键小板用排线连接主板。",
  "risk": "同步当前结构文档：背键采用低力开关直接按压、刚性板支撑和独立过行程限位，取消旧 3:1 杠杆假设。标称 0.25 mm 不能直接作为限位尺寸；需计入公差。",
  "alternative": "四颗开关按一个套件估算；本轮仅同步选型说明，原型中的运动机构不作为已验证装配。两颗顶键沿用 SKQGABE010。"
 },
 {
  "id": "haptic",
  "no": "05",
  "group": "交互与反馈",
  "name": "LRA 震动反馈",
  "model": "DRV2605LDGSR + C10-100",
  "qty": 1,
  "color": "#956653",
  "spec": "I²C 驱动 · 175 Hz LRA",
  "size": "电机 Ø10 × 3.7 mm",
  "rail": "3.3 V",
  "bus": "I²C 0x5A + EN",
  "status": "标配 · 待标定",
  "cost": [
   20,
   38
  ],
  "source": "haptic",
  "why": "将震动明确为必备功能。首选 DRV2605L + 175 Hz LRA，在连接成功、居中确认、语音或圈画结束后给出短促确认；驱动与电机按一套估算。",
  "layout": "候选位置为下段掌侧承力架，避免直接压住电池；固定胶层、弹性限位、导线及装配间隙另计。当前紧凑堆叠尚未容纳并验证该套件，需重新校核。",
  "risk": "录音期间、圈画期间默认关闭振动，避免污染音频与光标；开始圈画先用灯光/屏幕确认。按 C10-100 电压限制校准 DRV 额定值，禁止直接施加 3.3 V 直流。",
  "alternative": "若 C10-100 装不下，先比较更小 LRA 的可感知强度与峰值负载；本版保留振动需求，不将其作为可删减选配。"
 },
 {
  "id": "battery",
  "no": "06",
  "group": "电源与连接",
  "name": "电池与温度保护",
  "model": "1S Li-Po · 700 mAh 目标",
  "qty": 1,
  "color": "#678367",
  "spec": "标称 3.7 V · 满充 4.2 V",
  "size": "电芯占位 20 × 40 × 6 mm；容量未定",
  "rail": "VBAT",
  "bus": "电池包 + NTC",
  "status": "供应商待定",
  "cost": [
   15,
   28
  ],
  "source": null,
  "why": "容量先按 700 mAh 做功耗预算。当前结构只预留 20 × 40 × 6 mm 电芯及 22 × 44 × 8 mm 空间；不能据此认定能装入 700 mAh 电池包。",
  "layout": "握柄低位；电池包占位之外另留厂家要求的膨胀、绝缘与装配间隙。模型中的长方体不是已选定的电芯。",
  "risk": "采购条件：含过充/过放/短路保护、贴电芯 NTC、极性明确的连接器；连续放电至少满足样机峰值，暂以 ≥1 A 为目标。充电电流需供应商确认。",
  "alternative": "按供应商可装入的真实电池包容量重新计算续航，不压缩电池安全间隙来维持目标容量。"
 },
 {
  "id": "charger",
  "no": "07",
  "group": "电源与连接",
  "name": "充电与电源路径",
  "model": "BQ24074RGTR",
  "qty": 1,
  "color": "#658992",
  "spec": "PowerPath · 4.2 V 终止",
  "size": "3 × 3 mm QFN",
  "rail": "5 V → SYS / VBAT",
  "bus": "EN1 / EN2 / CHG",
  "status": "首版推荐",
  "cost": [
   8,
   15
  ],
  "source": "charge",
  "why": "USB 插入后可边用边充，系统负载不直接破坏电池充满判定。初始充电上限拟 350 mA，受输入限流、温度和系统负载动态约束。",
  "layout": "底部 USB 小板附近，热焊盘铺铜；与电芯、麦克风及 IMU 保持热隔离。",
  "risk": "OUT 在接 USB 时约 4.4 V，不能直连 ESP32-S3。上电 EN1/EN2 下拉默认 100 mA，USB 枚举获准后才切 500 mA；未识别电源保持保守限流。",
  "alternative": "后续若充电热量超标，评估带 PowerPath 的开关充电器；TP4056 单独加负载不等价于本方案。"
 },
 {
  "id": "reg",
  "no": "08",
  "group": "电源与连接",
  "name": "稳定 3.3 V 电源",
  "model": "TPS63802DLAR",
  "qty": 1,
  "color": "#687982",
  "spec": "同步升降压 · 3.3 V 输出",
  "size": "3 × 2 mm + 电感 / 电容",
  "rail": "SYS → 3V3",
  "bus": "EN / 电源开关",
  "status": "首版推荐",
  "cost": [
   8,
   16
  ],
  "source": "reg",
  "why": "电池电压跨过 3.3 V 时仍能调节输出；避免只用 LDO 到低电量时掉压。3.3 V / 2 A 能力有输入条件，整板首版以 ≥1 A 瞬态能力为验证目标。",
  "layout": "与充电器同处主板下端，短回路与完整回流面。输入 / 输出电容及电感按参考电路、偏压降容和峰值电流选。",
  "risk": "低电量 Wi-Fi 发射 + LED / 电机组合测试棕断；关机用机械开关控制 EN，充电路径继续工作。所有信号要检查断电反灌。",
  "alternative": "不以开发板上的 AMS1117 作为成品低功耗方案；只有完整负载曲线证明需要时才更换电源架构。"
 },
 {
  "id": "gauge",
  "no": "09",
  "group": "电源与连接",
  "name": "电量估算",
  "model": "MAX17048G+T10",
  "qty": 1,
  "color": "#808968",
  "spec": "单节 ModelGauge · 无分流电阻",
  "size": "2 × 2 mm TDFN",
  "rail": "VBAT 供电",
  "bus": "I²C 0x36 + ALRT",
  "status": "首版推荐",
  "cost": [
   10,
   19
  ],
  "source": "gauge",
  "why": "提供电压和 SOC，优于把单次电压线性映射成电量。用于屏幕电量、低电告警和充电体验。",
  "layout": "靠近电池连接器，I²C 上拉到 3.3 V；关机时检查总线与 ALRT 状态。",
  "risk": "需要针对电芯放电曲线校核 SOC 与 RCOMP 温补。NTC 支路另设缓冲/独立测温，不能随意加载充电器 TS 节点。",
  "alternative": "低成本 POC 可以先不贴，按电压做低电告警；此时只显示电压 / 低电状态，不显示假精确百分比。"
 },
 {
  "id": "antenna",
  "no": "10",
  "group": "电源与连接",
  "name": "独立射频窗口",
  "model": "FXP73.07.0100A",
  "qty": 1,
  "color": "#c19b48",
  "spec": "2.4 GHz FPC · MHF I 接头",
  "size": "47 × 7 × 0.1 mm / 馈线 100 mm",
  "rail": "无源",
  "bus": "50 Ω 同轴 → WROOM-1U",
  "status": "射频样件",
  "cost": [
   18,
   35
  ],
  "source": "rf",
  "why": "作为可采购的首轮 RF 样件，天线与主板分开布置，可用实测寻找握持遮挡较小的位置。",
  "layout": "47 mm 长度对顶台很紧张。模型在壳体外侧展开展示天线，不声称已装入；需试前上缘内壁或调整为更短天线。",
  "risk": "天线贴装曲率、塑料厚度、金属键件、电池和手掌都会改变性能。正式封装前比较空载/握持 RSSI、丢包和音频 + HID 并发；认证需按实际天线组合评估。",
  "alternative": "若无法满足空间 / 射频要求，向天线供应商选更短的 2.4 GHz FPC；不可裁短此天线，也不能把 WROOM-1 的 PCB 净空数字套用到它。"
 },
 {
  "id": "usb",
  "no": "11",
  "group": "电源与连接",
  "name": "USB-C 与保护",
  "model": "USB 2.0 16P 母座 + ESD / TVS",
  "qty": 1,
  "color": "#697888",
  "spec": "5 V Sink · 数据 / 充电共口",
  "size": "按结构选沉板或贴片母座",
  "rail": "VBUS 5 V",
  "bus": "USB D− / D+ → GPIO19 / 20",
  "status": "封装待定",
  "cost": [
   5,
   11
  ],
  "source": "layout",
  "why": "首轮 USB 有线打通 HID 鼠标与 UAC 麦克风复合设备；同一接口承担供电和固件维护。无需 USB 转串口芯片常驻。",
  "layout": "沿用六视图底部接口位置，小板刚性固定，插拔力由壳体支架承接；D+/D− 跨板保持受控阻抗与连续回流。",
  "risk": "CC1 / CC2 各自 5.1 kΩ 下拉，不能短接。USB 差分按 90 Ω 布线，低电容 ESD 贴近端口，VBUS 单独保护；GPIO 不耐 5 V。",
  "alternative": "连接器最终料号依 PCB 高度和固定脚型冻结；只有充电功能的 Type-C 6P 座不能用于此数据方案。"
 },
 {
  "id": "led",
  "no": "12",
  "group": "交互与反馈",
  "name": "RGB 灯光反馈与电源开关",
  "model": "APTF1616LSEEZGKQBKC + 3 路驱动",
  "qty": 1,
  "color": "#bb764c",
  "spec": "低电流 RGB · 每色 1–2 mA 调光目标",
  "size": "灯珠 1.6 × 1.6 × 0.7 mm；复用顶台灯窗",
  "rail": "3.3 V",
  "bus": "GPIO38 / 39 / 40 PWM",
  "status": "标配 · 光学待验证",
  "cost": [
   3,
   7
  ],
  "source": "led",
  "why": "用单颗低电流 RGB 灯珠、扩散导光件和遮光围挡复用顶台灯窗。三路低侧晶体管 + 独立限流，栅极下拉使开机及复位时默认熄灭；估算仍含机械电源开关。",
  "layout": "灯窗朝向用户自然视线，测试握持遮挡、暗环境刺眼及三色均匀性。机械电源开关仍安排底部内凹，控制 TPS63802 EN；隐藏复位键是另一器件。",
  "risk": "单色起始按 1–2 mA 调光、三色合计按 6 mA 名义预算。3.3 V 与蓝/绿光最大 Vf 3.1 V 的余量较小，需核算限流、供电公差与低温亮度；不保证各颜色恒流。",
  "alternative": "RGB 为标配。若导光或压降测试不通过，再换同类低 Vf 灯珠或专用驱动，保留三路颜色与亮度控制；灯色配合节奏及屏幕文字。"
 },
 {
  "id": "pcb",
  "no": "13",
  "group": "制造配套",
  "name": "电路板与装配辅料",
  "model": "4 层主板 + 顶控 / 声学 / USB 小板",
  "qty": 1,
  "color": "#526f60",
  "spec": "板间排线 · 被动件 · 连接器",
  "size": "主板预算 24 × 42 × 1 mm",
  "rail": "混合",
  "bus": "按布线表连接",
  "status": "布局待定",
  "cost": [
   25,
   55
  ],
  "source": null,
  "why": "主板保持刚性并承载 IMU；小板适应斜顶、底部接口和 C 背键。四层提供连续地平面，方便数字、音频和电源回流。",
  "layout": "收腰区域的器件高度与主板宽度用 CAD 核算；新增 LRA 与针孔键需要独立空间和受力支撑。小板不能挡住背键导向和独立止挡。",
  "risk": "此项为批量预估的板件与辅料占位，不含贴片装配费、开模、外壳、掌带、工装、认证或运输。",
  "alternative": "桌面 POC 用开发板和评估板，不能把开发板外形直接塞入 116 mm 概念壳体。"
 },
 {
  "id": "reset",
  "no": "14",
  "group": "交互与反馈",
  "name": "隐藏针孔复位键",
  "model": "SKQGABE010 + 绝缘导向顶杆",
  "qty": 1,
  "color": "#9a7559",
  "spec": "瞬时常开 · 硬件复位 · 不清除设置",
  "size": "开关 5.2 × 5.2 × 1.5 mm；孔径候选 Ø1.2–1.5 mm",
  "rail": "EN 上拉至 3.3 V",
  "bus": "模块 EN 引脚 3 → 按键 → GND",
  "status": "标配 · 孔位待 CAD",
  "cost": [
   2,
   5
  ],
  "source": "switch",
  "why": "手机卡针经底部偏侧小孔推动绝缘顶杆，直接拉低 ESP32-S3 的 EN；固件卡死时也可使主控复位。用户松针后重新启动，配对和设置保留。",
  "layout": "建议底部偏侧，与 USB-C、挂绳孔及电源开关错开；先评估 Ø1.2–1.5 mm 孔及 2–3 mm 触达深度。都属打样起点，按实际卡针、壳厚及公差冻结，不是通用卡针标准。",
  "risk": "必须有绝缘导向与独立过行程止挡，卡针不能触达 PCB 导体或电池。EN 是模块物理引脚 3，不是 GPIO3；长按 EN 只保持复位，无法由 S3 计时清除配置。",
  "alternative": "EN 加 10 kΩ 上拉、1 μF 对地作建议起点，核验上电时序及 ESD。BOOT 仍为内部维修触点；若未来需长按恢复出厂，另用 GPIO 或外部逻辑识别并由软件确认。"
 }
];

export const pins = [
 [4,'KEY_L','输入 / 低有效','L 近端主键','10 kΩ 上拉到 3.3 V，开关到 GND；去抖 5–10 ms'],
 [5,'KEY_R','输入 / 低有效','R 远端副键','独立 GPIO，可同时按下；不做矩阵'],
 [6,'KEY_VOICE','RTC 输入','食指扳机','300 ms 长按；两次短按释放间隔 <350 ms，与当前原型一致'],
 [7,'KEY_DRAW','RTC 输入','无名指背键','180 ms 长按进入圈画；松开立即发 END'],
 [8,'I2C_SDA','双向','电量 / 触觉','400 kHz 目标；0x36 MAX17048，0x5A DRV2605L；核算上拉'],
 [9,'I2C_SCL','输出','电量 / 触觉','上拉仅接 3.3 V；检查掉电反灌'],
 [10,'IMU_CS','输出','LSM6DSV16X','主 SPI 接口，CS 默认拉高；SPI2 独占'],
 [11,'IMU_MOSI','输出','LSM6DSV16X','主接口 SDI；首轮 8 MHz 目标'],
 [12,'IMU_SCLK','输出','LSM6DSV16X','保持短线与连续参考地'],
 [13,'IMU_MISO','输入','LSM6DSV16X','主接口 SDO；不用辅助 OIS SPI'],
 [14,'IMU_INT1','输入 / RTC','采样 / 唤醒','FIFO / DRDY；睡眠时切低功耗动作唤醒模式'],
 [15,'PDM_CLK','输出','IM69D130','I2S0：48 kHz × 64 = 3.072 MHz；PCM 再低通 / 3:1 抽取至 16 kHz'],
 [16,'PDM_DATA','输入','IM69D130','SELECT 固定选择通道；可预留第二麦同线相反通道'],
 [17,'HAPTIC_EN','输出','DRV2605L','硬件默认下拉；录音/圈画禁振'],
 [18,'CHG_N','输入 / 低有效','BQ24074 CHG','开漏输出，上拉 3.3 V'],
 [19,'USB_D−','USB','底部 USB-C','固定 USB 引脚，低电容 ESD + 源端串阻按指南预留'],
 [20,'USB_D+','USB','底部 USB-C','USB2 FS，不能与其他外设复用'],
 [21,'MIC_EN','输出','麦克风电源开关','使能低漏电负载开关，默认关闭；不能从 GPIO 直接给麦供电'],
 [38,'LED_R','PWM','状态灯','经限流 / 必要的晶体管驱动，亮度限流'],
 [39,'LED_G','PWM','状态灯','与外部 JTAG 引脚复用，使用时调试走 UART / USB'],
 [40,'LED_B','PWM','状态灯','同上；正式 JTAG 调试需断开 LED 支路'],
 [41,'CHG_EN1','输出','输入限流选择','上电下拉；EN2=0 时 0→100 mA、1→500 mA'],
 [42,'CHG_EN2','输出','输入限流选择','上电下拉；软件仅在识别电源后切档'],
 [47,'GAUGE_ALRT_N','输入','MAX17048 ALRT','开漏上拉 3.3 V；定期查询为备份'],
 [48,'PGOOD_N','输入','BQ24074 PGOOD','开漏上拉 3.3 V；不把 USB 5 V 直接接 GPIO'],
 [1,'VBAT_MON','ADC1 / 预留','电池监测测试点','若贴装分压网络需限压并考虑静态漏电；默认 DNP'],
 [2,'NTC_TEMP','ADC1 / 预留','电芯温补','独立 NTC 或高阻缓冲后的温度信号；不能加载充电 TS'],
 [43,'UART0_TX','调试输出','工厂串口','留焊盘；USB 枚举失败时恢复与日志'],
 [44,'UART0_RX','调试输入','工厂串口','与 EN / GPIO0 构成下载恢复接口']
];

export const modes = {
 hybrid:{name:'BLE 鼠标 + Wi-Fi 语音',label:'首版无线推荐',pointer:70,voice:220,summary:'BLE HID 负责鼠标；自定义 GATT 负责模式与居中命令，Wi-Fi 经同一局域网传语音到配套软件。',path:['四键 + IMU','BLE HID / GATT','电脑鼠标 + 圈画层'],detail:'按语音键时唤醒/建立 Wi-Fi 会有首包延迟。可用 PSRAM 缓冲开麦后的音频；若延迟不达标，再权衡常连功耗。BLE 与 Wi-Fi 共用 RF，测语音期间光标间隔和丢包。'},
 wifi:{name:'Wi-Fi 全通道',label:'配套软件必需',pointer:110,voice:220,summary:'动作、模式与音频统一进入局域网配套软件，由它输出系统鼠标、屏幕圈画和转写。',path:['四键 + IMU / 麦克风','局域网 Wi-Fi','配套软件 → 系统 / AI'],detail:'统一时间戳和重连恢复较容易，常在线功耗更高；断网时回退 BLE 基本鼠标或 USB，不把迟到移动包重新播放。'},
 usb:{name:'USB 有线联调',label:'第一个里程碑',pointer:0,voice:0,summary:'USB 复合设备：HID 鼠标 + UAC 麦克风；居中、圈画控制用 HID vendor report 对接配套软件。',path:['四键 + IMU / 麦克风','USB HID + UAC','电脑 + 配套软件'],detail:'先验证 OS 枚举和 TinyUSB 端点 / 描述符预算。UAC 只让系统看到麦克风，转写、代码生成和屏幕圈画仍由电脑完成；本模式不计算电池续航。'}
};
export function batteryEstimate(capacity,share,mode='hybrid',efficiency=.90,usable=.85){
 const m=modes[mode]; if(!m || mode==='usb') return null;
 const current=m.pointer*(1-share)+m.voice*share;
 const wh=capacity/1000*3.7*usable*efficiency;
 return {current,wh,hours:wh/(3.3*current/1000)};
}
export function bomTotal(){return parts.reduce((a,p)=>[a[0]+p.cost[0]*p.qty,a[1]+p.cost[1]*p.qty],[0,0]);}

// Proposed UX timing; tune physical effects after mounting the LRA.
export const feedbackStates = {
 connected:{label:'连接成功',color:'#71c797',light:'绿灯亮 1 秒后熄灭',effect:'single',motor:'短振 1 次',note:'配套软件确认连接后反馈；避免上电就报连接成功。'},
 recording:{label:'录音中',color:'#61c7de',light:'青色常亮',effect:'none',motor:'暂停震动',note:'麦克风稳定后再亮灯；结束采集并排空音频帧后才允许确认震动。'},
 drawing:{label:'圈画中',color:'#e7b75b',light:'琥珀色常亮',effect:'none',motor:'暂停震动',note:'避免震动污染 IMU；若同时录音，用屏幕文字补充录音状态。'},
 done:{label:'操作完成',color:'#71c797',light:'绿灯短亮',effect:'single',motor:'短振 1 次',note:'收到操作 ACK 后确认；圈画与录音均结束才能振动，过期反馈直接丢弃。'},
 low:{label:'低电量',color:'#df8576',light:'红色慢闪',effect:'none',motor:'不振动',note:'用慢闪和屏幕电量提醒；不反复震动消耗剩余电量。'},
 reset:{label:'针孔重启',color:'#82968b',light:'按住时灯灭',effect:'none',motor:'关闭',note:'按住 EN 即保持主控复位；松针后自检并重连。配置保留，外设在启动时重新初始化。'}
};
export function feedbackFor(event,{recording=false,drawing=false}={}){
 const result={...feedbackStates[event]};
 if(!result.label)throw new Error('Unknown feedback event');
 if((recording||drawing)&&result.effect!=='none'){result.effect='none';result.motor='采集进行中 · 暂停震动';}
 return result;
}
