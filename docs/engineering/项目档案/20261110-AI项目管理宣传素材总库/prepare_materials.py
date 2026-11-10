"""Build a provenance catalogue and browser-size copies; never change originals."""
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw, ImageFont
import csv, hashlib, io, json

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[3]
ASSETS = TASK / 'assets'
ASSETS.mkdir(exist_ok=True)
sources = []
assets = []

def source(sid, title, path, date, scope):
    p = ROOT / path
    raw = p.read_bytes()
    sources.append(dict(id=sid, title=title, path=str(p.resolve()), relative_path=path,
                        date=date, scope=scope, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))

def visual(aid, title, path, category, kind, date, sid, caption, use):
    p = ROOT / path
    raw = p.read_bytes()
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        original_size = list(im.size)
        im = ImageOps.exif_transpose(im).convert('RGB')
        im.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
        target = ASSETS / (aid + '.webp')
        im.save(target, 'WEBP', quality=93, method=5)
    assets.append(dict(id=aid, title=title, original=str(p.resolve()), relative_original=path,
                       preview='assets/'+target.name, category=category, kind=kind, date=date,
                       source=sid, caption=caption, use=use, width=original_size[0], height=original_size[1],
                       bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                       boundary='阶段真实截图，非连续录屏；仅证明当时所见。' if kind=='真实截图' else
                       '由真实 CAD 几何生成的图，非实体照片；限定几何检查不代表实物通过。' if kind=='CAD渲染' else
                       'AI 概念图，仅表达设计意图；不是制造 CAD、实拍或人体工学实测。' if kind=='概念图' else
                       '依据工程文件制作的CAM渲染/接线说明图，非操作截图、实拍或实物验收。' if kind=='工程示意' else
                       '用户参考/手绘输入，保留历史语境，不作为当前冻结设计。'))

specs = [
 ('S01','项目总体交付入口','00-交付说明.md','截至2026-11-10读取','产品历史与演示入口；部分段落仍停留在实物前，应结合后续上板记录'),
 ('S02','八阶段、52任务的项目管理底稿','docs/project-management/2026-10-27/里程碑数据.json','2026-10-27','历史规划，不能把当时状态当成今天进度'),
 ('S03','群聊问题登记与原件索引实施记录','docs/engineering/项目档案/20261102-群聊Bug问题库需求/实施记录.md','2026-11-02','真实文字/带图登记、人工补图、原件索引；去重及自动补充仍有缺口'),
 ('S04','历史群附件归档与查询','docs/engineering/项目档案/20261103-历史群文件归档/任务归档.md','2026-11-03','单个ZIP转存、下载校验与只读目录查询；不代表全历史抓取'),
 ('S05','PCB订单查询与迭代','docs/engineering/项目档案/20261105-群机器人订单进度/任务归档.md','2026-11-05','真实PCB接口和助手预览；临时通道，商城/SMT未接通'),
 ('S06','项目全程索引与踩坑库','docs/engineering/09-项目全程归档与AI-EDA踩坑.md','截至2026-11-10读取','历史版本索引与稳定问题ID；部分页首状态滞后'),
 ('S07','CMF与结构约束','docs/结构堆叠-CMF-制造约束.md','早期结构草案','约束思维案例；器件和尺寸不可代替后续E24实板版本'),
 ('S08','早期设计构思','archive/20260908-id01-research/design-brief.md','2026-09-08','早期ID历史，非当前签样'),
 ('S09','快速ID迭代及用户纠正','hardware/validation/ai-engineering/20261103-id07-md-3d/quick-concepts/任务归档.md','2026-11-03','保留用户否定/选择与方向变化，概念图未做实物验证'),
 ('S10','20份ID系列','hardware/validation/ai-engineering/20261103-id07-md-3d/id-series-20-v16/任务归档.md','2026-11-03','20张概念图，不代表20种可制造方案'),
 ('S11','石墨细磨砂CMF','hardware/validation/ai-engineering/20261104-id17-石墨磨砂CMF/任务归档.md','2026-11-04','CMF概念支线，未冻结材质工艺'),
 ('S12','铝合金与胶囊键','hardware/validation/ai-engineering/20261104-id18-铝合金胶囊按键/任务归档.md','2026-11-04','CMF探索支线，不能覆盖后续认可的白灰拇指弧'),
 ('S13','拇指弧ID到MD交接','hardware/validation/ai-engineering/20261105-thumb-arc-ID-handoff/任务归档.md','2026-11-05','真实215实体PCB输入，R1仍存在审形偏差'),
 ('S14','ID原生建模与审形失败','hardware/validation/ai-engineering/20261106-智慧呆毛-ID原生定型/任务归档.md','2026-11-06','实际Opus5.5参与；R4失败、R6进入候选，非用户重新签样'),
 ('S15','FDM/PLA试制交付与边界','hardware/validation/ai-engineering/20261106-智慧呆毛-MD阶段准备/任务归档.md','2026-11-06','13件打印文件限定检查；11件连续曲面STEP仍HOLD；未实打实装'),
 ('S16','Claude局部PCB复核和处置','hardware/validation/ai-engineering/20261029-pcb-layout-v03/reports/Claude-R4-复核与处置.md','2026-10-30','确认VBAT孤立铜与3V3缺连接，修后独立回读；非整板放行'),
 ('S17','AI画板既有传播故事','docs/engineering/项目档案/20261106-AI画板全流程故事/任务归档.md','2026-11-06','历史传播稿及114秒视频；当时未上电说法已被后续限定实测更新'),
 ('S18','真实代码链路模拟与后续上板','docs/engineering/项目档案/20261106-链路联调预演/任务归档.md','2026-11-06含后续补记','61/81到81/81为模拟；另有具体设备枚举、IMU、遥测实测'),
 ('S19','音频固件及实物麦克风POC','docs/engineering/项目档案/20261106-音频固件/任务归档.md','2026-11-06含后续补记','实物16kHz单声道、5分钟链路；POC绕开V键，非默认录音完整验收'),
 ('S20','固件框架规划','docs/engineering/项目档案/20261106-固件框架规划/任务归档.md','2026-11-06','网表到引脚、模块分层及构建；结合后续实物记录'),
 ('S21','Mac网页调参上位机','docs/engineering/项目档案/20261106-实机上位机/任务归档.md','2026-11-06','本记录仅虚拟设备；后续局部真实连接见S18'),
 ('S22','灵动岛POC','docs/engineering/项目档案/20261106-灵动岛POC/任务归档.md','2026-11-06','离线示例结果，不代表真实模型调用与系统修改'),
 ('S23','工程归档同步规则','docs/engineering/07-持续更新与同步规则.md','当前规则','白名单文字同步，原生/截图/录像不自动上传'),
 ('S24','合流项目产品与交互','../项目管理工具/README.md','截至2026-11-10本地读取','独立项目；截图数据示例来自磁吸背夹，不冒充AI控制器现况'),
 ('S25','合流截图来源说明','../项目管理工具/docs/assets/README.md','本地已存历史截图','来自真实项目看板，非本次实时运行证明'),
 ('S26','钉钉知识库连接器','../钉钉知识库连接器/README.md','截至2026-11-10本地读取','本地软件源存在；不代表远端同步已成功'),
 ('S27','手工焊接方案','hardware/validation/ai-engineering/20261106-E24手工焊接方案/手工焊接方案.md','2026-11-06','方案与麦克风封装问题，具体工艺参数非实焊认证'),
]
for args in specs: source(*args)

base='docs/engineering/项目档案/20261102-群聊Bug问题库需求/截图/'
for aid,title,name,cap in [
 ('A001','群聊问题自动带图入库','20261102-实际BUG0005自动带图入库.jpg','BUG-0005 的真实新增带图登记和表格图片展示。不是EMC故障定论。'),
 ('A002','原生交互文档与HTML原件返回','20261102-原生文档和HTML原件索引验收.jpg','预览返回原生文档与HTML入口，纠正只找Markdown过程材料的问题。'),
 ('A003','简洁的原件索引回答','20261102-原件索引简洁验收.jpg','只给少量真实原件入口，适合作为知识检索交互素材。'),
 ('A004','PCB铺铜评审原图','20261102-PCB-3.3V铺铜评审原图.png','群聊评审所附PCB原图；意见仍须工程复核。')]:
 visual(aid,title,base+name,'群聊自动化','真实截图','2026-11-02','S03',cap,'展示群聊意见如何变成有图片和来源的问题记录')
base='docs/engineering/项目档案/20261103-历史群文件归档/截图/'
for aid,title,name,cap in [
 ('A005','历史群原件查找失败','00-用户提供的失败界面.png','用户提供的历史失败截图；作为问题起点保留。'),
 ('A006','E20C原件出现在知识库','01-E20C原件已在知识库.png','知识库内真实ZIP条目，归档与工程内部验收分开。'),
 ('A007','原件查询发布成功界面','02-已发布并返回原件.png','发布后预览返回真实原件。仅归档/查询限定示例。'),
 ('A008','重放原失败问题后的回复','03-机器人原件返回验收.png','相同提问返回已归档原件入口；没有重复转存。')]:
 visual(aid,title,base+name,'群聊自动化','真实截图','2026-11-03','S04',cap,'失败→归档→查询→重放验收的四段故事')

for i,name in enumerate(['home-light','home-dark','kanban-dark','timeline-light','assembly-light','structure-light','galaxy-dark','start-page-light','board-mobile-375'],11):
 visual(f'A{i:03}',{'home-light':'今天·浅色总览','home-dark':'今天·深色总览','kanban-dark':'版本看板','timeline-light':'WBS时间线','assembly-light':'合流装配轨道','structure-light':'模块结构','galaxy-dark':'历史星图','start-page-light':'五步接入','board-mobile-375':'移动端总览'}[name],
        '../项目管理工具/docs/assets/'+name+'.png','项目管理','真实截图','2026-11-01历史存图','S24','合流独立项目的实际界面截图。示例数据来自磁吸背夹，不能当作AI控制器的任务统计。','解释多AI会话、功能卡、版本预约与合并单的关系')

for aid,title,path,kind in [
 ('A021','最初手绘输入','reference/user-sketch.png','用户参考'),
 ('A022','早期选定六视图参考','reference/selected-ID01-six-views.png','概念图'),
 ('A023','早期握持与场景构思','archive/20260908-id01-research/AI键盘-ID01-握持交互.png','概念图'),
 ('A024','早期六视图探索','archive/20260908-id01-research/AI键盘-ID01-六视图.png','概念图')]:
 visual(aid,title,path,'概念与ID',kind,'早期设计','S08','历史输入，展现想法如何成形；不能覆盖后续C背键、白灰拇指弧方向。','起点、思考、设计演变的开场画面')

quick=ROOT/'hardware/validation/ai-engineering/20261103-id07-md-3d/quick-concepts'
names=['四方案-v1.png','低位按键三方案-v2.png','简约温润三方案-v3.png','结构感手柄三方案-v4.png','柔和贴掌手柄三方案-v5.png','正面融合按键三方案-v6.png','冷色现代三方案-v7.png','自然比例三方案-v8.png','图3设计细化-C1-C3-v9.png','图3造型重构三方向-v10.png','合掌-头部均衡三方案-v11.png','柔性极简-主方案产品展示-v12.png','button-placement-v13b.png','rear-integrated-v14.png','continuous-head-v15.png']
for i,name in enumerate(names,31):
 visual(f'A{i:03}',f'ID过程 {i-30:02} · '+Path(name).stem,str((quick/name).relative_to(ROOT)), '概念与ID','概念图','2026-11-03','S09','用户多轮纠正中的历史候选。采用与否应以S09原记录为准；不按版本号推断已签样。','将否定、纠正和设计判断剪成迭代故事')
for n in range(1,21):
 visual(f'A{50+n:03}',f'V16系列 · ID-{n:02}',f'hardware/validation/ai-engineering/20261103-id07-md-3d/id-series-20-v16/ID-{n:02}.png','ID系列','概念图','2026-11-03','S10','20份连续头部/融合背键方向概念之一。03/11凹面与跨视图近似问题在源记录保留；未做可制造性验收。','供编导挑选造型丰富度、横向比较和设计评审画面')
for aid,title,path,sid,cap in [
 ('A071','V17·石墨细磨砂','hardware/validation/ai-engineering/20261104-id17-石墨磨砂CMF/ID-V17-石墨细磨砂-正侧背.png','S11','冷石墨灰主壳、深炭灰握面与同色低凸键；是CMF探索。'),
 ('A072','V18·铝合金与胶囊键','hardware/validation/ai-engineering/20261104-id18-铝合金胶囊按键/ID-V18-铝合金黑握面-胶囊按键.png','S12','银灰金属壳、黑握面、同色长圆键；此支线不是后续认可白灰主线。'),
 ('A073','认可输入·白灰拇指弧','hardware/validation/ai-engineering/20261105-thumb-arc-ID-handoff/inputs/approved.png','S13','当轮用户认可的白灰拇指弧图。图像认可不等于曲面与制造冻结。')]:
 visual(aid,title,path,'CMF','概念图','2026-11-04—05',sid,cap,'CMF既决定视觉识别，也需要材料、工艺和功能验证')

for aid,title,path,sid in [
 ('A074','拇指弧R1·真实CAD六视图','hardware/validation/ai-engineering/20261105-thumb-arc-ID-handoff/six-views.png','S13'),
 ('A075','拇指弧R1·实际装配参考','hardware/validation/ai-engineering/20261105-thumb-arc-ID-handoff/assembly-reference.png','S13'),
 ('A076','R2修形·真实六视图','hardware/validation/ai-engineering/20261105-thumb-arc-ID-handoff/R2-form-correction/six-views.png','S13'),
 ('A077','R2修形·实际装配参考','hardware/validation/ai-engineering/20261105-thumb-arc-ID-handoff/R2-form-correction/assembly-reference.png','S13'),
 ('A078','最终试制包·真实CAD预览','/Users/linxiansheng/CodexLocal/智慧呆毛-MD交付-20261106/智慧呆毛-ID-MD-R1-试制包/05_DRAWINGS/智慧呆毛-实际CAD预览.png','S15'),
 ('A079','最终试制包·真实CAD六视图','/Users/linxiansheng/CodexLocal/智慧呆毛-MD交付-20261106/智慧呆毛-ID-MD-R1-试制包/05_DRAWINGS/智慧呆毛-真实CAD六视图.png','S15')]:
 visual(aid,title,path,'CAD与结构','CAD渲染','2026-11-05—06',sid,'来自真实CAD几何。早期R1/R2保留审形偏差；后续试制交付也不等于打印和实装完成。','对照概念图与可编辑几何的差距，展示工程判断')

pcb='hardware/validation/ai-engineering/20261029-pcb-layout-v03/screenshots/'
pcb_names=['01-schematic-baseline.png','05-stackup-1.2mm.png','16-auto-routing-trial.png','24-detour-auto-split-failure.png','36-before-power-first-reroute.png','40-U4-local-power-detail.png','44-VBAT-tail-restored.png','56-FAILED-power-revision-ground-islands.png','60-phase33-usb-input-power-repaired.png','64-r5-four-key-harnesses-native.png','84-main-r7-hand-solder-reviewed-placement.png','87-main-r7-claude-r4-fixes-reopened-drc158.png','92-r7-connected-top.png','96-r7-electrical-fixed-drc-zero.png','102-r5-warning-13-after-resistor-units.png','106-r8-main-final-drc-zero.png']
for i,name in enumerate(pcb_names,81):
 visual(f'A{i:03}',f'PCB过程 · {Path(name).stem}',pcb+name,'PCB工程','真实截图','2026-10-29—11-01历史阶段','S06','原生EDA阶段截图；零DRC、连接性和库匹配警告是不同检查。画面中的历史状态不覆盖后续整改或实测。','展示布线、失败、修复和独立回读；适合阶段快放（非连续录屏）')

for i,name in enumerate(['hero','sch-human','sch-machine','fail','drc','cam','j2','vias'],101):
 visual(f'A{i:03}','既有传播素材 · '+name,'docs/engineering/项目档案/20261106-AI画板全流程故事/素材/'+name+'.jpg','传播存量','概念图' if name=='hero' else '工程示意' if name in ['cam','j2'] else '真实截图','2026-11-06整理','S17','从既有图文/视频中整理的历史素材。价格、库存、未上电等语句须按本次事实底稿更新。','供视频画面、封面、细节插图选择')

seen = {}
for asset in assets:
    if asset['sha256'] in seen:
        asset['duplicate_of'] = seen[asset['sha256']]
    else:
        seen[asset['sha256']] = asset['id']
counts = dict(assets=len(assets), unique_originals=len(seen), sources=len(sources))
(TASK/'素材目录.json').write_text(json.dumps(dict(sources=sources,assets=assets,counts=counts),ensure_ascii=False,indent=2))
with (TASK/'素材目录.csv').open('w',newline='',encoding='utf-8-sig') as f:
    keys=['id','title','category','kind','date','source','caption','use','boundary','original','sha256','duplicate_of']
    w=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');w.writeheader();w.writerows(assets)
# Contact sheets retain each original's content. These are review aids, not new evidence.
for start in range(0,len(assets),24):
    group=assets[start:start+24];sheet=Image.new('RGB',(1440, len(range(0,len(group),4))*260),'#e8e7e1')
    draw=ImageDraw.Draw(sheet)
    for j,a in enumerate(group):
        im=Image.open(TASK/a['preview']);im.thumbnail((350,230))
        x=(j%4)*360+(360-im.width)//2;y=(j//4)*260
        sheet.paste(im,(x,y));draw.text(((j%4)*360+10,y+234),a['id']+' | '+a['category'].encode('ascii','replace').decode(),fill='#111')
    sheet.save(TASK/f'contact-{start//24+1}.jpg',quality=90)
print(json.dumps({'sources':len(sources),'assets':len(assets),'preview_bytes':sum((TASK/a['preview']).stat().st_size for a in assets)},ensure_ascii=False))
