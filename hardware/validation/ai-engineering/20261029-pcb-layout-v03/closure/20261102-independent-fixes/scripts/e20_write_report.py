from pathlib import Path
import json,shutil,datetime
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261102-independent-fixes';C=Path('/tmp/pack-v03-e20-cache');F=P/'manufacturing/20261103-main-r9-e20c-bare-prototype'
report='''# R9E20C 修改前后对比与打样验收报告

日期：2026-11-03。结论：**主板可用于裸板原型试制**；不是整机产品放行。未下单、未焊接或上电，没有把设计检查写成硬件实测。

[唯一打样包入口](../../manufacturing/20261103-main-r9-e20c-bare-prototype/README.md) · [原生交付工程](https://pro.lceda.cn/editor#id=99387c22eda1480dbc72a11b2276c97f) · [真实阶段截图GIF](E20C-真实阶段截图-非连续录屏.gif) · [装配与实体测试入口](E20C-手工装配与样板验收.md)

## 验收范围和版本

- 当前原理图为基线，旧REV_A为历史。保持双层、24×94.5×1.2mm板框、既定孔位和主要手工焊接布局；本轮没有重做按键小板layout。
- R9E19是修改前恢复点；E20为隔离修复过程；E20C是独立重导入并关闭重开的交付工程。原正式R9E19未被本轮几何覆盖，继续保留历史HOLD。
- E20C项目UUID：`99387c22eda1480dbc72a11b2276c97f`；主板`fee77b071a08564b`；完整原理图`e818a706e231756a`，包含P1/P2两页。
- 最后完整EPRO2又独立导入到`e2219daca505415e9a0e0d57bbb42d32`做交付包复验；这是99归档验证副本，不重复投板。
- 完成V4.1.78会话验证，网页刷新加载V4.1.93后再查：SCH/PCB依然零，65元件、269物理焊盘与73件完整原理图网表不变。没有主动切换规则以消除警告。

## 群聊意见：修改方案与已执行结果

群聊图片是待核实的外部建议。以下判断使用当前原生坐标、网络、CAM和原厂资料；没有把聊天语句直接当成设计规则。

|群聊意见/问题|修改方案|修改前|修改后及验收|
|---|---|---|---|
|USB差分大拐弯、换层过孔分离|缩短非必要补偿回环，调整R15及过孔，保留原差分长度规则|U9附近过孔相距2.651886mm，D+有7段补偿回环|过孔间距0.948684mm，回环删除；差分长度原规则±0.254mm通过|
|电源在差分线上方长距离平行|VBUS_FUSED分段绕开，保留邻近GND护线和回流|约29.5mm长投影重叠|长段已消除；仍有2.2mm D−段和1.4mm D+边缘段，后者投影宽仅0.020mm；透明保留，列入USB样板验证|
|3V3可以铺整块铜|只加宽明确的供电瓶颈，避免破坏邻网及GND|U1局部顶面供电颈0.6mm|加宽到0.8mm，底层0.6mm保持；没有盲铺整块电源铜|
|丝印和可装配性|移动R15位号，恢复同步后变小的R17/R18字高，补D1极性|R15标记不利阅读，器件同步会把60mil字体复位为45mil；D1阴极不清楚|R15位号重新放置；R17/R18恢复60mil；D1底面阴极竖条进入最终CAM且没有裁掉|
|开关下禁铜区|按ALPS图核查真实制造层|SW5一颗冗余GND过孔造成约0.13957mm²禁区侵入|两次移孔试验分别触发间距错误，均未采用；删除冗余孔，保留现有接地孔；SW5/6/7禁区铜面积均0|

![同坐标修改前后](E20C-before-after-routing.png)

上图由两版原生走线和过孔坐标绘制，**不是屏幕截图、录屏或阻抗仿真**。同一坐标窗口比较；红/蓝对应顶/底走线。

USB网络所有LINE中心线去重求和（包含支路，不能解释为端到端传播长度）：D+ 84.858959→81.572287mm；D−84.859298→81.569621mm。最终信号线宽0.30mm、中心距0.46mm、边距0.16mm。VBUS_FUSED宽0.4mm，网络线段总长60.280759→62.353553mm，过孔2→4。铜几何和DRC并不证明90Ω、USB眼图或主机枚举通过。

[精确轨迹指标](E20C-routing-metrics.json) · [剩余叠置坐标](E20C-review-followup-evidence.json)

## 13项库匹配警告如何清除

|位号|原问题|最终处理|状态|
|---|---|---|---|
|U6|器件/封装库属性失配|绑定真实DRV2605LDGSR、C527464目录封装，核对引脚/旋转/CAM|原生0|
|U10|器件/封装库属性失配|绑定真实TPS3808G01DBVR、C19653目录封装，核对引脚/旋转/CAM|原生0|
|U4、U5、D1、U8|原理图自建封装与采购器件目录关联不一致|原理图恢复真实器件目录关联；PCB用平台原生“特殊实例”保留已核验几何和来源|4项原生0|
|SW5、SW6、SW7|同上，目录焊盘不能直接当原厂推荐尺寸|原理图真实目录关联，PCB原生实例保留1.8×1.1mm焊盘及原厂禁铜区|3项原生0|
|SW1、SW2、SW3、SW4|暂停按键板的原理图库关联失配|恢复真实目录关联；本轮未放行其PCB布局|4项原生0|

保留真实料号、供应商编号和全部原生规则，没有删错/忽略/更改检查级别。U5的0.23mm铜焊盘、0.4mm间距及对应锡膏开口没有为了匹配旧目录而缩回0.184mm。

7颗原生特殊实例的META.source保持平台生成的来源；没有伪造公共库或宣称官方目录已修正。原理图曾在**全部73件Convert to PCB=yes时先取得0警告**。随后为了关联实际65实体主板，才将外置SW1–4/J9–12标为不转入主板；完整电路和采购信息仍保留。这是板级分配，不是用排除元件隐藏13项警告。

原生同步后逐个检查269个物理焊盘（含重复编号焊盘）；原规则哈希为`2bb1f36e59f607b30158339eb024651198e0a36d304ebf2902b484afb401214f`，与修改前一致。额外的R17/R18目录绑定替换有全几何等价证明。

## 验收结果

|检查|结果|证据|
|---|---|---|
|完整原理图原生DRC|Fatal/Error/Warning/Info均0；73件|[新版原生回读](E20C-v4193-SCH-readback.json)|
|主板原生DRC|0；65实体、269焊盘|[新版原生回读](E20C-v4193-main-readback.json)|
|网络/料号/规则/板框|通过静态一致性验证|[电气一致性报告](E20C-final-electrical-verification.json)|
|BOM/CPL|32采购分组、61颗采购件、65位置；J5–8为非采购焊线铜盘|[BOM/CPL核对](E20C-final-BOM-CPL-verification.json)|
|保存关闭重开+独立重导入|通过；SW3/4仅库命名空间变化，几何不变|[重导入报告](E20C-independent-reimport-verification.json)|
|完整EPRO2及独立封装库|完整P1/P2、板级关联、26活动封装+5继承底库；ZIP CRC通过，实际整包再次导入SCH/PCB零|[整包导入核验](E20C-final-project-export-verification.json)|
|制造层|顶/底铜、阻焊、锡膏跨导出几何对称差均0|[制造层差分](E20C-reimport-cam-geometry-delta.json)|
|焊盘/锡膏/开关禁铜|全部通过；解析精度差和修复记录保留|[CAM检查](E20C-final-cam-audit.json)|
|最终丝印|板外墨0、阻焊间距≥0.150012mm；65位号完整；仅GTO/GBO做制造裁剪|[丝印验收](E20C-final-silkscreen-validation.json)|
|D1阴极条|原生新增；CAM缺失面积0；其他制造层无变更|[极性修复核验](E20C-polarity-only-delta.json)|
|Claude Fable 5.1|真实模型调用核验通过；支持仅裸板原型试制|[完整复审](../../reports/fable51-e20c-final-review.md)、[闭环复审](../../reports/fable51-e20c-release-closure-r2-review.md)、[阻焊补证](../../reports/fable51-e20c-mask-addendum-review.md)|
|实体焊接/USB/充电/负载/EMC/结构|未实施，产品HOLD|[样板测试入口](E20C-手工装配与样板验收.md)|

说明：完整EPRO2序列化保留少量编辑器不展示的亚微米旧线段/默认记录，原始文本直接比较曾失败。已实际重导入同一个完整文件，平台加载后除DOCHEAD外的原生源字段全部一致、规则未变、269焊盘一致、SCH/PCB均0；因此不是删除原始差异后人为判通过。最终CAM相对本次原生文件除两面丝印外字节相同；跨两次原生导出的时间戳/光圈文本不同，不声称跨导出SHA相同。

## 仍明确记录的工程差异

- U6阻焊外扩实测约0.051mm，对比TI示例0.05MAX有约0.001mm差异。Fable复审支持裸板试制，不能写成名义值完全一致。
- **U10阻焊开窗实测是1:1铜边开窗，外扩约0±0.000003mm**。撤回早先0.0508mm/“0代表默认”假设。TI示例.07MAX仅是上限，不能证明板厂全部工艺适配；制板沟通中明示1:1开窗，若板厂提出调整，核对后再接受，不能不受控改铜或改细间距开口。[实际GTS量测](E20C-measured-U6-U10-mask.json)
- R15铜边距约0.35mm，原生0.3mm规则不变；与[嘉立创FR4锣边0.2mm能力](https://jlcpcb.com/capabilities/pcb-capabilities/)核对。本项不是整机装配公差链验收。
- L1采购**XFL4020-222MEC、2.2µH**。历史相容封装名带XAL4030-332MEC，不得按封装名误购3.3µH。
- USB剩余2.2mm与1.4mm投影段没有SI实测。保留邻近GND护线；样板需枚举、下载及边沿验证。

## 真实截图与制造预览

![最终侧边栏与主板检查](14-E20C-final-delivery-sidebar.jpg)

![完整原理图新版原生零警告](13-E20C-delivery-SCH-v4193-zero.jpg)

![最终制造层预览](E20C-final-CAM-preview.png)

上两张是实际软件截图；第三张由最终CAM渲染，不是实物照片。两面制造预览使用共同XY投影，底面文字自然镜像；装配编号图另按元件面观察镜像，见装配入口。

GIF为真实阶段截图回放，**非连续录屏**。部分API修复/失败没有同期截图，已用原始JSON/日志保存，未补造画面；04/05文件名虽含before-3V3，但拍摄时已修改，明确排除为“修改前”证据。

## 侧边栏与文件使用

- 使用`01-PACK-V03-R9E20C-裸板试制可用`工程内的`01交付-E20C主板-仅裸板试制` → `01打样PCB-E20C-双层-DRC0`。
- `02完整原理图-E20C-原生0警告`包含P1/P2；`99归档-P2迁移来源-不单独交付`只是迁移片段，已折叠，不能单独用于电路验收或打板。
- 原R9E19、E20隔离过程、完整包复验项目均属于历史/恢复/验证来源；不把任意同名PCB或旧Gerber混入本次订单。
- 工厂只上传唯一交付目录的`PACK-V03-R9E20C-2L-FAB-CAM.zip`。原始未裁剪丝印的native包留作审计，不作为本次上传包。
'''
(D/'E20C-修改前后对比与打样验收.md').write_text(report)
# additional current-version machine check
old=json.loads((C/'E20C-marker-reopened-final.json').read_text())['result'];new=json.loads((C/'E20C-v4193-main-readback.json').read_text())['result'];a=json.loads((C/'E20C-clean-SCH-reopened-final.json').read_text())['result'];b=json.loads((C/'E20C-v4193-SCH-readback.json').read_text())['result'];assert old['components']==new['components'] and old['pins']==new['pins'] and a['netlist']==b['netlist'] and new['drc']==b['drc']==[]
(D/'E20C-v4193-verification.json').write_text(json.dumps({'pass':True,'editor_version':'4.1.93','pcb_drc':new['drc'],'schematic_drc':b['drc'],'all_components_and_269_pads_equal':True,'all_73_schematic_components_and_nets_equal':True},indent=2))
print('report + V4.1.93 proof generated')
