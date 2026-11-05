from pathlib import Path
import json,shutil,datetime,hashlib
c=Path('/tmp/pack-v03-e21-cache');p=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');e=p/'closure/20261103-audio-crosstalk/E24-scoped'
for pattern,sub in [('e24*','attempts'),('E24-*','checks')]:
 for f in c.glob(pattern):
  if f.is_file() and f.suffix!='.epro2':shutil.copy2(f,e/sub/f.name)
r=json.loads((c/'E24-BCLK-local-reopen.json').read_text())['result'];assert r['drc']==[] and r['closed'] and r['saved']
diff=json.loads((c/'E24-baseline-actual-diff.json').read_text());assert len(diff)==1 and diff[0][0]==['LAYER','["LAYER",57]'];old,new=diff[0][1:];assert {k:v for k,v in old.items()if k!='locked'}=={k:v for k,v in new.items()if k!='locked'}
assert json.loads((c/'E24-reopen-actual-diff.json').read_text())==[]
(e/'checks/E24-scope-reopen-verification.json').write_text(json.dumps({'checked_at':datetime.datetime.now().astimezone().isoformat(),'saved':True,'closed_reopened':True,'native_drc':[],'reopened_non_poured_semantics_equal':True,'baseline_changes':['LINE','VIA','POURED','DOCHEAD','LAYER57.ratline.locked true to false (UI state, not copper/rule)'],'other_records_equal':True,'release':'HOLD'},indent=2))
(e/'README.md').write_text('''# E24 当前阶段与纠正记录 — 暂缓发板

当前项目 05-E24小步音频整改-勿打板，UUID `584e735356994bad95ca9e4e224750d0`，PCB `fee77b071a08564b`。保持双层铜、板框、元器件位置/封装/BOM/网络/规则不变。最新保存关闭重开，原生完整 DRC 为零，源文件语义一致。尚不是发板放行。

## 指标纠正
早期 BCLK 分析漏计 USB_D_PLUS_MCU / USB_D_MINUS_MCU，仅统计连接器侧 USB，所得 1.241 mm 不能当全 USB 最小间距。包含四个 USB 网段后，基线 BCLK 为 0.1669 mm，已回退的首次试改为 0.3200 mm；此前称该试改没有间距收益的结论撤回。首次试改仍已实际撤销，原生记录合并导致首次按计划 ID 回退断言失败，后按实际差异回退 51 条/恢复 10 条，复验与基线一致。失败和旧统计保留用于追溯，不再作为当前验收。

## 真实修改与结果
1. MIC 主干：解除与 USB 的长投影重叠，联动两段 BCLK。原生出现 2 项 GND 连接错误，补一条短跨层地桥后归零，并保存重开和完整工程导出。
2. MIC 局部：去掉 R3 周围 U 形绕行，原生 DRC 0，保存重开通过。全 USB 最小 XY 铜间距 0.5587 mm；线段总长 27.9184→31.2002 mm，过孔 0→6，增加过孔的回流风险待独立审查。
3. 功放 WS 下绕路：替换原 57.6277 mm 局部路径为约 39.7681 mm，联动 SPK_DIN/I2C_SDA。出现 4 项 GND 连接错误，用两段短地桥修复后完整 DRC 0。全网线段总长 84.6552→66.7956 mm，过孔 4→10。
4. BCLK 局部过孔从 (5.6,77.75) 移至 (5.95,78.4) mm，旧 USB 邻近点改善，完整 DRC 0；但另一处 R16 仍使全网最小投影间距仅 0.1740 mm，不能宣称全网隔离通过。
5. 最新保存重开 DRC 0。范围检查第一次断言失败：飞线层 LAYER57 的 locked 从 true 变 false，属于界面锁定状态变化；已记录实际差异。其余非 LINE/VIA/POURED/DOCHEAD 记录均与基线相同，原生规则未修改。没有扩大忽略范围以掩盖差异。

## 尚未解决 / 不采用的尝试
- WS MCU 主干仍与 USB 投影重叠；固定现布局搜索再次失败（739227 个展开状态），不代表不可布线的数学证明。没有把失败路径写回。
- 改 BCLK 通道、临时移动 IMU 过孔等离线试探未打开完整通道，均未写回。
- GPIO47 替代 WS 的离线假设遇 USB_VBUS_PRESENT 阻挡，未闭环；没有改原理图、GPIO 或固件接口。
- 0.508 mm 为离线隔离筛查目标，不是原生规则；XY 最小间距不等于串扰/阻抗实测，跨层正交和长距离平行需分别审查。
- 当前新增过孔/回流/USB 及音频完整评估、实际 Fable 5.1 最终复审、最终 CAM 更新、实体测试尚未完成。

## 证据
[全网指标](checks/E24-current-full-USB-metrics.json)、[保存重开与范围核验](checks/E24-scope-reopen-verification.json)、[原生保存重开](checks/E24-BCLK-local-reopen.json)、[当前完整原生工程](../E24-BCLK-local-recovery.epro2)。checks 保留每次 API 输入/输出，attempts 保留离线路由/失败日志。恢复包不代表可发板。当前制造入口继续 HOLD。
''')
(c/'fable-e24-stage-prompt.txt').write_text('''请以实际 Claude Fable 5.1 只读复核 E24 当前局部音频整改，先给策略/风险反馈，不放行。读 closure/20261103-audio-crosstalk/E24-scoped/README.md、checks/E24-current-full-USB-metrics.json、checks/E24-scope-reopen-verification.json；必要时读取 checks/E24-BCLK-local-geometry.json 的真实 source/pins 或 attempts 脚本。用户必须双层、手工焊接，不放宽原生规则、不屏蔽。当前原生完整 DRC 0 且保存重开，MIC 0→6 via、WS 4→10 via，布局未变，WS MCU 主干仍与 USB 跨层投影重叠，BCLK另一处到R16最小XY0.174mm。请重点：1) 区分同层间距/跨层投影、长平行/局部正交、全网长度/支路长度；别仅用最小XY一数判电气结论。2) 检查是否以增加过孔和地切割换DRC0，具体列真正必须修与待测。3) 在现GPIO不改、双层下，建议下一次最小局部布局/通道调整，说明哪些只是待验证假设；已多次固定布局A*失败，不要建议盲目重复。4) 当前阶段明确不具备最终放行条件。输出中文具体可执行意见及证据位置，约1500字。不要改文件，不将后续不存在的实物测试作已通过，不错误引用E23废弃布局，当前U3位于(约3.5,68.5),U4(8.5,42) TOP。''')
print(e)
