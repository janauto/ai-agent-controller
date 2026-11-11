# AI 笔 P1 固件工程

板代号 **AIPEN-P1**，主控 ESP32-S3-PICO-1-N8R8，ESP-IDF **v5.2.3**（本机 `/Users/linxiansheng/esp-idf`，不切换版本）。
由第一版 [E24 固件](../e24/README.md) 派生：控制核心、上位机协议、陀螺仪指向算法、BMI270 驱动、USB 复合设备、音频服务沿用，板级和外设按笔的硬件重写。`../e24/` 没有改动。

**当前状态（2026-11-11）：板子还没打样，本工程没有在任何实物上运行过。**

| 项目 | 结果 | 证据 |
|---|---|---|
| 四个档位编译 | 全部成功，0 警告 | [reports/builds.json](reports/builds.json)、[reports/build-logs/](reports/build-logs/) |
| 电脑端测试 | 29/29 通过 | [reports/host-tests.json](reports/host-tests.json) |
| 引脚与原理图网表 | 23 个引脚一致，外围接法 10 条一致 | `tools/check_board_vs_netlist.py` |
| 烧录、上电、任何电气或手感表现 | **没做** | 见[已知未验证项](#已知未验证项) |

电脑端测试只证明纯逻辑和配置自洽，编译通过只证明能链接出固件，都不代表实物能工作。

## 和 E24 的硬件差异

| 功能 | E24 | P1 | 固件跟着改了什么 |
|---|---|---|---|
| 主控 | WROOM-1-N8R8 模组 | PICO-1-N8R8（SiP） | 存储配置相同，`sdkconfig.defaults` 不变；引脚全部重排 |
| 按键 | 外部上拉 | **没有外部上拉** | `bsp_early_init` 开内部上拉 |
| 功放 | MAX98357A（取左槽） | NS4168（GPIO 直驱 CTRL = 取**右槽**） | 提示音左右两槽写同样的样本；开机等待改成可配置 |
| 充电 | BQ25180（I2C） | TP4057 线性充电，硬件红灯 | 删掉 0x6A 探测；固件只读 VBUS 和电池电压 |
| 振动 | DRV2605L（I2C） | N 管低边直驱马达 | 新增 LEDC 驱动和样式；删掉 0x5A 探测 |
| 电量 | 无 | 1M/1M 分压到 ADC | 新增 ADC 采样、百分比、低电和关机保护 |
| 状态灯 | 无 | 共阳 RGB，低有效 | 新增 LEDC 驱动和灯效 |
| 供电 | TPS63001 + TPS3808 | LDO + 拨动开关 | VBUS 检测改成分压直接进 GPIO；开关机固件不管 |
| I2C | BMI270 + 两个器件 | 只有 BMI270（0x68） | 只探测一个地址 |

## 引脚

唯一来源是 [spec/board.json](spec/board.json)，来自原理图网表 `hardware/validation/ai-engineering/20261111-AI笔P1/证据/网表回读-加非连接标识后.json`（SHA-256 记在 board.json 里，比对时会核）。

| 信号 | GPIO | 说明 |
|---|---|---|
| BOOT_N | 0 | 启动脚，按键到地 |
| VBUS_DET | 7 | VBUS 经 5.1k/10k 分压，高 = 插着 USB；RTC 脚，深睡靠它唤醒 |
| KEY_S | 8 | 圈画键，低有效，内部上拉 |
| VBAT_ADC | 9 | ADC1_CH8，电池经 1M/1M 分压 + 100 nF |
| I2S_BCLK / I2S_WS | 10 / 11 | 麦克风和功放共用 |
| MIC_DOUT | 12 | ICS-43434，左槽 |
| KEY_L / KEY_V / KEY_R | 13 / 14 / 15 | 左键 / 语音扳机 / 右键，低有效，内部上拉 |
| IMU_INT | 16 | BMI270 INT1 |
| I2C_SDA / I2C_SCL | 17 / 18 | 外部 4.7k 上拉 |
| USB_DM / USB_DP | 19 / 20 | |
| SPK_DIN | 21 | 到 NS4168 |
| LED_R / LED_G / LED_B | 38 / 39 / 40 | 共阳，220 Ω，拉低点亮 |
| UART_TX / UART_RX | 43 / 44 | 调试焊盘（固件目前没有往上面打日志） |
| AMP_EN | 47 | NS4168 CTRL，100k 下拉 |
| MOTOR_EN | 48 | N 管栅极，100k 下拉，高 = 马达通电 |

PICO-1 的符号引脚名不统一（GPIO15 叫 `XTAL_32K_P`、GPIO39 叫 `MTCK`、GPIO48 叫 `SPICLK_N`），所以比对工具按**封装引脚号 → GPIO** 的固定表查，不看引脚名猜。GPIO26、33–37 被 SiP 内部 PSRAM 占用，工具会检查它们没有接线。

改了原理图后：重新导出网表，运行 `python3 -I tools/check_board_vs_netlist.py <新网表.json>`；不一致先改 `spec/board.json`，再运行 `python3 -I tools/gen_board.py`。生成的 `bsp_pins.h`、`board_config.h` 不要手改。

**状态灯颜色重映射**：首板点亮时如果红绿蓝顺序不对，改 board.json 里的 `led.color_nets`（例如把 `"red"` 指到 `"LED_B"`），再运行 `gen_board.py`，不用动代码。

## 构建档位

| 档位 | 命令前缀 | 内容 | 日志 |
|---|---|---|---|
| `bringup` 点亮 | `PEN_PROFILE=bringup tools/idf.sh …` | GPIO、ADC、LEDC、I2C 地址探测；按键自检灯和马达 | USB-Serial-JTAG |
| `link` 联调（默认） | `tools/idf.sh …` | TinyUSB：HID 鼠标/控制(v1)/配置 + CDC + UAC 麦克风；BMI270 指向；电量、振动、状态灯 | CDC 口 |
| `micpoc` 麦克风 POC | `PEN_PROFILE=micpoc tools/idf.sh …` | 联调档 + 主机开流即放行麦克风（设备名 `AI PEN Mic POC`）。**放宽规格 AUD 02，只烧台架板** | CDC 口 |
| `ble` 无线 | `PEN_PROFILE=ble tools/idf.sh …` | BLE HID 鼠标 + 电池服务。**仅编译通过，未实测** | USB-Serial-JTAG |

各档位的配置和构建目录分开：`firmware/sdkconfig.<档位>`（由 `sdkconfig.defaults` + `sdkconfig.<档位>.defaults` 生成）、`~/.cache/ai-pen-p1/build-<档位>`（不进 iCloud）。改了 `*.defaults` 之后要删掉对应的 `firmware/sdkconfig.<档位>` 再构建，否则旧值优先。

```bash
python3 -I tools/run_host_tests.py
```

```bash
tools/idf.sh build
```

```bash
tools/idf.sh -p /dev/cu.usbmodemXXXX flash
```

```bash
python3 -I tools/summarize_builds.py
```

最后一条把四个档位的构建结果汇总到 `reports/`。它读的是 `~/.cache/ai-pen-p1/build-<档位>.log`，构建时要这样留日志：`PEN_PROFILE=<档位> tools/idf.sh build > ~/.cache/ai-pen-p1/build-<档位>.log 2>&1; echo "exit=$?" >> ~/.cache/ai-pen-p1/build-<档位>.log`。

在 worktree 里首次构建要联网拉 `managed_components`（esp_tinyusb 1.7.6、tinyusb 0.21.0~2，版本由 `dependencies.lock` 锁定，和 E24 相同）。联调档烧完后 JTAG 口会消失，`monitor` 用不了，改用 `screen` 打开新的 CDC 口。

## 目录

| 路径 | 说明 |
|---|---|
| `spec/board.json` | 引脚、阈值、时序的唯一来源 |
| `tools/gen_board.py` | 生成 `bsp_pins.h`、`board_config.h`；`--check` 只比对 |
| `tools/check_board_vs_netlist.py` | board.json 与网表比对（PICO-1 引脚号表 + 固件依赖的外围接法） |
| `tools/run_host_tests.py` | 电脑端全部检查 |
| `tools/penctl.py` | 调参小工具（由 `e24ctl.py` 派生，多了 `power`、`vib`、`led`） |
| `tools/idf.sh` | 构建/烧录包装：锁定 v5.2.3 |
| `tools/summarize_builds.py` | 构建结果汇总 |
| `firmware/components/bsp_pen/` | 板级支持包：安全初始态、按键、VBUS、I2C、电量 ADC、马达、状态灯、深睡。E24 里叫 `bsp_e24`，这里改名并重写 |
| `firmware/components/aikey_core/` | 纯 C 逻辑。控制核心、协议、指向沿用 E24；新增 `battery.c`、`haptic.c`、`ledfx.c`；`devcfg.c` 加了三个操作码 |
| `firmware/components/bmi270_sensorapi/`、`imu_bmi270/` | 与 E24 相同 |
| `firmware/main/pen_svc.c` | 把电量、振动、状态灯的逻辑接到硬件，三个档位共用 |
| `firmware/main/bringup.c`、`link_app.c`、`ble_app.c` | 三个档位的主程序 |
| `firmware/main/ble_hid.c` | BLE HID 鼠标封装 |
| `tests/host/` | 单元测试（ASan/UBSan） |
| `tests/link_sim/` | [全链路模拟器](tests/link_sim/README.md)：真实固件 C 代码接真实上位机 JS |
| `reports/` | 构建摘要、电脑端测试结果 |

## 新增的驱动和服务

分层：能在电脑上测的逻辑放 `aikey_core`（纯 C），碰寄存器的放 `bsp_pen`，`main/pen_svc.c` 把两边接起来。`pen_svc` 的函数都只在主循环任务里调用。

### 上电安全态

`bsp_early_init()` 第一时间驱动：AMP_EN = 0、MOTOR_EN = 0、三路 LED = 1（灭）、I2S 三根线 = 0。先写电平再切方向。从复位到这一步之间这些脚是高阻，功放和马达靠板上 100k 下拉保持关。

### 按键

四个键到地，板上没有上拉，`bsp_early_init` 开内部上拉并等 500 µs 再读第一次。`gen_board.py` 会检查按键都标了内部上拉、都在 RTC 脚上。去抖和“启动时按住的键要先松开”仍由控制核心负责，和 E24 一样。

### VBUS 与电量

- `bsp_vbus_present()` 读 GPIO7；`pen_svc` 做 20 ms 去抖。TinyUSB 也用这个脚判断 USB 是否插着。
- 电量每 2 秒采一轮：ADC oneshot + 芯片校准数据，12 dB 衰减，一轮 16 个样本，去掉最高最低各 4 个后平均，乘分压比 2。马达转的时候不采。
- 百分比按单节锂电开路电压分段查表（3.30 V = 0，4.20 V = 100），只是粗略值，带载和充电中会偏。显示值做了平滑（四分之一步长，约 20 秒跟上阶跃）。
- 低电：连续 3 次低于 3.30 V 进入，连续 3 次高于 3.40 V 退出。进入时振一次“警告”（没插 USB 时）。
- 关机保护：没插 USB 且连续 3 次低于 3.10 V，联调档和无线档进深睡，**只有插 USB 能唤醒**（按键唤醒会让耗尽的电池反复开机）。点亮档只打日志不睡。
- 读数低于 2.50 V 视为没接电池或采样异常：标为无效，不报低电，也不进深睡。
- 充电由 TP4057 完成，固件不知道是否在充、是否充满，只知道 VBUS 在不在。
- 阈值都在 board.json 的 `battery` 里。用万用表标定后可以填 `trim_mv`。
- 联调档把电量写进状态报告原有的 `battery_mv`、`soc_q8`、`battery_valid` 字段，协议没改。

### 振动

MOTOR_EN 高 = 马达通电。两种驱动方式，都没在实物上调过：

| 方式 | 输出 | 说明 |
|---|---|---|
| ERM 扁平转子马达（默认） | 20 kHz PWM，占空比 = 强度 | 每次起转的头 15 ms 按 100% 助推 |
| LRA 线性马达（LD0832AA，235 Hz） | 235 Hz 方波，强度 100% = 50% 占空比 | 单管只能单向推，振感偏弱是预期内的 |

默认方式在 board.json 的 `haptic.default_mode`；`penctl.py vib --mode erm|lra` 可以不重烧直接对比。

| 样式 | 时序 | 用在哪 |
|---|---|---|
| 确认 `click` | 通 60 ms | 上位机发 FEEDBACK 命令时 |
| 连击 `double` | 通 50 / 停 80 / 通 50 | 目前只能手动触发 |
| 警告 `warn` | 通 180 / 停 120，共三下 | 进入低电 |
| 长振 `long` | 通 600 ms，强度 70% | 目前只能手动触发 |

保护有两层：样式逻辑在连续通电 1900 ms 时强制停，并冷却 500 ms；驱动层另有一个独立的硬件定时器在 2000 ms 强制关，主循环卡死也有效。限制的是**单次连续通电**，上位机反复触发时冷却后可以再振，长期占空比没有上限。上电后马达保持关。录音时不振（马达噪声会进麦克风）。

振动接进联调档只有两处：控制核心的 HAPTIC 事件（上位机 FEEDBACK 命令触发，协议没改）和进入低电。按键点击本身不振：鼠标左右键的按下不经过上位机，控制核心里也没有“点击确认”这类事件，硬加会改协议语义。

### 状态灯

| 优先级 | 状态 | 灯效 |
|---|---|---|
| 1 | 录音中（麦克风闸门已开） | 红色常亮 |
| 2 | 等麦克风稳定 | 红色快闪 |
| 3 | 硬件故障 | 品红每秒两闪 |
| 4 | 低电（没插 USB） | 红色每 2 秒闪一下 |
| 5 | 陀螺仪校准中 | 白色闪烁 |
| 6 | 插着 USB，未满 | 橙色呼吸 |
| 7 | 插着 USB，电压 ≥ 95% | 绿色常亮 |
| 8 | 上位机接管（无线档：已连接） | 青色常亮 |
| 9 | 待机 | 蓝色慢呼吸 |

亮度上限 40%（board.json 的 `led.max_percent`）。4 kHz PWM，输出取反，占空比 0 = 灭。“插着 USB”两档只是按 VBUS 和电压估的，不代表充电芯片的真实状态；真实的充电指示是板上那颗硬件红灯。

### 功放

NS4168 的 CTRL 由 AMP_EN 直驱。手册（纳芯威 V1.2）：0–0.4 V 关断，0.9–1.15 V 左声道，1.5 V–VDD 右声道。GPIO 只能给 0 或 3.3 V，所以开机时取右声道，提示音左右两槽写同样的样本。麦克风在接收方向的左槽，不受影响。开机后先送 40 ms 零再出声（board.json 的 `audio.amp_on_ms`）：手册里的启动时间还没核对，这个数是估的。

其余音频逻辑（隐私闸门、32 kHz 全双工、FIR 抽取、UAC2、提示音口令和 -30 dB 上限）和 E24 相同，见 [E24 README 的音频一节](../e24/README.md)。

## 上位机兼容

- **VID/PID 沿用 E24 的 0xCAFE / 0x4031**。现有上位机网页（`prototype/aikey-host`、`island-poc`）和 `e24ctl.py` 都按它找设备，改了就连不上。用产品名 `AI PEN P1` 和 bcdDevice `0x0201` 区分板型（E24 是 `0x0124`）。量产身份待分配。E24 和 P1 同时插在一台电脑上时，工具会连到先枚举到的那个。
- HID 报告描述符、v1 控制协议、配置通道 0x10–0x19 的含义都没变。全链路模拟器用真实上位机 JS 跑通了原有全部场景；E24 原版 `e24ctl` 的测试对着 P1 的固件 C 代码也全过。
- 硬件故障位里的“触觉”（bit2）在 P1 上不再置位，所以上位机会认为振动可用并下发 FEEDBACK。
- 配置通道新增三个操作码（帧格式见 `devcfg.h`）：

| 操作码 | 作用 | penctl 命令 |
|---|---|---|
| 0x1A | 读电量、VBUS、振动和灯的状态 | `power` |
| 0x1B | 振一次（口令 `VIB!`，样式、强度、驱动方式） | `vib --pattern click --strength 100 --mode default` |
| 0x1C | 设状态灯：自动 / 强制状态 / 强制颜色，可限时 | `led auto`、`led state recording`、`led rgb 255 0 0 --ms 2000` |

上位机网页还没有这三个操作的界面。`penctl.py` 其余命令和 `e24ctl.py` 相同（`info`、`wizard`、`tune`、`set`、`save`、`cal`、`mic`、`tone`、`dfu` 等），用法见 E24 README。不要加 `-I`，否则找不到用户目录里的 pyserial。

## 无线档（BLE）

**仅编译通过，未在实物上验证。**配对、重连、各系统兼容性都没测。

- NimBLE + IDF 自带的 `esp_hid` 组件：HID over GATT 鼠标（3 键相对鼠标，4 字节报告）+ 电池服务 + 设备信息服务。设备名 `AI PEN P1`。
- 配对用 Just Works（笔上没有屏幕和键盘），要求链路加密，绑定存 NVS。
- 指向核心、按键去抖、电量、状态灯和联调档共用；NVS 里的指向参数也共用，在联调档用 `penctl` 调好并 `save` 后，这里直接生效。
- L / R 是鼠标左右键。V、S 在本档没有功能。
- 没有做的：上位机 v1 协议和配置通道（只在 USB 上有）、麦克风、提示音、USB / BLE 自动切换。烧哪个档位就走哪条通道。
- 约 125 Hz 上报，没连上时不攒位移。
- 不影响其余三档：BLE 源码只在这个档位编译，其余档位不开蓝牙。

## 上板点亮清单（P1 首板）

先烧点亮档。每一步把实测结果记到任务归档；没测的项目不要写成通过。

1. **上电前**：万用表量 3V3 对地、VBAT 对地、VBUS 对地不短路。确认 U1 方向、Q2（N 管）和 Q1（P 管）没有贴反。
2. **不接电池，只插 USB**，电源开关拨到开。量 3V3 = 3.3 V ± 0.1 V。量 AMP_EN（GPIO47）、MOTOR_EN（GPIO48）为 0 V，状态灯不亮，马达不转，扬声器无声。
3. 烧录：`PEN_PROFILE=bringup tools/idf.sh -p <端口> flash monitor`。空片上电时 ROM 找不到程序会每隔几秒看门狗复位并重新枚举，这是正常现象，esptool 能直接连上。端口没出现就按住 SW6（BOOT）点一下 SW7（复位）。
4. 期望日志：
   - `AIPEN-P1 安全初始态：AMP_EN=0 MOTOR_EN=0 LED 灭`
   - `Flash 8192 KB，PSRAM 8192 KB -> PASS`（FAIL 说明 SiP 型号或 PSRAM 配置不对）
   - `电池 … mV | VBUS 存在`。没接电池时读到的是充电芯片的空载输出（约 4.2 V），不代表电池
   - `外设：振动 就绪 | 状态灯 就绪 | 电量 ADC 就绪`
   - `I2C 探测：BMI270 0x68 ACK`
   - 没有“启动时有键按住”。四个键都报按住 = 内部上拉没起作用
5. **状态灯**：上电后依次亮红、绿、蓝各 0.4 秒。顺序不对就按上面的方法改 `led.color_nets`。之后按 L 键逐个切换红 / 绿 / 蓝 / 白 / 自动。
6. **按键**：逐个按 L / R / V / S，每次按下、松开各出一条 `EDGE`，键位依次为 0x1 / 0x2 / 0x4 / 0x8。按住任意键再复位，应出现“启动时有键按住”，松开之前不产生动作。
7. **振动**：按 R 振一下，按 S 振两下，按 V 振三下。上电后不按键时马达不应该动。振动无力就试 LRA 方式（见第 11 步）。
8. **VBUS**：这一步要接上电池。拔插 USB，日志出现 `VBUS 拔出` / `VBUS 插入`（拔掉 USB 后 JTAG 口也没了，重新插上再看心跳里的 VBUS）。
9. **电量**：接电池，用万用表量电池电压，和心跳里的 `电池 … mV` 对比。差得多就看日志里的“离散”值（样本抖动大说明采样不稳），再考虑填 `trim_mv`。
10. 换烧联调档：`tools/idf.sh -p <端口> flash`，电脑上应出现鼠标、`AI PEN P1` HID、CDC 口和 `Held-key microphone`。静置约 1.2 秒，状态灯从白闪变成橙色呼吸（电压接近满电或没接电池时是绿色常亮），转动笔光标跟着动。
11. `python3 tools/penctl.py info` 看状态和电量；`penctl.py vib --pattern click --mode erm` 与 `--mode lra` 对比两种马达驱动；`penctl.py led state recording` 看红灯。
12. **麦克风**：`penctl.py mic`，左槽约 99%、右槽 0% 才对。
13. **功放**（先确认负载）：`penctl.py tone --hz 1000 --ms 200 --atten 40`。没声音就先量 AMP_EN 在播放时是否为 3.3 V；开头被吃掉就加大 `audio.amp_on_ms`。
14. **轴向**：`penctl.py wizard`。笔的 IMU 安装方向和 E24 不同，一定要跑一次再 `save`。
15. 无线档最后再试，并单独记录。

## 已知未验证项

以下都只有代码和电脑端测试，没有实物证据：

- 全部电气行为：上电安全态的实际波形、内部上拉下按键的抗干扰、AMP_EN 和 MOTOR_EN 在上电瞬间有没有毛刺。
- **NS4168**：3.3 V 的 CTRL 是否稳定落在右声道窗口、启动时间（40 ms 是估的）、3.3 V 逻辑电平对接电池供电功放的裕量。手册数值来自任务说明，本工程没有独立核对手册原文。
- **电量**：1M/1M 高阻分压下 ADC 的实际误差（输入漏电流可能带来几十毫伏偏差）、百分比曲线与实际电芯的吻合度、低电和关机阈值是否合适、LDO 压差下 3.3 V / 3.1 V 时系统是否还稳定。
- **电量采样对指向的影响**：每 2 秒在主循环里连续读 17 次 ADC，预计占用 1–2 ms，可能让一帧鼠标报告晚发；没有测量过。
- **振动**：两种驱动方式的实际振感、样式时长、起转助推时长、20 kHz PWM 下 N 管的发热；马达工作时对陀螺仪指向的干扰（目前没有做冻结处理）和对电池电压的拉低。
- **状态灯**：颜色与引脚的对应、各颜色的实际亮度和配比、40% 上限是否合适。
- **深睡**：进入、VBUS 唤醒、深睡电流都没测。`bsp_power_deep_sleep(true)`（V 键 + RTC 上拉唤醒）写了但目前没有调用方。
- **IDF v5.2.3 的接口**：LEDC `output_invert`、`ledc_stop` 的空闲电平、`ledc_set_freq` 在 20 kHz 与 235 Hz 之间切换、ADC 曲线拟合校准、`esp_sleep_enable_ext1_wakeup`，都是按头文件和文档写的，编译通过，运行行为没验证。
- **USB**：`vbus_monitor_io` 换到 GPIO7（分压输入）后枚举和拔插检测是否正常；CDC 发送缓冲从 512 加到 1024 字节。
- **无线档整体**：见上一节。
- 从 E24 继承、在 E24 上也标着未实测的项目（如 `dfu` 免按键进下载模式）在这里同样未实测。E24 上实测通过的结论（指向、麦克风）是那块板的，不能直接算到 P1 头上。
