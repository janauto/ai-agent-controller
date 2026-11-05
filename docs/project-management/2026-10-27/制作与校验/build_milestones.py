"""Project-specific milestone map and task register; no engineering sources are changed."""
from pathlib import Path
import csv,json,hashlib,zipfile,textwrap
from collections import Counter
from PIL import Image,ImageDraw,ImageFont
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

OUT=Path(__file__).resolve().parent.parent
ROOT=OUT.parents[2]
FONT='/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Regular.otf'
BOLD='/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Bold.otf'
if not Path(BOLD).exists():BOLD=FONT

GATES=[
('G0','产品与场景冻结','部分选择已确认 其余待定','macOS先行；大屏圈画并指挥AI改代码；确定首个编辑器/Agent、范围、验收指标、人员和预算。','产品负责人','G0范围评审：一份可执行PRD和验收用例，系统/目标工具/首版边界明确。'),
('G1','ID与核心体验确认','已有候选 待实物体验','统一外观基线；用握持白模验证四键、掌带和站立长按；确定CMF方向和电脑端关键交互。','产品与ID负责人','外观和键位有一致签核，白模与交互评审问题有处理结论，关键包络形成联合约束。'),
('G2','工程设计与软件MVP就绪','已有工程基础 待整合','MD、选型、PCB、固件、通信协议与macOS App并行；可制造文件和软件最小闭环准备就绪。','结构 电子 软件负责人','同一版本的装配/CAD、BOM、电路、固件、App与接口表匹配；打样输入完整。'),
('G3','首台工程样机可联调','待采购打样与组装','采购来料、PCBA和壳体打样、板级上电、组装、烧录标定；建立样机编号和版本记录。','电子与装配负责人','至少一台有版本追溯的样机可上电、连接并上报输入；遗留问题清楚，可进入EVT执行。'),
('G4','EVT工程验证通过','待实物验证','真实控制器接入Mac和首个目标代码工具，完成圈画、语音、提案、两次确认、应用与撤销。','测试与软硬件负责人','核心用例和故障恢复按G0指标通过；阻断问题关闭；原始证据、允许遗留和评审结论齐全。'),
('G5','DVT设计验证与冻结','后续阶段','按修订设计验证功能性能、可靠性、人体工学、装配公差和macOS发布候选；完成设计冻结。','研发与质量负责人','所选设计和适用验证计划达标；ID/MD/BOM/固件/App一致；变更纳入控制。'),
('G6','PVT试产验证通过','后续阶段','验证SOP、治具、烧录标定、生产测试和追溯；按试产计划记录数量、良率与不良闭环。','制造与质量负责人','试产工艺可复现、生产测试有效；数量及良率达到项目约定门槛；试产评审放行。'),
('G7','MP量产交付与维护','后续阶段','冻结量产文件和软硬件版本，完成安装和使用材料、发布与售后；建立变更和问题反馈流程。','项目与交付负责人','产品、软件、工厂文件和用户资料一致，交付放行有人签核，后续升级恢复和支持有责任人。'),
]

# ID, gate, stream, task, dependencies, output/acceptance, proposed role, current status, priority.
TASKS=[
('P01','G0','产品定义','确认首发电脑系统','','macOS先行；具体支持版本与机型在P04中明确','产品','已确认 2026-10-27','P0'),
('P02','G0','产品定义','确认首版主场景','','站立大屏前圈画并指挥AI修改代码','产品','已确认 2026-10-27','P0'),
('P03','G0','软件','确定首个代码编辑器和Agent','P02','选择各一个首版目标，验证实际可用的接入方式与执行回执','产品 软件','待决策','P0'),
('P04','G0','产品定义','冻结首版范围与系统边界','P01,P02,P03','PRD写明支持的Mac环境、连接模式、功能边界、模型/服务及交付物','产品 系统','已有材料 待收敛','P0'),
('P05','G0','测试','确定验收指标与测试任务','P04','明确成功率、延迟、漂移、误触、握持、功耗续航等测法和门槛；不虚填数值','产品 测试','待完成','P0'),
('P06','G0','项目管理','指定负责人资源预算与排期','P04','指定实际负责人，登记工时预算、采购长交期和各G节点计划日期','项目','待完成','P0'),
('I01','G1','ID','统一外观与键位设计基线','P04','解决C背键入口与ID01重建记录冲突；明确一个可签核版本','产品 ID','有候选 存在冲突','P0'),
('I02','G1','ID','制作握持白模并完成体验评审','I01,P05','记录手型、触达、按键力、长按疲劳、掌带与重量分布，闭环关键问题','ID 测试','待实物验证','P0'),
('I03','G1','交互','冻结完整交互与异常状态','P04','L/R、侧键、扳机、圈画/录音互斥、两次确认、退出和失联状态有统一定义','交互 固件 软件','已有原型 待系统确认','P0'),
('I04','G1','交互','完成macOS端关键流程评审','I03,P03','连接和权限引导、圈画叠层、锁定目标、转写预览、对比、应用、撤销均可评审','交互 软件','已有网页演示 待产品方案','P0'),
('M01','G2','MD','完成器件与机构联合堆叠','I01,H01','主板、电池、天线、USB、麦克风、开关、LRA与线束有可实现的位置和净空','结构 电子','旧结构有检查 新壳待适配','P0'),
('M02','G2','MD','完成按键装配固定与公差设计','M01,I02','键帽、导向、预压、止挡、支架、螺钉和装配路径完成原生设计与检查','结构','待整合验证','P0'),
('M03','G2','MD','完成声光射频和维修接口设计','M01','声道密封、灯窗、天线馈线、USB受力、复位和掌带固定有明确方案','结构 电子','待完成','P0'),
('M04','G2','MD','形成可打样结构源文件与图纸','M02,M03,H02','原生CAD、尺寸公差、装配图及打样导出一致，重开回读和必要运动检查通过','结构','有原生外观 无完整制造放行','P0'),
('H01','G2','选型','完成器件和供应商选型闭环','P04','核对电池包、完整天线、开关和连接器等规格、尺寸公差、报价与交期','电子 采购','有候选 待供应商确认','P0'),
('H02','G2','硬件','完成匹配目标结构的电路和PCB','M01,H01','原生工程、焊盘网络、板框孔位、器件高度和叠层一致，相关ERC/DRC通过','电子 结构','已有设计检查 新装配待核对','P0'),
('H03','G2','硬件','完成DFM与可测试性评审','H02','工厂确认贴装装配约束；测试点、烧录和标定接口、治具需求有方案','电子 制造 测试','待评审','P1'),
('H04','G2','硬件','发布首轮打样文件包','H03,M04','BOM、Gerber、钻孔、贴片坐标、接线图与原生版本一致，经审查可交给供应商','电子','最终制造输出待完成','P0'),
('S01','G2','软件APP','确定macOS App架构与实现路线','P04,I04','明确App、后台服务、UI与系统接口职责；有可安装的开发版','软件','现有本地工作台 待App产品化','P0'),
('S02','G2','软件APP','实现大屏圈画和目标上下文锁定','S01,I03','验证多屏、缩放、全屏/窗口坐标和焦点切换；不能把截图自动等同真实文件上下文','软件','沙盒有基础 跨应用待完成','P0'),
('S03','G2','设备通信','实现并验证Mac设备通信服务','F01,S01','按首版范围完成USB HID/UAC、BLE控制、Wi-Fi音频、ACK、重连和归属的接口及夹具检查；实体联调在G3后执行','软件 固件','有适配器与回环 待设备实测','P0'),
('S04','G2','软件APP','确定语音识别与模型调用方案','P04,S01','明确本地/云端路线、成本和数据边界；保持说话、松开停收和转写纠错可运行','软件','有本地模型基础 待产品方案','P0'),
('S05','G2','目标工具适配','接通首个编辑器与Agent','P03,S01','目标文件/选区能可靠读取；可发请求并取得真实执行状态和错误回执','软件','跨应用与真实目标适配待完成','P0'),
('S06','G2','目标工具适配','实现预览确认应用与撤销','S05,S04','两次独立确认、真实差异、版本冲突检查、应用读回和可验证撤销接入首个工具','软件','本地文本已验 目标工具待接入','P0'),
('S07','G2','系统适配','完成macOS权限与驱动路线验证','S01,P01','按实际API需求验证麦克风、屏幕录制、辅助功能和蓝牙权限；记录是否需要独立驱动','软件','待新App实机验证','P0'),
('S08','G2','软件APP','完成开发版安装配置与诊断','S03,S07','新Mac可安装运行开发版，连接/配置/诊断用夹具检查；实际设备接入留在EVT；发布签名路线已定','软件 测试','待完成','P1'),
('F01','G2','固件','冻结设备与App协议及兼容规则','I03,P04','报告、命令、会话、租约、错误、配置、音频、版本兼容有同一协议源和用例','固件 软件','已有协议和原生测试 待产品接口冻结','P0'),
('F02','G2','固件','完成实际外设驱动联调准备','F01,H02','IMU、PDM、按键、电量、灯光、LRA和故障停收的构建与夹具检查齐全','固件','已有构建 待实物联调','P0'),
('F03','G2','固件','确定升级恢复与产测入口','F01,H03','定义升级失败恢复、配对/网络配置、烧录和标定流程；OTA是否首版单独决定','固件 软件 制造','待补齐产品流程','P1'),
('A01','G3','选型组装','采购并组织PCBA和壳体打样','G2','下单输入版本清楚；样机数量预算和交期已批准；不在本规划任务中自动采购','采购 电子 结构','待执行','P0'),
('A02','G3','选型组装','完成样件与来料检查','A01','核对PCB、元件、电池、外壳和线束规格及关键尺寸，异常有记录','质量 电子 结构','待执行','P0'),
('A03','G3','硬件','完成板级上电与最小通信','A02,F02','按测试计划验证电源、烧录、基础输入和通信，记录电流与异常','电子 固件','待实物执行','P0'),
('A04','G3','MD与装配','完成首台整机组装与修配记录','A03,M04','按图装配，线束、支撑、机构和维修访问可检查；修配差异回写来源','结构 装配','待执行','P0'),
('A05','G3','整机','建立首样版本追溯与联调包','A04,S08,F03','样机编号、BOM/CAD/固件/App版本、校准记录和首样问题表对应','项目 测试','待完成','P0'),
('E01','G4','EVT软件整机','执行macOS主场景端到端验收','G3,S02,S06','用真实设备在选定代码工具内圈画、语音、提案、双确认、写入读回与撤销','软件 固件 测试','待实物验证','P0'),
('E02','G4','EVT软件整机','执行异常互斥与恢复回归','E01','失联、松扳机、失焦、权限拒绝、旧上下文、迟到回执、重复输入不导致误写或持续收音','软件 固件 测试','桌面有用例 设备端待执行','P0'),
('E03','G4','EVT性能','实测指向收音和无线表现','G3,P05','记录漂移、居中、延迟、真实收音和握持无线表现，按已定阈值评估','固件 电子 测试','待执行','P0'),
('E04','G4','EVT硬件','实测供电温升与结构装配','G3,P05','按计划记录功耗、充电/温升、续航、装配和按键行程；样机版本可追溯','电子 结构 测试','待执行','P0'),
('E05','G4','EVT体验','完成目标用户站立任务试用','E01,E03','用任务成功率、误触、疲劳、学习成本和对比工作方式记录体验结论','产品 ID 测试','待执行','P1'),
('E06','G4','阶段评审','关闭EVT阻断问题并评审','E02,E04,E05','阻断问题关闭；剩余风险和修订责任明确；给出进入DVT的结论','项目 测试','待执行','P0'),
('D01','G5','DVT设计','根据EVT问题修版并冻结联合设计','G4','ID/MD/PCB/BOM/固件/App版本同步，改动影响和回归范围明确','研发 产品','后续阶段','P1'),
('D02','G5','DVT验证','执行设计可靠性与适用要求验证','D01,P05','按项目计划验证机械寿命、公差、功能性能、环境/可靠性及目标市场适用项','质量 测试 研发','后续阶段','P1'),
('D03','G5','DVT软件','验证macOS发布候选与分发','D01','按选定分发方式验证签名/公证、安装升级卸载、兼容性和权限异常；恢复方案可用','软件 测试','后续阶段','P1'),
('D04','G5','阶段评审','完成DVT用户与设计放行','D02,D03','任务指标达标，设计问题闭环，冻结文件和生产导入输入一致','项目 研发 质量','后续阶段','P1'),
('V01','G6','PVT工艺','完成工艺SOP治具和生产测试','G5','装配、烧录、标定、测试、返工和追溯过程可由制造团队复现','制造 质量 研发','后续阶段','P2'),
('V02','G6','PVT执行','执行约定批量试产并记录数据','V01','明确试产数量，逐台记录生产测试、良率、不良和返工；不预填产量及目标良率','制造 质量','后续阶段','P2'),
('V03','G6','PVT供应','复核供应成本交期与替代料','V02','试产BOM成本、供应能力和变更/替代料验证流程齐全','采购 项目','后续阶段','P2'),
('V04','G6','阶段评审','完成PVT问题闭环和量产评审','V02,V03','实际试产数据达到约定门槛，工艺与质量问题关闭或有批准处置','项目 制造 质量','后续阶段','P2'),
('R01','G7','MP量产','冻结量产发布与变更基线','G6','生产文件、BOM、固件、App、测试程序与序列追溯版本一致','项目 研发 制造','后续阶段','P2'),
('R02','G7','MP交付','完成安装使用与服务资料','G6','快速上手、权限引导、连接说明、隐私说明、故障诊断、维修和升级恢复资料齐全','产品 软件 服务','后续阶段','P2'),
('R03','G7','MP发布','完成交付检查与发布放行','R01,R02','量产、软件分发和产品交付经责任人放行；本规划不自动发布或部署','项目 产品 质量','后续阶段','P2'),
('R04','G7','持续维护','建立售后问题和升级闭环','R03','问题分级、兼容性维护、日志反馈、版本回退和工程变更有负责人和处理机制','服务 软件 研发','后续阶段','P2'),
]

SOURCE_FILES=[
('REV A工程说明','engineering/rev-a/README.md','已有原生设计与软件基础，明确没有样机。'),
('逐项需求','engineering/rev-a/spec/requirements.json','结构、电气、固件、电脑端与实物验收状态。'),
('整体状态','engineering/rev-a/reports/rev-a-status.json','整体IN_PROGRESS，机械候选引用仍落后于REV04。'),
('ID01外观说明','engineering/rev-a/mechanical/id01-reference/README.md','REV04仅外观重建与回读，内部装配尚需重配。'),
('电脑端说明','engineering/rev-a/host/README.md','本地文本与真实模型/文件操作，跨应用和设备实测待完成。'),
('交互约定快照','docs/软硬件交互图-2026-09-16/README.md','核心交互和两次确认；线上钉钉正文未重读。'),
('工程接口表','docs/engineering/05-接口与待定项.md','电池、天线、开关、板框和机构等阶段约束与冲突。'),
('当前项目入口','AGENTS.md','C背键与后续外观记录冲突需统一，不能静默改设计。'),
]
WEB=[
('Apple System Extensions','https://developer.apple.com/system-extensions/','DriverKit系统扩展与驱动运行在用户空间；独立驱动需评估能力和权限。'),
('Apple 麦克风权限','https://support.apple.com/guide/mac-help/control-access-to-the-microphone-on-mac-mchla1b1e1fe/mac','App的麦克风访问由系统权限管理。'),
('Apple 辅助功能权限','https://support.apple.com/guide/mac-help/allow-accessibility-apps-to-access-your-mac-mh43185/mac','需要控制其他应用的能力应结合辅助功能权限与实际接口验证。'),
]

def wrap(s,font,width):
    lines=[];cur=''
    for c in s:
        if c=='\n':lines.append(cur);cur='';continue
        if font.getlength(cur+c)>width and cur:lines.append(cur);cur=c
        else:cur+=c
    if cur:lines.append(cur)
    return lines

def draw_map():
    im=Image.new('RGB',(2560,1740),'#f8fafb');dr=ImageDraw.Draw(im)
    ink='#102532';muted='#4d626e';line='#bdcbd3';blue='#145b80';amber='#99621a'
    def tx(x,y,t,size=34,color=ink,bold=False,maxw=None):
        f=ImageFont.truetype(BOLD if bold else FONT,size)
        lines=wrap(t,f,maxw) if maxw else t.split('\n')
        for l in lines:dr.text((x,y),l,font=f,fill=color);y+=int(size*1.43)
        return y
    tx(75,45,'AI Agent 控制器 项目里程碑地图',58,bold=True)
    tx(78,135,'首版已确认：macOS · 站立大屏圈画并指挥 AI 修改代码',33,blue)
    tx(78,193,'2026-10-27 规划版   当前：已有设计与软件基础，待完成范围收敛、ID / MD、选型和首样',29,muted)
    tx(78,272,'现在到首台样机',38,bold=True)
    xs=[78,695,1312,1929];w=550;h=240;y=345
    for i in range(4):
        g=GATES[i];x=xs[i];dr.rounded_rectangle((x,y,x+w,y+h),radius=16,fill='#fff5e5' if i<3 else '#edf4f8')
        tx(x+24,y+17,g[0]+'  '+g[1],33,bold=True,maxw=w-40)
        tx(x+24,y+84,g[2],27,amber if i<3 else blue,maxw=w-45)
        short=['系统、主场景已定\n首个编辑器 / Agent待定','外观基线、握持白模\n四键与App核心体验','MD + BOM + PCB\n固件 + macOS App','采购打样、上电与组装\n样机编号和版本追溯'][i]
        tx(x+24,y+133,short,29,muted)
        if i<3:
            yy=y+h//2;dr.line((x+w+9,yy,xs[i+1]-12,yy),fill=line,width=4);dr.polygon([(xs[i+1]-12,yy),(xs[i+1]-27,yy-9),(xs[i+1]-27,yy+9)],fill=line)
    tx(78,630,'G0后并行推进，在G2汇合；G3后用真实设备完成验证',31,blue)
    lanes=[
      ('产品与交互','目标工具与验收指标','ID白模与交互确认','首版范围与版本冻结','主场景体验检查'),
      ('ID / MD','外观和键位基线','器件堆叠与装配方案','公差、线束、图纸与打样','整机装配与修配记录'),
      ('电子与固件','供应商与关键器件','匹配壳体的PCB和协议','制造输入、构建与恢复','板级上电与外设联调'),
      ('macOS软件','编辑器 / Agent接入探路','App、通信服务、系统权限','圈画、转写、双确认与撤销','设备与真实代码工具联调'),
    ]
    for j,row in enumerate(lanes):
        yy=705+j*93
        dr.line((78,yy+78,2480,yy+78),fill='#dce4e9',width=2)
        tx(78,yy,row[0],30,bold=True)
        for i,t in enumerate(row[1:]):tx(410+i*520,yy,t,27,muted,maxw=490)
    tx(78,1125,'从工程样机到可交付产品',38,bold=True)
    y=1200
    summaries=[('真实Mac整机闭环','功能、异常、性能和体验'),('修版与设计验证','可靠性、装配、App候选版'),('工艺和试产验证','治具、标定、良率与追溯'),('量产发布与持续维护','软件分发、使用资料和服务')]
    for i in range(4):
        g=GATES[i+4];x=xs[i];dr.rounded_rectangle((x,y,x+w,y+235),radius=16,fill='#edf4f8')
        tx(x+24,y+18,g[0]+'  '+['EVT','DVT','PVT','MP'][i],38,bold=True)
        tx(x+24,y+83,summaries[i][0],32,blue)
        tx(x+24,y+144,summaries[i][1],27,muted,maxw=w-45)
        if i<3:
            yy=y+118;dr.line((x+w+9,yy,xs[i+1]-12,yy),fill=line,width=4);dr.polygon([(xs[i+1]-12,yy),(xs[i+1]-27,yy-9),(xs[i+1]-27,yy+9)],fill=line)
    tx(78,1490,'MD = 机械结构设计，位于前期工程开发；MP = 量产交付。',32,bold=True)
    tx(78,1550,'关键前提：目标编辑器 / Agent、外观基线、电池与天线供应、App适配路线、负责人和预算。',28,muted)
    tx(78,1610,'阶段顺序不代表已通过。计划日期、样机数量、指标门槛待负责人确认后填入。',28,muted)
    im.save(OUT/'项目管理里程碑地图.png')

def write_data():
    gs=[]
    for idx,g in enumerate(GATES):gs.append(dict(zip(['里程碑ID','里程碑','当前状态','工作范围','建议牵头角色','放行条件'],g))|{'前置里程碑':GATES[idx-1][0] if idx else '', '实际负责人':'','计划开始':'','计划完成':'','实际完成':'','证据链接':''})
    ts=[]
    for t in TASKS:ts.append(dict(zip(['任务ID','归属里程碑','专业','任务','依赖','交付物与验收','建议角色','状态','优先级'],t))|{'实际负责人':'','计划开始':'','计划完成':'','预计工时':'','证据链接':''})
    for name,rows in [('里程碑清单.csv',gs),('任务清单.csv',ts)]:
        with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    sources=[{'title':title,'path':p,'sha256':hashlib.sha256((ROOT/p).read_bytes()).hexdigest(),'scope':scope} for title,p,scope in SOURCE_FILES]
    data={'date':'2026-10-27','confirmed_by_user':{'platform':'macOS先行','primary_scenario':'站立大屏前圈画并指挥AI修改代码'},'interpretation':{'ID':'工业设计','MD':'本轮按机械结构设计使用','MP':'量产交付'},'milestones':gs,'tasks':ts,'source_files':sources,'official_references':WEB,'notes':'状态来自当前项目文件；没有重跑工程测试。任务数量不等于进度百分比。建议角色尚未指派到个人。'}
    (OUT/'里程碑数据.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    mmd='''flowchart TB
    G0["G0 产品与场景冻结<br/>macOS 与大屏AI编程已确认"] --> G1["G1 ID与核心体验确认"]
    G0 --> SEL["选型与供应商确认"]
    G0 --> APP["macOS App与目标代码工具适配"]
    G1 --> MD["MD 机械结构与装配设计"]
    SEL --> MD
    SEL --> EE["电路 PCB与可制造文件"]
    MD --> EE
    G0 --> FW["固件 通信协议与系统适配"]
    MD --> G2["G2 联合设计与软件MVP就绪"]
    EE --> G2
    APP --> G2
    FW --> G2
    G2 --> G3["G3 采购打样与首台样机组装"]
    G3 --> G4["G4 EVT 真实整机工程验证"]
    G4 --> G5["G5 DVT 修版与设计验证冻结"]
    G5 --> G6["G6 PVT 工艺与试产验证"]
    G6 --> G7["G7 MP 量产交付与维护"]
'''
    (OUT/'项目管理里程碑地图.mmd').write_text(mmd)
    return gs,ts,sources

def style_doc(d):
    s=d.sections[0];s.page_width=Cm(21);s.page_height=Cm(29.7);s.left_margin=Cm(1.9);s.right_margin=Cm(1.9);s.top_margin=Cm(1.6);s.bottom_margin=Cm(1.6)
    for st in d.styles:
        for b in list(st._element.iter(qn('w:pBdr'))):b.getparent().remove(b)
        if st.type not in (1,2):continue
        st.font.name='Noto Sans CJK SC';st.font.color.rgb=RGBColor(0,0,0)
        ff=st._element.get_or_add_rPr().rFonts
        for a in list(ff.attrib):del ff.attrib[a]
        for a in ['ascii','hAnsi','eastAsia','cs']:ff.set(qn('w:'+a),'Noto Sans CJK SC')
    for n,v in [('Normal',10.5),('Title',23),('Heading 1',16),('Heading 2',12)]:d.styles[n].font.size=Pt(v)
    d.styles['Normal'].paragraph_format.line_spacing=1.17;d.styles['Normal'].paragraph_format.space_after=Pt(7)
    foot=s.footer.paragraphs[0];foot.alignment=2;foot.add_run('AI Agent 控制器　 ')
    el=OxmlElement('w:fldSimple');el.set(qn('w:instr'),'PAGE');foot._p.append(el)

def table(d,headers,rows,widths):
    tab=d.add_table(rows=1,cols=len(headers));tab.autofit=False
    for i,w in enumerate(widths):tab.columns[i].width=Cm(w)
    for c,h in zip(tab.rows[0].cells,headers):c.text=h
    for ri,values in enumerate(rows):
        for c,v in zip(tab.add_row().cells,values):c.text=str(v)
    for ri,row in enumerate(tab.rows):
        for ci,c in enumerate(row.cells):
            c.width=Cm(widths[ci]);tc=c._tc.get_or_add_tcPr()
            borders=OxmlElement('w:tcBorders')
            for edge in ['top','left','bottom','right']:
                e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
            tc.append(borders);sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E7EEF3' if ri==0 else 'FFFFFF');tc.append(sh)
            margins=OxmlElement('w:tcMar')
            for e in ['top','left','bottom','right']:
                x=OxmlElement('w:'+e);x.set(qn('w:w'),'90');x.set(qn('w:type'),'dxa');margins.append(x)
            tc.append(margins)
            for p in c.paragraphs:
                p.paragraph_format.line_spacing=1.1;p.paragraph_format.space_after=Pt(2)
                for r in p.runs:r.font.size=Pt(9.5);r.bold=ri==0
        if ri==0:
            x=OxmlElement('w:tblHeader');row._tr.get_or_add_trPr().append(x)
    d.add_paragraph()

def make_doc(gs,ts,sources):
    d=Document();style_doc(d)
    def page(title):
        if d.paragraphs:d.add_page_break()
        d.add_paragraph(title,'Title')
    def para(t):d.add_paragraph(t)
    def h(t):d.add_heading(t,2)
    page('AI Agent 控制器项目里程碑地图')
    para('2026年10月27日　macOS先行　主场景为站立大屏前圈画并指挥AI修改代码')
    d.add_picture(str(OUT/'项目管理里程碑地图.png'),width=Cm(17.1))
    h('目前处于哪里')
    para('已有外观与电气工程、可编译固件、本地工作台和桌面验证基础；ID尚需统一基线，MD和实际器件装配待完成，跨应用及实体链路待打通。现有资料明确没有样机，不能把工程文件或软件样例通过等同EVT放行。')
    h('接下来最关键的三件事')
    para('确定首个编辑器与Agent接入；确认ID并联合完成MD与关键器件选型；把macOS App、设备通信服务和真实代码工具适配汇合到首台工程样机。')
    page('从场景定义到首台工程样机')
    para('G0至G3是近期主线。ID、MD、电子和软件可并行迭代，在联合输入和验收条件满足后形成里程碑。')
    for g in GATES[:4]:
        h(g[0]+' '+g[1]);para(g[3]);para('放行条件：'+g[5])
    h('前期依赖关系')
    para('场景与首版范围决定App和协议；ID包络与实际器件选型共同决定MD；MD、PCB和线束必须联合检查。目标代码工具接入验证可提前进行，避免等硬件组装后才发现无法取得上下文或执行回执。')
    para('G2的软件MVP可以先用夹具或开发接口验证，真实控制器闭环在G3首样后进入G4；G3只要求可联调，不提前宣称全部功能已通过。')
    page('从EVT到量产交付')
    for g in GATES[4:]:
        h(g[0]+' '+g[1]);para(g[3]);para('放行条件：'+g[5])
    h('阶段命名与计划边界')
    para('本地图把ID作为工业设计、MD作为机械结构设计，位于EVT前并与选型协同。量产阶段使用MP。此前资料包末尾“08 MD”只是含义未确认的占位，后续应归并到硬件下的MD并以MP标识量产，避免误读。')
    para('具体日期、样机数量、预算和指标阈值尚未确定。先指定负责人、评估人力及采购长交期，再给里程碑排日期；文档中的建议角色不是已指派的人员。')
    page('macOS软件交付范围')
    para('首版验收以真实控制器与首个代码工具的任务闭环为中心。已有本地文本工作台可复用，但还需补齐用户安装、全局交互、真实工具接入及设备联调。')
    table(d,['模块','需要交付','验收重点'],[
      ('桌面App','安装与首次连接、设置、圈画叠层、转写、差异预览与确认','多屏/缩放/焦点切换正确；用户知道当前目标与收音状态'),
      ('设备通信服务','按首版范围支持USB、BLE控制和Wi-Fi音频；版本和诊断','ACK、输入归属、租约、重连不重放；松扳机立即停收'),
      ('系统适配与驱动路线','验证系统接口、权限与是否需要额外驱动','新Mac上可安装连接；权限拒绝、撤销和重新授予可恢复'),
      ('代码工具适配','一个编辑器与一个Agent的实际接入','上下文来自真实文件/选区；应用有真实回执，失败不报成功'),
      ('语音与模型方案','本地或云端方案、数据边界、错误与超时处理','真实硬件音频可转写，用户可改错，取消不继续执行'),
      ('确认与撤销','发送、应用两次独立确认，读回与冲突检查','预览不写文件；目标变更时拒绝覆盖；撤销不破坏后续修改'),
    ],[2.8,7.2,7.2])
    h('配套驱动需要先拆清职责')
    para('先验证系统现有设备接口与用户态通信服务能否满足首版，再依据实测决定是否开发独立驱动；“配套驱动”不等于必须写内核扩展。Apple说明DriverKit驱动运行在用户空间，部署相关能力需另做权限与分发评估。依据见末页Apple官方资料。')
    para('麦克风、屏幕录制、辅助功能和蓝牙访问按实际功能与API需要验证。安装版App与现有浏览器样例的权限行为需要分别测试；首版不承诺已适配全部Mac环境。')
    page('ID MD选型和组装交付范围')
    table(d,['工作线','本轮应补齐','目前限制'],[
      ('ID工业设计','唯一外观/键位基线、CMF方向、握持白模、用户任务体验','C入口与ID01重建记录冲突未统一；外观重建不等于体验通过'),
      ('MD机械结构','元件堆叠、按键机构、公差、支撑紧固、声光射频与线束、装配图','新壳内部要重新适配；旧DESIGN12通过不转移为新壳通过'),
      ('选型与供应','电池包、完整天线与馈线、开关、连接器、实际供应商资料和交期','尺寸、容量、按压力和空间不能只凭概念占位判定'),
      ('电路与PCB','与结构一致的板框孔位/器件高度、相关ERC/DRC、DFM、测试点','已有板级检查，但完整USB通道、实物电气和最终制造输出仍待闭环'),
      ('采购打样与组装','核对来料、板级上电、PCBA与壳体装配、烧录标定、修配记录','尚无首台工程样机；装配可行性和实际操作手感待验证'),
    ],[2.8,7.2,7.2])
    h('G2发布到G3的输入包')
    para('同一修订的原生CAD与图纸、BOM和供应资料、PCB与制造文件、接线图、固件/App开发版本、协议与配置说明、上电联调和验收计划。交换文件与截图附在源文件旁，不能代替可维护的原生工程。')
    h('首样之后需要补做的测量')
    para('指向漂移和居中、端到端响应、真实麦克风识别、无线握持、功耗续航和充电温升、按键行程/误触、装配公差、站立握持疲劳。测试条件和门槛先由G0定义，再在EVT和DVT留存证据。')
    page('近期优先任务与项目管理方式')
    table(d,['优先任务','预期交付','建议牵头'],[
      ('选定首个编辑器和Agent','一次真实读取上下文与执行回执的接入验证','产品 软件'),
      ('完成PRD与验收指标','首版范围、支持Mac环境、用例和指标门槛','产品 测试'),
      ('确认ID唯一基线','外观/键位版本与白模评审结论','产品 ID'),
      ('联合MD与关键器件选型','供应规格与装配包络匹配的联合方案','结构 电子 采购'),
      ('定义App与通信服务架构','App/服务/权限/目标工具适配边界与开发版','软件 固件'),
      ('制定首样与资源计划','实际负责人、工作量、样机数量预算、采购交期','项目 采购'),
    ],[5.4,8.4,3.4])
    h('里程碑如何跟踪')
    para(f'附件包含{len(GATES)}个里程碑和{len(TASKS)}项任务。每项任务记录专业、依赖、验收、建议角色、优先级和当前状态，实际负责人、工时、日期和证据链接留待分配。任务数量不用于计算工程完成率。')
    para('G0到G2有现成基础，但都未整体放行。每次更新只在交付物和证据满足时改变状态；阶段放行同时检查硬件、固件、App、协议和目标工具版本。')
    h('本轮已经确认与仍待决定')
    para('已经确认：macOS先行；站立大屏圈画并指挥AI修改代码。仍待决定：首个编辑器和Agent、支持机型/系统版本、ID基线、App实现与分发路线、语音/模型路线、量化指标、负责人、预算和计划日期。')
    page('事实依据与使用说明')
    para('本图的现状判断来自下列项目材料与本轮用户确认；规划任务表示需要开展的工作，不表示已执行。既有资料以2026年10月5日工程状态为主，本轮未重跑CAD、电路、固件或设备测试。')
    table(d,['项目依据','源文件','适用范围'],[(title,path,scope) for title,path,scope in SOURCE_FILES],[2.5,8.2,6.5])
    page('系统适配的官方依据')
    para('以下资料用于界定系统接口与权限评估的工作范围，具体采用路线由首版App及样机测试确定。')
    for title,url,scope in WEB:para(title+'\n'+url+'\n'+scope)
    para('核对日期：2026年10月27日。官方接口说明不构成本项目设备兼容性证明；具体支持范围须以新App及样机实测确定。')
    d.core_properties.author='';d.core_properties.title='AI Agent 控制器项目里程碑地图';d.core_properties.subject='macOS与大屏AI编程 首样 EVT DVT PVT MP'
    d.save(OUT/'项目管理里程碑地图.docx')

def validate(gs,ts):
    ids={r['任务ID'] for r in ts};gids={r['里程碑ID'] for r in gs};assert len(ids)==len(ts)
    graph={r['任务ID']:[x for x in r['依赖'].split(',') if x] for r in ts}
    for v in graph.values():assert set(v)<=ids|gids
    visiting=set();done=set()
    def dfs(x):
        if x in done:return
        assert x not in visiting,'dependency cycle '+x
        visiting.add(x)
        deps=graph.get(x,[])
        # Gate completion depends on every task assigned to it.
        if x in gids:deps=[r['任务ID'] for r in ts if r['归属里程碑']==x]
        for dep in deps:dfs(dep)
        visiting.remove(x);done.add(x)
    for x in graph:dfs(x)
    report={'status':'PASS','milestones':len(gs),'tasks':len(ts),'dependencies':'Valid and acyclic including gate completion','confirmed_tasks':[r['任务ID'] for r in ts if r['状态'].startswith('已确认')],'engineering_tests_rerun':False,'scope':'Planning artifact consistency only'}
    (OUT/'制作与校验/数据校验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    gs,ts,sources=write_data();validate(gs,ts);draw_map();make_doc(gs,ts,sources)
    print('Generated map, Word, Mermaid, JSON and CSV files.')

if __name__=='__main__':main()
