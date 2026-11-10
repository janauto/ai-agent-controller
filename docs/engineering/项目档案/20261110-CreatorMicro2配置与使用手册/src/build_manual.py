#!/usr/bin/env python3
"""Build the offline guide from the recorded Creator Micro 2 setup evidence."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import base64, copy, csv, hashlib, html, json, re, shutil
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
EVIDENCE = ROOT / 'evidence'
BACKUPS = ROOT / '配置备份'
NAME = 'Creator Micro 2 配置与快捷键使用手册'
STAMP = '2026-11-10'
SOURCE_ROOT = Path('/Users/linxiansheng/CodexLocal/CreatorMicro2-setup-20261110')
FONT = '/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Regular.otf'
SOURCES = [
 ('S1','OpenAI 官方 Codex Micro 使用说明','https://learn.chatgpt.com/docs/features/codex-micro','按键行为、电脑麦克风、旋钮模式、状态灯与权限排障；适用于兼容设备的应用功能。'),
 ('S2','Work Louder Creator Micro 2 设置说明','https://www.worklouder.cc/setup/creator-micro-2','触摸切层、六层灯态、连接与配置工具。'),
 ('S3','Work Louder 团队关于 Codex 专用层的回复','https://feedback.worklouder.cc/p/creator-micro-2-codex-compatibility-needs-clarification-and-graceful-fallback-2','2026-07-29 历史厂商回复：兼容固件与专用层均需要；其中旧测试版版本不是本次安装版本。'),
 ('S4','Input 1.1.0 官方发布页','https://github.com/worklouder/input-releases/releases/tag/v1.1.0','本次下载配置工具的版本与官方来源。'),
 ('S5','Creator Micro 2 固件 0.6.3 官方发布页','https://github.com/worklouder/cm-v2-fw-releases/releases/tag/v0.6.3','本机读取到的固件版本；本次没有刷写固件。'),
]
KEYS = []
positions = ['第一排左中','第一排右中','第二排最左','第二排左中','第二排右中','第二排最右']
for i,pos in enumerate(positions):
 KEYS.append(dict(id=f'K{i+1:02}',pos=pos,label=f'对话 {i+1}',function=f'第 {i+1} 个近期对话',how='按一下选择对应的近期对话，并把 ChatGPT 窗口带到前台。对应关系会随近期对话更新而变化，并非永久固定项目。',evidence='截图设置＋官方说明；未逐键实测',code=f'KV_OAI_AG{i:02}',kind='agent'))
KEYS += [
 dict(id='K07',pos='第三排最左',label='快速模式',function='切换 Fast 模式',how='闪电图标。切换当前对话的 Fast 模式；实际可用性以应用显示为准。',evidence='截图图标＋官方默认；未实测',code='KV_OAI_ACT06',kind='command'),
 dict(id='K08',pos='第三排左中',label='批准',function='批准当前请求',how='圆圈对勾。当前对话出现可批准请求时执行批准；并非所有确认框都由它处理。',evidence='截图图标＋官方默认；未实测',code='KV_OAI_ACT07',kind='command'),
 dict(id='K09',pos='第三排右中',label='拒绝',function='拒绝当前请求',how='圆圈叉号。拒绝当前对话等待处理的请求。没有待处理请求时可能无动作。',evidence='截图图标＋官方默认；未实测',code='KV_OAI_ACT08',kind='command'),
 dict(id='K10',pos='第三排最右',label='新聊续接',function='在新聊天中继续',how='分支箭头图标。以应用的“在新聊天中继续”命令衔接当前对话；不是单纯发送消息。',evidence='截图图标＋官方默认；未实测',code='KV_OAI_ACT09',kind='command'),
 dict(id='K11',pos='最下排左键',label='按住说话',function='录音并转为文字',how='按住麦克风键说话，松开结束。声音来自电脑当前输入设备。用户已确认可以录音并转写。文字准备好后再发送。',evidence='截图绑定＋用户实测确认',code='KV_OAI_ACT10',kind='voice'),
 dict(id='K12',pos='最下排中键',label='待核对',function='具体动作待核对',how='截图中只显示空心圆；“使用独立的麦克风键”已开启，因此它与 K11 分开绑定。未展开其动作，不能推定为空键、第二录音键或其他功能。',evidence='截图图标；动作未展开',code='KV_OAI_ACT11',kind='unknown'),
 dict(id='K13',pos='最下排右键',label='发送',function='发送输入框消息',how='ChatGPT 标志图标。发送当前输入框已经准备好的内容，包括语音转写结果；发送前检查文字。',evidence='截图图标＋官方默认；未实测',code='KV_OAI_ACT12',kind='command'),
]
SETTINGS = [
 ['活动配置','Codex','设备通信回读确认 profile_index = 1'],
 ['活动按键层','第 1 层 ChatGPT 专用层','设备通信回读确认 layer_index = 1'],
 ['智能体按键','近期对话','用户设置截图'],
 ['旋钮','编辑器导航','用户设置截图；对应官方 Composer navigation'],
 ['麦克风键','按住说话','截图设置；录音和转写已由用户确认'],
 ['独立麦克风键','开启','用户设置截图；K11 与 K12 可分别绑定'],
 ['单击聚焦 ChatGPT','开启','用户设置截图'],
 ['亮度与自动调暗','100% 与 3 分钟','用户截图快照；并非本轮重新回读'],
 ['系统声音输入','MacBook Air 内建麦克风','系统界面核查；用户随后确认使用电脑麦克风'],
]
CONTROLS = [
 ['旋钮左转／右转','移动输入区控件或选项焦点','截图为编辑器导航；不能直接写成调节思考深度'],
 ['旋钮短按','打开或选择当前聚焦控件','官方对当前模式的说明；未实机逐项验证'],
 ['旋钮长按','默认打开 Micro 设置','自定义长按动作可覆盖默认；本次未单独验收'],
 ['摇杆向上','官方默认切换 Plan 模式','用户截图未展开四方向绑定，当前实际动作待核对'],
 ['摇杆向右','官方默认前进到下一历史页面','用户截图未展开四方向绑定，当前实际动作待核对'],
 ['摇杆向下','官方默认显示或隐藏侧边栏','用户截图未展开四方向绑定，当前实际动作待核对'],
 ['摇杆向左','官方默认返回上一历史页面','用户截图未展开四方向绑定，当前实际动作待核对'],
 ['左下触摸区轻触','在当前配置已有的按键层间循环','最终 Codex 配置只有 1 层；不会再有多个层可循环'],
 ['左下触摸区长按','进入连接模式','Pro 型号支持蓝牙通道选择；不是切层动作'],
 ['后部按钮','Pro 型号电源／睡眠控制','按一下开机；开机后按一下睡眠；长按约 2 秒关机，按官方说明操作'],
]
LIGHTS = [
 ['上灯亮','第 1 层'],['中灯亮','第 2 层'],['下灯亮','第 3 层'],
 ['上＋中亮','第 4 层'],['中＋下亮','第 5 层'],['三灯全亮','第 6 层'],
]
RGB = [['白','空闲'],['蓝','正在处理'],['绿','已完成且有未读更新'],['琥珀','等待输入或批准'],['红','错误'],['熄灭','该键没有分配对话']]
STEPS = [
 ('确认设备数据连接','用 USB 数据线连接。系统已识别 Creator Micro 2 的普通键盘与专用控制接口。能打字只证明输入通路存在。'),
 ('完成应用权限','为当前新版 ChatGPT 开启输入监控，并核查麦克风权限。系统验证由用户在本机完成；没有记录密码。'),
 ('核对应用实际设置','用户截图显示已连接、输入监控已允许；近期对话、编辑器导航、按住说话、独立麦克风键和单击聚焦均已设置。'),
 ('准备官方 Input 工具','从厂商官方发布库下载 Input 1.1.0 arm64，检查开发者签名和 Apple 公证。为 Input 单独授权输入监控。'),
 ('先导出原配置','在 Profiles 菜单导出 Default。原第 1 层是 C 至 M 等普通字符键；导出文件作为恢复点，不覆盖。'),
 ('安装官方专用预设','在 Input 的 Preset 页找到 Work Louder 发布的 ChatGPT Layer preset，选择 Install。新版入口在预设库，添加层菜单当时没有 Codex 选项。'),
 ('创建并激活最终配置','第一次把预设放进 Default 第 5 层后，用户仍未用通。随后导入只含 ChatGPT 层的独立 Codex 配置，并将其设为活动配置。'),
 ('以设备与用户两端验收','设备写入响应成功，回报 profile_index 1、layer_index 1；退出 Input 后，用户确认能够录音并转写。其他按键没有逐一验收。'),
]
FAILURES = [
 ['只根据能打字判断连接','普通字符正常，语音功能不工作','区分 USB 识别、应用连接、当前活动配置和实际功能四个层面。'],
 ['把第 1 层当成充分条件','第 1 层原本保存着普通字母','层号没有固定功能；要检查该配置中真实保存的键码。'],
 ['把应用截图的已连接当成动作已生效','权限与电量正常，但按键仍输入字符','应用识别设备不代表设备正在用专用控制层。'],
 ['在 Default 第 5 层安装后过早宣布完成','界面与导出有专用层，用户仍反馈打字','设备随后回报仍使用原配置第 1 层；最终激活独立 Codex 配置。'],
 ['尝试拖动专用层排序','专用层曾移动到 Default 第 3 位，未形成最终方案','保留尝试历史；最终方案不依赖该位置。Default 原字母层保留，其他层号不保证与最初完全相同。'],
 ['期待键盘本体采集声音','录音使用的是电脑麦克风','键盘无内置麦克风；麦克风图标键负责启动电脑的语音输入。'],
]
TROUBLE = [
 ['按键又输入字母','在 Input 中检查活动配置是否为 Codex，再看专用层是否存在；仅看三颗灯不足以判断配置名称。'],
 ['按键没有反应','先让聊天窗口在前台，核对设备连接及输入监控；再确认当前对话是否满足动作触发条件。'],
 ['显示录音却听不到声音','检查系统设置中的麦克风权限、声音输入设备和输入音量；键盘本身不提供录音麦克风。'],
 ['应用未连接或需要权限','核对当前新版应用的输入监控；重启应用并重新连接设备；按官方建议检查键盘工具冲突。'],
 ['Input 一直读取设备数据','先保留现有配置，重新连接后再读；本次曾出现读取与重连错误，不能用清空配置作为通用处理。'],
]

def font(size): return ImageFont.truetype(FONT,size)
def centered(draw,box,text,size,fill='#ffffff'):
 x1,y1,x2,y2=box; lines=text.split('\n'); f=font(size); lh=int(size*1.45)
 y=(y1+y2-len(lines)*lh)/2
 for line in lines:
  w=draw.textlength(line,font=f);draw.text(((x1+x2-w)/2,y),line,font=f,fill=fill);y+=lh

def diagrams():
 im=Image.new('RGB',(1400,920),'#f8f6f0');d=ImageDraw.Draw(im)
 d.text((46,30),'13 颗按键位置图',font=font(38),fill='#172b3c')
 d.text((46,90),'位置编号示意 · 依据用户截图重绘 · 不是新的应用截图',font=font(22),fill='#566574')
 d.rounded_rectangle((280,142,1120,842),radius=52,fill='#182a38')
 xy={}; step=180;x0=340;y0=200
 layout=[['dial','K01','K02','stick'],['K03','K04','K05','K06'],['K07','K08','K09','K10'],['sensor','K11','K12','K13']]
 lookup={k['id']:k for k in KEYS}
 for row,cells in enumerate(layout):
  for col,k in enumerate(cells):
   x=x0+col*step;y=y0+row*148;box=(x,y,x+154,y+126)
   if k in ['dial','stick','sensor']:
    label={'dial':'旋钮\n导航与选择','stick':'摇杆\n四方向','sensor':'触摸区\n旁有三灯'}[k]
    d.ellipse(box,fill='#314b5d');centered(d,box,label,21,'#dde8ed')
   else:
    info=lookup[k];color='#236a86' if info['kind']=='agent' else '#3b5566'
    if info['kind']=='voice':color='#187d66'
    if info['kind']=='unknown':color='#9c6b23'
    d.rounded_rectangle(box,radius=19,fill=color,outline='#99aeb5',width=2)
    d.text((x+13,y+7),k,font=font(20),fill='#dce8ed');centered(d,(x,y+34,x+154,y+126),info['label'],23)
 d.text((45,876),'当前活动配置 Codex   ｜   唯一按键层 ChatGPT   ｜   绿色键已完成用户语音验证',font=font(24),fill='#172b3c')
 im.save(ASSETS/'按键位置示意.png')
 im=Image.new('RGB',(1400,245),'#f8f6f0');d=ImageDraw.Draw(im)
 words=[('手指按住','键盘语音键'),('采集声音','电脑或外接麦克风'),('处理语音','ChatGPT 转写'),('检查后发送','输入框中的文字')]
 for i,(a,b) in enumerate(words):
  x=20+i*350;d.rounded_rectangle((x,32,x+310,198),radius=14,outline='#236a86',width=3,fill='#ffffff')
  d.text((x+22,52),a,font=font(29),fill='#172b3c');d.text((x+22,114),b,font=font(22),fill='#526473')
  if i<3:d.text((x+318,83),'→',font=font(29),fill='#236a86')
 im.save(ASSETS/'语音链路示意.png')

def table(doc, headers, rows, widths, fs=9.5):
 t=doc.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
 for i,w in enumerate(widths):t.columns[i].width=Cm(w)
 for i,h in enumerate(headers):t.rows[0].cells[i].text=h
 for row in rows:
  cells=t.add_row().cells
  for i,v in enumerate(row):cells[i].text=str(v)
 for ri,row in enumerate(t.rows):
  for ci,cell in enumerate(row.cells):
   cell.width=Cm(widths[ci]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   pr=cell._tc.get_or_add_tcPr(); borders=OxmlElement('w:tcBorders')
   for edge in ['top','left','bottom','right']:
    e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
   pr.append(borders);margin=OxmlElement('w:tcMar')
   for edge in ['top','left','bottom','right']:
    e=OxmlElement('w:'+edge);e.set(qn('w:w'),'55' if edge in ['top','bottom'] else '85');e.set(qn('w:type'),'dxa');margin.append(e)
   pr.append(margin);shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'243D50' if ri==0 else ('F2F5F7' if ri%2==0 else 'FFFFFF'));pr.append(shade)
   for p in cell.paragraphs:
    p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1.02
    if ci==0:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for r in p.runs:r.font.size=Pt(fs);r.font.bold=ri==0;r.font.color.rgb=RGBColor.from_string('FFFFFF' if ri==0 else '202B33')
  trPr=row._tr.get_or_add_trPr();cant=OxmlElement('w:cantSplit');trPr.append(cant)
 repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
 doc.add_paragraph().paragraph_format.space_after=Pt(1)
 return t

def para(doc,text,style=None):return doc.add_paragraph(text,style)
def heading(doc,text):doc.add_heading(text,level=1)
def newpage(doc,title):doc.add_page_break();heading(doc,title)

def build_docx():
 doc=Document();sec=doc.sections[0]
 sec.page_width=Cm(21);sec.page_height=Cm(29.7);sec.top_margin=Cm(1.65);sec.bottom_margin=Cm(1.55);sec.left_margin=Cm(1.65);sec.right_margin=Cm(1.65)
 for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3']:
  s=doc.styles[name];s.font.name='Noto Sans CJK SC';s.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC');s.font.color.rgb=RGBColor(0,0,0)
 normal=doc.styles['Normal'];normal.font.size=Pt(10);normal.paragraph_format.line_spacing=1.13;normal.paragraph_format.space_after=Pt(5)
 doc.styles['Title'].font.size=Pt(26);doc.styles['Title'].font.bold=True
 doc.styles['Heading 1'].font.size=Pt(18);doc.styles['Heading 1'].paragraph_format.space_after=Pt(10)
 doc.styles['Heading 2'].font.size=Pt(12)
 doc.styles['Heading 2'].paragraph_format.space_before=Pt(6);doc.styles['Heading 2'].paragraph_format.space_after=Pt(3)
 header=sec.header.paragraphs[0];header.text='CREATOR MICRO 2  /  配置与使用档案';header.runs[0].font.size=Pt(8)
 foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.RIGHT
 foot.add_run('2026-11-10   ·   v1.0   ·   ')
 field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
 doc.add_paragraph(NAME,'Title');para(doc,'配置复盘  ·  可视化速查  ·  按键功能表', 'Subtitle')
 para(doc,'最终已激活独立的 Codex 配置，第 1 层为 ChatGPT 专用层。用户已实际确认可以录音并转写。原 Default 字母配置仍保留；其他快捷键没有逐项实测。')
 doc.add_picture(str(ASSETS/'按键位置示意.png'),width=Cm(16.9))
 para(doc,'日常使用：打开当前 ChatGPT 桌面应用，保持 Codex 配置，按住 K11 说话，松开结束，核对文字后发送。')
 doc.add_picture(str(ASSETS/'语音链路示意.png'),width=Cm(16.9))
 para(doc,'键盘没有内置麦克风。麦克风图标键是启动录音的控制键，声音来自电脑、耳机或外置麦克风。',None)
 newpage(doc,'配置过程与可复现操作')
 para(doc,'这是本次实际走通的流程。厂商历史回复中的旧测试版号仅用于解释兼容性；本次使用 Input 1.1.0，设备读取到的固件为 0.6.3，没有刷写固件。')
 for i,(title,body) in enumerate(STEPS,1):
  doc.add_heading(f'{i}  {title}',2);para(doc,body)
 para(doc,'完成判据：设备识别正常 ＋ 权限允许 ＋ 专用配置实际激活 ＋ 用户按键后能录音与转写。前三项正常不能替代最后一项。')
 newpage(doc,'十三颗按键功能表')
 para(doc,'面向键盘正面，旋钮在左上、摇杆在右上。编号见首页示意。K11 已由用户确认录音和转写；K12 待核对；其余动作依据截图和官方说明，尚未逐键实测。')
 key_rows=[]
 for i,k in enumerate(KEYS):
  use=f'单击选择并聚焦第 {i+1} 个近期对话；槽位随近期对话更新。' if k['kind']=='agent' else k['how']
  key_rows.append([f"{k['id']}\n{k['pos']}",k['function'],use])
 table(doc,['编号与位置','功能','使用方法'],key_rows,[2.7,3.1,11.9],9.1)
 newpage(doc,'旋钮摇杆与当前设置')
 table(doc,['控制件','作用','当前依据与边界'],CONTROLS,[3.3,6.2,8.2],9.0)
 doc.add_heading('当前应用设置快照',2)
 table(doc,['项目','当前值','依据'],SETTINGS[:7],[3.6,5.0,9.1],8.7)
 para(doc,'K12 的动作没有展开确认，摇杆四方向也未展开。本文如实保留待核对项；不把官方默认映射写成已验证的个人配置。')
 newpage(doc,'指示灯与快速排障')
 para(doc,'三颗小灯表示当前配置内的层号。层号不是固定功能名称；Default 的第 1 层可打字，而最终 Codex 的第 1 层是专用控制层。当前 Codex 只有一层。')
 table(doc,['三灯位置','表示的层'],LIGHTS,[8.5,9.2],9.2)
 doc.add_heading('六个对话键的 RGB 状态',2)
 table(doc,['颜色','含义'],RGB,[4,13.7],9.0)
 doc.add_heading('症状与处理入口',2)
 table(doc,['症状','下一步'],TROUBLE,[4.2,13.5],8.6)
 newpage(doc,'失败修正与恢复方法')
 table(doc,['尝试或误判','实际结果','修正结论'],FAILURES,[4.0,4.6,9.1],8.7)
 doc.add_heading('恢复与重新启用',2)
 for t in [
  '1  在 Input 中先导出当前配置，再进行恢复；不要覆盖已有备份。',
  '2  恢复原字母配置时，导入 CreatorMicro2-before-Codex-20261110.json，并选择恢复后的 Default 配置。',
  '3  重新启用本次专用配置时，导入 CreatorMicro2-Codex-profile.json；确认只含 ChatGPT 一层，并设为活动配置。',
  '4  现有 Codex 配置仍在时，直接选择并激活它即可；不必反复导入。导入可能产生新配置，按界面确认。',
  '5  等待 Input 完成写入，再退出配置工具，回到聊天测试录音。恢复文件恢复的是设备层，不保证恢复应用中个人动作绑定。',
 ]:para(doc,t)
 newpage(doc,'证据范围归档与官方来源')
 table(doc,['项目','证据与结果'],[
  ['设备固件','Input 读取为 0.6.3；本次没有更新固件。'],
  ['配置工具','官方 Input 1.1.0 arm64；开发者签名及 Apple 公证检查通过。'],
  ['最终实际活动状态','Input 通信日志确认 profile_index 1、layer_index 1；Codex 配置只含 ChatGPT 层。'],
  ['语音实测','用户明确回复“已经能录音并转写”；收音设备为电脑麦克风。'],
  ['快捷键表证据','用户两张设置截图、官方说明和专用键码配置；除语音外未逐个触发验收。'],
  ['资料缺口','无完整连续录屏；K12 动作和摇杆方向未展开核对；蓝牙及跨重启稳定性未测试。'],
 ],[4.0,13.7],9.3)
 para(doc,'归档目录包含 PDF、可编辑 Word、离线可视化 HTML、原始设置截图、配置备份、脱敏通信证据、按键 CSV 和校验清单。安装包及应用已在原稳定目录，不重复复制。')
 doc.add_heading('官方来源',2)
 for sid,title,url,reason in SOURCES:
  p=para(doc,f'{sid}  {title}');p.paragraph_format.space_after=Pt(2)
  p=para(doc,url);p.paragraph_format.space_after=Pt(2)
  for r in p.runs:r.font.size=Pt(8.2)
  p=para(doc,reason);p.paragraph_format.space_after=Pt(7)
 para(doc,'来源核对日期为 2026-11-10。文档的“当前”指本聊天配置完成与本轮归档核对时点，不承诺应用更新后仍保持相同界面。')
 newpage(doc,'用户提供的设置截图')
 para(doc,'两图是用户在本聊天提交的真实设置截图，早于最终独立 Codex 配置激活；用于解释应用动作绑定和选项，不作为最终配置已激活的截图证据。')
 if (ASSETS/'用户设置截图1.png').exists():doc.add_picture(str(ASSETS/'用户设置截图1.png'),width=Cm(14.8))
 if (ASSETS/'用户设置截图2.png').exists():doc.add_picture(str(ASSETS/'用户设置截图2.png'),width=Cm(14.8))
 para(doc,'原图完整保留；电量等数值为当时快照。前序工具截图没有完整落盘，本文不补造截图或全程录像。')
 # All diagram images carry useful alt text.
 for i,shape in enumerate(doc.inline_shapes):
  shape._inline.docPr.set('descr','Creator Micro 2 配置手册插图 '+str(i+1))
 for border in list(doc.styles.element.xpath('.//w:pBdr')):
  border.getparent().remove(border)
 for border in list(doc.element.xpath('.//w:pBdr')):
  border.getparent().remove(border)
 dest=ROOT/(NAME+'.docx');doc.save(dest)
 return dest

def esc(x):return html.escape(str(x))
def html_table(headers,rows,ident=''):
 return '<div class="table-scroll"><table'+(' id="'+ident+'"' if ident else '')+'><thead><tr>'+''.join('<th>'+esc(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(v).replace('\n','<br>')+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def data_img(p):return 'data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()

def build_html():
 css='''
 :root{--ink:#152d3c;--muted:#576b77;--paper:#f8f6f0;--line:#d5dedf;--blue:#236a86;--green:#187d66;--amber:#a16b22}*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;color:var(--ink);background:var(--paper);font:16px/1.75 "Noto Sans CJK SC","Hiragino Sans GB",sans-serif}a{color:var(--blue)}aside{position:fixed;inset:0 auto 0 0;width:238px;background:#132d3d;color:#e9f0ee;padding:38px 24px}aside .brand{font-family:Georgia,serif;font-size:28px;line-height:1.2;margin-bottom:28px}aside a{display:block;color:#c2d4db;text-decoration:none;padding:8px 0;border-bottom:1px solid #29424e;font-size:14px}aside .edition{font-size:12px;color:#93afb9;margin-top:34px}main{max-width:1180px;margin-left:238px;padding:48px 52px 70px}h1{font-size:clamp(32px,4.2vw,58px);line-height:1.22;letter-spacing:-1px;max-width:830px;margin:12px 0 22px}h2{font-size:29px;line-height:1.35;margin:0 0 18px}h3{font-size:18px;margin:20px 0 6px}p{margin:10px 0}section{padding:42px 0;border-bottom:1px solid var(--line);scroll-margin-top:24px}.eyebrow{font-size:12px;font-weight:bold;letter-spacing:3px;text-transform:uppercase;color:var(--blue)}.lead{font-size:19px;max-width:780px}.meta{display:flex;gap:10px;flex-wrap:wrap;margin:24px 0}.tag{border:1px solid #adc3c8;padding:3px 10px;border-radius:20px;font-size:12px}.tag.ok{color:var(--green);border-color:#7db5a5}.small{font-size:13px;color:var(--muted)}.keyboard-wrap{display:grid;grid-template-columns:minmax(320px,1fr) minmax(200px,.8fr);gap:28px;align-items:center;margin:24px 0}.keyboard{background:#182a38;border-radius:34px;padding:26px;display:grid;grid-template-columns:repeat(4,1fr);gap:10px;box-shadow:0 16px 0 #acb8bb}.key{appearance:none;border:1px solid #90a7b2;border-radius:14px;background:#3b5566;color:white;aspect-ratio:1;font:inherit;font-size:14px;line-height:1.4;cursor:pointer;padding:10px}.key small{display:block;font-size:11px;opacity:.72;margin-bottom:9px}.key.agent{background:var(--blue)}.key.voice{background:var(--green)}.key.unknown{background:var(--amber)}.key.selected{outline:3px solid #e6ba5b;outline-offset:3px}.key:focus-visible{outline:3px solid #e6ba5b}.key.control{border-radius:50%;color:#dce8ed;background:#314b5d}.key.sensor{cursor:default;display:flex;align-items:center;justify-content:center;flex-direction:column}.detail{border-left:3px solid var(--blue);padding:0 0 0 22px;min-height:240px}.detail h3{font-size:24px;margin-top:8px}.detail code{font-size:11px;overflow-wrap:anywhere}.voice-flow{width:100%;margin:18px 0}.process{counter-reset:step;display:grid;grid-template-columns:1fr 1fr;gap:0 32px}.step{counter-increment:step;padding:20px 0 20px 44px;position:relative;border-top:1px solid var(--line)}.step:before{content:counter(step,decimal-leading-zero);position:absolute;left:0;top:22px;font-family:Georgia,serif;color:var(--blue);font-size:26px}.step h3{margin-top:0}.step p{font-size:14px;color:var(--muted)}table{width:100%;border-collapse:collapse;font-size:14px;background:white}th,td{text-align:left;padding:12px 14px;border:1px solid var(--line);vertical-align:middle}th{background:#243d50;color:white;font-weight:600}tbody tr:nth-child(even){background:#f0f4f5}.table-scroll{overflow:auto;margin:16px 0 25px}td{min-width:90px}#keysTable td:nth-child(4){min-width:260px}#keysTable td:nth-child(5){min-width:180px}.search{width:100%;padding:12px 14px;border:1px solid #9bb5c1;background:white;border-radius:4px;font:inherit;margin:12px 0}.columns{display:grid;grid-template-columns:1fr 1fr;gap:24px}.failure{border-top:1px solid var(--line);padding:15px 0}summary{font-weight:bold;cursor:pointer}details p{font-size:14px;color:var(--muted)}.source{margin:16px 0}.source a{overflow-wrap:anywhere}.screens img{max-width:100%;display:block;margin:22px auto;border:1px solid #c7d2d6}.screens{max-width:850px}.button{display:inline-block;padding:8px 14px;background:#236a86;color:white;text-decoration:none;border:0;border-radius:4px;font:inherit;cursor:pointer;margin-right:8px}.notice{color:#94611c}.footer{padding-top:30px;font-size:12px;color:var(--muted)}@media(max-width:980px){aside{position:relative;width:auto;padding:20px 25px}aside .brand{font-size:24px;margin-bottom:12px}aside nav{display:flex;gap:12px;overflow:auto}aside a{white-space:nowrap;font-size:12px}aside .edition{display:none}main{margin-left:0;padding:30px 24px}.keyboard-wrap{grid-template-columns:1fr 1fr}}@media(max-width:620px){.keyboard-wrap,.columns,.process{grid-template-columns:1fr}.keyboard{padding:18px;gap:8px}.key{font-size:13px}.detail{min-height:0;margin-top:10px}main{padding:22px 18px}.lead{font-size:17px}h2{font-size:25px}}@media print{aside,.search,.button{display:none}main{margin:0;max-width:none;padding:0}section{break-inside:auto;padding:24px 0}.keyboard-wrap{grid-template-columns:1fr 1fr}details{display:block}details p{display:block}table{font-size:10px}th,td{padding:6px}body{font-size:11px}.screens{break-before:page}h2{font-size:20px}.key{print-color-adjust:exact}}
 '''
 nav=[('start','开始使用'),('process','完整配置流程'),('keys','每颗按键'),('controls','旋钮与摇杆'),('lights','灯态与排障'),('history','失败与恢复'),('evidence','证据与来源'),('screens','原始截图')]
 keys_by_id={k['id']:k for k in KEYS};layout=[['dial','K01','K02','stick'],['K03','K04','K05','K06'],['K07','K08','K09','K10'],['sensor','K11','K12','K13']]
 buttons=''
 for row in layout:
  for key in row:
   if key=='sensor':buttons+='<div class="key sensor"><small>左下触摸区</small>层与连接</div>'
   elif key in ['dial','stick']:buttons+=f'<button type="button" class="key control" data-control="{key}"><small>{"旋钮" if key=="dial" else "摇杆"}</small>{"导航与选择" if key=="dial" else "四方向"}</button>'
   else:
    k=keys_by_id[key];buttons+=f'<button type="button" class="key {k["kind"]}" data-key="{key}" aria-label="{key} {k["label"]}"><small>{key}</small>{k["label"]}</button>'
 body=f'''<aside><div class="brand">Creator<br>Micro 2</div><nav>{''.join(f'<a href="#{a}">{b}</a>' for a,b in nav)}</nav><div class="edition">配置与快捷键手册<br>2026.11.10 / v1.0<br>本地离线文档</div></aside><main>
 <section id="start"><div class="eyebrow">Setup record & field guide</div><h1>从字母输入<br>到语音控制</h1><p class="lead">已激活独立的 <strong>Codex</strong> 配置。第 1 层保存 ChatGPT 专用控制键，用户已确认能够录音并转写。</p><div class="meta"><span class="tag ok">语音经用户实测</span><span class="tag">固件 0.6.3</span><span class="tag">Input 1.1.0</span><span class="tag">profile 1 / layer 1</span></div><p>打开当前 ChatGPT 桌面应用，保持 Codex 配置，按住 K11 说话，松开结束，再核对并发送文字。</p><div class="keyboard-wrap"><div class="keyboard">{buttons}</div><div class="detail" id="keyDetail" aria-live="polite"></div></div><p class="small">点选上图查看各键功能。此图依据用户截图与保存的专用键码重绘，是位置示意，不是新截取的应用画面。</p><img class="voice-flow" alt="键盘语音键控制电脑麦克风采集声音再由应用转写" src="{data_img(ASSETS/'语音链路示意.png')}"><p><strong>键盘没有内置麦克风。</strong>麦克风图标键负责启动电脑的语音输入；电脑、耳机或外置麦克风负责采集声音。</p><p class="small">除语音外，其他按键尚未逐一实测。K12 与摇杆的个人绑定仍有待核对项。</p></section>
 <section id="process"><div class="eyebrow">01 / Procedure</div><h2>本次实际配置流程</h2><p>安装工具、设备预设和活动配置是三个不同步骤。本次没有刷写固件。</p><div class="process">{''.join(f'<article class="step"><h3>{esc(a)}</h3><p>{esc(b)}</p></article>' for a,b in STEPS)}</div><p><strong>验收链路：</strong>数据连接 → 权限允许 → 专用配置实际激活 → 用户按键录音并转写。</p></section>
 <section id="keys"><div class="eyebrow">02 / Key reference</div><h2>十三颗按键逐键速查</h2><p>位置朝向与首页示意一致。动作语义参考用户截图和官方说明；硬件键码保存在归档 JSON 中。</p><input class="search" id="keySearch" aria-label="搜索按键功能" placeholder="搜索按键、位置、功能或证据，例如 麦克风 / K12 / 批准">{html_table(['编号','物理位置','当前功能','使用方法','依据与验证状态'],[[k['id'],k['pos'],k['function'],k['how'],k['evidence']] for k in KEYS],'keysTable')}<p class="notice">K12 仅显示空心圆，实际动作没有展开确认；本文没有把它猜成第二个麦克风键。</p></section>
 <section id="controls"><div class="eyebrow">03 / Controls</div><h2>旋钮摇杆与当前设置</h2>{html_table(['控制件','作用','当前依据与边界'],CONTROLS)}<h3>已记录的应用与设备设置</h3>{html_table(['项目','当前值','依据'],SETTINGS)}<p>旋钮当前是编辑器导航，不是“仅调节思考深度”。摇杆四方向以下列官方默认说明作参考，实际个人绑定尚未展开核对。</p></section>
 <section id="lights"><div class="eyebrow">04 / Indicators</div><h2>分清层号与对话状态</h2><p>三颗小灯表示当前配置内的层号；它们不表示“录音已开启”。最终 Codex 配置只有一层，原字母层在 Default 配置中。</p><div class="columns"><div><h3>三灯层号</h3>{html_table(['亮灯位置','层号'],LIGHTS)}</div><div><h3>对话键 RGB</h3>{html_table(['颜色','状态'],RGB)}</div></div><h3>遇到问题从哪里检查</h3>{html_table(['症状','下一步'],TROUBLE)}</section>
 <section id="history"><div class="eyebrow">05 / Attempts & recovery</div><h2>保留失败和修正</h2><p>最初“切到第 1 层即可”的判断不充分。关键是该层保存了什么，以及设备此刻实际激活哪一个配置。</p>{''.join(f'<details class="failure" open><summary>{esc(a)}</summary><p>观察：{esc(b)}。<br>修正：{esc(c)}</p></details>' for a,b,c in FAILURES)}<h3>恢复与重新启用</h3><ol><li>在 Input 中先导出当前配置，保留新的恢复点。</li><li>原字母配置使用备份 CreatorMicro2-before-Codex-20261110.json 恢复；设为活动配置后测试。</li><li>专用配置可导入 CreatorMicro2-Codex-profile.json，确认只含 ChatGPT 一层并激活。</li><li>现有 Codex 配置仍在时直接选择并激活，无需重复导入。导入可能创建新配置，按界面确认。</li><li>等写入完成，退出 Input，再回到聊天做语音测试。设备 JSON 不等于应用个人动作绑定的完整备份。</li></ol></section>
 <section id="evidence"><div class="eyebrow">06 / Evidence & archive</div><h2>证据范围与恢复入口</h2>{html_table(['证据','通过范围'],[['设备回读','活动配置 Codex，profile_index 1，layer_index 1。'],['用户实测','已确认能录音并转写；麦克风来自电脑。'],['未执行','命令键逐项触发、对话键逐一验收、摇杆四方向、蓝牙和跨重启稳定性测试。'],['截图限制','两张用户原图早于最终配置激活；没有完整连续操作录像。']])}<p>归档包包含 PDF、Word、离线 HTML、配置 JSON、按键 CSV、证据摘录、原图与 SHA-256 校验清单。应用和安装包保留在原稳定目录，不重复复制。</p><h3>官方来源</h3>{''.join(f'<div class="source"><strong>{sid} · {esc(title)}</strong><br><a href="{url}" target="_blank" rel="noopener noreferrer">{esc(url)}</a><p class="small">{esc(reason)}</p></div>' for sid,title,url,reason in SOURCES)}<p class="small">来源核对日期 2026-11-10。厂商 7 月的测试版建议是历史背景，本次实际版本为 Input 1.1.0 与固件 0.6.3。</p></section>
 <section id="screens" class="screens"><div class="eyebrow">07 / Supplied screenshots</div><h2>用户提供的设置截图</h2><p>这是本聊天中的原图。电量与选项是截图时点的快照；独立 Codex 配置的最终激活另由通信回读和用户实测确认。</p>'''
 for n in [1,2]:
  p=ASSETS/f'用户设置截图{n}.png'
  if p.exists():body+=f'<img loading="lazy" src="{data_img(p)}" alt="用户提供的 Creator Micro 设置截图 {n}">'
 body+='</section><div class="footer">Creator Micro 2 配置与快捷键使用手册 · 2026-11-10 · 本地归档版本 1.0<br>此文档不修改设备设置，不联网加载字体或脚本；点击来源链接时才访问外部页面。</div></main>'
 js='''const keys=KEYDATA;const panel=document.querySelector('#keyDetail');function selectKey(id){const k=keys.find(k=>k.id===id);document.querySelectorAll('[data-key]').forEach(b=>b.classList.toggle('selected',b.dataset.key===id));panel.replaceChildren();const small=document.createElement('div');small.className='eyebrow';small.textContent=k.id+' / '+k.pos;const h=document.createElement('h3');h.textContent=k.function;const p=document.createElement('p');p.textContent=k.how;const st=document.createElement('p');st.className='small';st.textContent='依据：'+k.evidence;panel.append(small,h,p,st)}document.querySelectorAll('[data-key]').forEach(b=>b.addEventListener('click',()=>selectKey(b.dataset.key)));document.querySelectorAll('[data-control]').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('[data-key]').forEach(x=>x.classList.remove('selected'));const dial=b.dataset.control==='dial';panel.innerHTML=dial?'<div class="eyebrow">DIAL</div><h3>编辑器导航</h3><p>转动旋钮移动输入区控件焦点；短按打开或选择。长按默认打开 Micro 设置，可被个人自定义覆盖。</p><p class="small">当前模式来自用户截图；具体操作尚未逐项实测。</p>':'<div class="eyebrow">JOYSTICK</div><h3>四方向快捷操作</h3><p>官方默认：上切换 Plan，右前进，下切换侧边栏，左返回。个人方向绑定尚未展开核对。</p><p class="small">参考默认，不作为当前四方向已实测结论。</p>'}));document.querySelector('#keySearch').addEventListener('input',e=>{const q=e.target.value.trim().toLowerCase();document.querySelectorAll('#keysTable tbody tr').forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q))});selectKey('K11');'''.replace('KEYDATA',json.dumps(KEYS,ensure_ascii=False))
 css+='body{overflow-wrap:anywhere}.columns>div,.keyboard-wrap>*{min-width:0}.table-scroll{max-width:100%;min-width:0}main{min-width:0}.keyboard{grid-template-columns:repeat(4,minmax(0,1fr));width:100%}.key{min-width:0}'
 text='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><title>'+NAME+'</title><style>'+css+'</style></head><body>'+body+'<script>'+js+'</script></body></html>'
 text=text.replace("r.hidden=!r.textContent.toLowerCase().includes(q)","r.hidden=/^k[0-9]{2}$/.test(q)?r.cells[0].textContent.toLowerCase()!==q:!r.textContent.toLowerCase().includes(q)")
 (ROOT/(NAME+'.html')).write_text(text)

def build_markdown():
 lines=['# '+NAME,'','日期：2026-11-10；版本：1.0；时区：Asia/Taipei。','','## 最终结果与日常用法','','活动配置 Codex，第 1 层 ChatGPT 专用层；设备回读 profile_index 1、layer_index 1，用户已确认可录音并转写。原 Default 配置保留。键盘没有内置麦克风，按住 K11 说话、松开结束，核对文字再发送。','','![按键位置示意](assets/按键位置示意.png)','','## 全部配置流程','']
 for i,(a,b) in enumerate(STEPS,1):lines += [f'### {i} {a}','',b,'']
 def mt(headers,rows):return ['| '+' | '.join(headers)+' |','| '+' | '.join('---' for _ in headers)+' |']+['| '+' | '.join(str(x).replace('\n','；').replace('|','／') for x in r)+' |' for r in rows]
 lines+=['## 逐键功能表','']+mt(['编号','位置','功能','用法','证据'],[[k['id'],k['pos'],k['function'],k['how'],k['evidence']] for k in KEYS])+['','## 旋钮与摇杆','']+mt(['控制件','作用','依据与边界'],CONTROLS)+['','## 当前设置','']+mt(['项目','值','依据'],SETTINGS)+['','## 三灯层号','']+mt(['灯位','层号'],LIGHTS)+['','## 对话键状态','']+mt(['颜色','状态'],RGB)+['','## 失败与修正','']+mt(['尝试','结果','修正'],FAILURES)+['','## 快速排障','']+mt(['症状','处理'],TROUBLE)
 lines+=['','## 恢复与验证边界','','恢复前先导出当前配置。原配置见 配置备份/CreatorMicro2-before-Codex-20261110.json；专用导入文件见 配置备份/CreatorMicro2-Codex-profile.json。恢复设备层不等于恢复应用全部个人动作绑定。','','已通过：设备活动状态与用户语音转写。未执行：命令键逐项触发、摇杆方向、蓝牙和跨重启稳定性。K12 具体动作待核对。用户截图早于最终配置激活，无完整连续录像。','','## 官方来源','']
 for sid,title,url,reason in SOURCES:lines += [f'- {sid} [{title}]({url})：{reason}']
 (ROOT/'配置流程与按键说明.md').write_text('\n'.join(lines)+'\n')

def collect_evidence():
 for d in [ASSETS,EVIDENCE,BACKUPS]:d.mkdir(parents=True,exist_ok=True)
 for n,src in enumerate([
  '/var/folders/bw/xbf2cw9s1bz8_nc3h2wlz6yc0000gn/T/codex-clipboard-232c2ff7-38eb-4664-8091-15f7c2480192.png',
  '/var/folders/bw/xbf2cw9s1bz8_nc3h2wlz6yc0000gn/T/codex-clipboard-d8cd5f07-c388-4c16-a268-efd3f382e936.png'],1):
  if Path(src).exists():shutil.copy2(src,ASSETS/f'用户设置截图{n}.png')
 for n in ['CreatorMicro2-before-Codex-20261110.json','CreatorMicro2-after-Codex-20261110.json','CreatorMicro2-Codex-profile.json']:
  shutil.copy2(SOURCE_ROOT/n,BACKUPS/n)
 lastconfig=None;status=[];writes=[]
 for line in Path('/Users/linxiansheng/Library/Logs/input/main.log').read_text().splitlines():
  if 'activeProfileId' in line:
   try:lastconfig=json.loads(line[line.index('{'):])
   except ValueError:pass
  if 'method":"device.status' in line:
   try:
    value=json.loads(line[line.index('{'):]);status.append({'time':line[1:24],**value['result']})
   except (ValueError,KeyError):pass
  if 'bytes_written' in line:
   try:writes.append({'time':line[1:24],**json.loads(line[line.index('{'):])['result']})
   except (ValueError,KeyError):pass
 config_summary={'activeProfileId':lastconfig.get('activeProfileId'),'profiles':[{'id':p['id'],'name':p['name'],'layers':[{'id':l['id'],'name':l['name']} for l in p['layers']]} for p in lastconfig['profiles']]}
 evidence={'date':STAMP,'timezone':'Asia/Taipei','source_log':'/Users/linxiansheng/Library/Logs/input/main.log','last_device_status':status[-1], 'first_confirmed_codex_status':next((s for s in status if s['profile_index']==1),None),'saved_config_summary':config_summary,'successful_writes':writes,'user_voice_test':'用户在本聊天回复：已经能录音并转写','test_scope':'语音由用户实测；未进行全按键逐项验收','screenshots':'用户提供的历史设置截图；非最终配置新截图；无全程连续录像'}
 (EVIDENCE/'设备回读与验证范围.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2))
 final=copy.deepcopy(lastconfig)
 (EVIDENCE/'最终写入配置记录.json').write_text(json.dumps(final,ensure_ascii=False,indent=2))
 (EVIDENCE/'官方来源.json').write_text(json.dumps([dict(id=i,title=t,url=u,scope=s,checked_at=STAMP) for i,t,u,s in SOURCES],ensure_ascii=False,indent=2))
 (ROOT/'按键与控制件数据.json').write_text(json.dumps({'keys':KEYS,'controls':CONTROLS,'settings':SETTINGS,'sources':SOURCES},ensure_ascii=False,indent=2))
 with (ROOT/'按键功能表.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['编号','物理位置','当前功能','用法','验证范围','设备键码'])
  for k in KEYS:w.writerow([k['id'],k['pos'],k['function'],k['how'],k['evidence'],k['code']])
 return evidence

if __name__=='__main__':
 evidence=collect_evidence();diagrams();build_markdown();build_html();doc=build_docx()
 print(json.dumps({'docx':str(doc),'html':str(ROOT/(NAME+'.html')),'last_device_status':evidence['last_device_status'],'key_count':len(KEYS)},ensure_ascii=False,indent=2))
