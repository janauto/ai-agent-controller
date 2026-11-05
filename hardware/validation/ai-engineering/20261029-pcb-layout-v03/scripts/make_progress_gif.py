#!/usr/bin/env python3
"""Assemble real UI captures with captions outside the captured pixels."""
import argparse,datetime,hashlib,json,pathlib
from PIL import Image,ImageDraw,ImageFont
ROOT=pathlib.Path(__file__).resolve().parents[1];OUT=ROOT/'demonstration';OUT.mkdir(exist_ok=True)
FRAMES=[
 ('01-schematic-baseline.png','原理图基线；后续检查发现电气类型覆盖不足'),
 ('02-layout-copy-initial.png','创建 PCB 工作副本，保留原件'),
 ('03-interface-placement.png','接口和主板轮廓的初步摆放'),
 ('04-active-placement.png','四层阶段摆件草稿；不是最终布线'),
 ('05-stackup-1.2mm.png','历史四层叠层界面；随后按用户要求改双层'),
 ('06-two-layer-stack-1.2mm.png','双层物理叠层确认：标称 1.2 mm'),
 ('09-r4-full-verified.png','R4 电气类型修正阶段：网络/NC 保持、当时 DRC 为空'),
 ('11-two-layer-full-wip.png','主板预布局；右侧四颗开关为独立小板暂存'),
 ('12-imu-before-routing.png','IMU 局部布线前：真实全板截图'),
 ('13-imu-supply-routes.png','先画 C1→VDD、C2→VDDIO 去耦短线'),
 ('14-imu-local-ground-vias.png','首次地过孔有一处碰 C2 焊盘；保留失败画面'),
 ('15-imu-local-ground-pour.png','移开冲突过孔、连接局部 3V3 并铺 IMU 地铜'),
]
ap=argparse.ArgumentParser();ap.add_argument('--revision',choices=['r'+str(i)for i in range(1,18)],default='r17');revision=ap.parse_args().revision;rank=int(revision[1:])
if rank>=2:FRAMES.extend([
 ('16-auto-routing-trial.png','独立副本试跑 6 个控制网络；随后重铺铜与检查'),
 ('17-main-control-routes-reopened.png','主板采纳后保存重开；六网连通，整板仍未完成'),
])
if rank>=3:FRAMES.extend([
 ('20-U8-copper-paste-full.png','U8 铜焊盘与六窗初修；后续 Gerber 复核修正圆角'),
 ('21-U8-schematic-footprint-sync.png','U8 新封装同步至原理图；库属性匹配告警仍待处理'),
 ('22-U8-power-and-bottom-ground.png','U8 电源局部走线与底层地铜；整板尚未连通'),
])
if rank>=4:FRAMES.extend([
 ('23-SW7-keepout-route-conflict.png','补入开关安装面禁铜规则后发现两根底层线冲突'),
 ('24-detour-auto-split-failure.png','绕线失败记录：自动分割后的旧残段尚未删除'),
 ('26-SW7-detour-detail.png','按实际几何清除残段；两根底层线绕开 SW7 禁区'),
 ('27-SKQG-recommended-footprints.png','七颗开关推荐焊盘与原理图同步；整板仍在布线'),
])
if rank>=5:FRAMES.extend([
 ('28-IMU-ground-bridge.png','IMU 地岛经三段顶层线接回主地；未增加过孔'),
 ('29-before-power-footprint-fit.png','功放、充电和马达驱动封装修订前的主板状态'),
 ('30-power-footprints-before-detail.png','充电区域旧焊盘和控制线；先预检再应用新封装'),
 ('31-power-footprints-R2-reopened.png','厂家焊盘与圆角修正后重开；0 间距错误、152 未连'),
 ('32-power-footprints-R2-detail.png','封装、C11 位置及两处过孔调整；Gerber 限定复核通过'),
])
if rank>=6:FRAMES.extend([
 ('33-before-U5-power.png','充电局部电源布线前；先在离线候选检查间距'),
 ('34-U5-power-reopened.png','C11 原地旋转、充电电源接线后重开；整板仍未完成'),
 ('35-U5-local-power-detail.png','U5 局部电源和地连通；仍有 147 条连接性记录'),
])
if rank>=7:FRAMES.extend([
 ('36-before-power-first-reroute.png','调整布线优先级前：保留检查点，准备撤下六组控制网'),
 ('37-U6-power-first-reopened.png','先完成 U6 局部电源与输出；六组控制网待重新布线'),
 ('38-U6-power-and-motor-output.png','马达两路输出绕开电感；局部连通，整板未完成'),
 ('39-U4-local-power-reopened.png','功放电源与增益布线后重开；144 条连接性记录'),
 ('40-U4-local-power-detail.png','U4/U5/U6 十二项局部连接通过；丝印后续统一整理'),
])
if rank>=8:FRAMES.extend([
 ('41-VSYS-battery-reopened.png','VSYS/BAT 候选保存后：间距无错，独立检查发现 VBAT 断线'),
 ('42-VBAT-native-merge-gap.png','失败现场：重合短线替换旧长线，C11 正极被断开'),
 ('43-VSYS-battery-fixed-reopened.png','恢复缺失线段后重开：十五项连接通过，整板仍未完成'),
 ('44-VBAT-tail-restored.png','修复真实细节；增加共线重合保护与物理焊盘逐项检查'),
])
if rank>=9:FRAMES.extend([
 ('45-before-3V3-core-ground.png','3V3 写入前的实际画布；当前视窗下沿未显示完整 USB 区'),
 ('46-3V3-core-ground-reopened.png','3V3 与主控、麦克风地布线后重开；91 条连接性记录'),
 ('47-core-ground-and-pullup-supply.png','逐块接地与上拉供电细节；十八项铜连通通过，整板未完成'),
])
if rank>=10:FRAMES.extend([
 ('48-speaker-routed-ground-island.png','扬声器两路已通；复验发现 C6 地铜被隔离'),
 ('49-C6-island-before-ground-bridge.png','失败细节：新走线切分底层地，不能只查新网'),
 ('51-speaker-fixed-full-board.png','补回 C6 回地后重开；二十项通过，87 条连接性记录'),
 ('52-speaker-C6-ground-bridge-detail.png','新增盖油地过孔和顶层短桥线；整板与硬件验收未完成'),
])
if rank>=11:FRAMES.extend([
 ('53-USB-corridor-power-revision-WIP.png','移开占用 USB 通道的电源支路；整板仍未完成'),
 ('54-D1-native-DRC-reconciliation-before.png','D1 原生与几何连通结果不一致：保留修复前画面'),
 ('55-USB-ESD-ground-reconciled-WIP.png','补齐 D1/U9 地连接，原生与几何分组一致'),
 ('56-FAILED-power-revision-ground-islands.png','电源改线后复验发现接地断开；此版未通过'),
 ('57-power-ground-and-pour-relief-WIP.png','双面地铜与 U8 局部避让修复；整板仍有未布网络'),
])
if rank>=12:FRAMES.extend([
 ('58-phase32-power-region-view.png','电源局部回读视图；仍是未完成布线的工作稿'),
 ('59-usb-reopen-document-ownership-prompt.png','重开遇到文档占用提示；真实失败/恢复证据'),
 ('60-phase33-usb-input-power-repaired.png','USB 输入电源避让槽孔后复验'),
 ('61-phase33-full-board-250-percent.png','USB 输入电源修复后的全板视图'),
 ('62-library-copy-existing-footprint-prompt.png','项目库复制遇到已有封装提示，先核实对象'),
 ('63-wire-footprint-format-rejected.png','自建线焊接口封装格式被原生拒绝；保留失败'),
 ('64-r5-four-key-harnesses-native.png','R5 主板线焊接口原理图；独立按键板后续暂停'),
 ('65-c9-existing-footprint-prompt.png','C9 封装引用处理过程；未将提示当作写入成功'),
 ('66-r5-usb-vbus-interface-native.png','R5 USB VBUS 检测和接口原理图'),
 ('67-r5-main-import-trial-preview.png','ECO 导入预览；预览不等于已应用'),
 ('68-key-switch-project-library-version-prompt.png','开关项目库版本提示；保留真实修复过程'),
 ('69-r5-trial-editor-recovered.png','试验后编辑器恢复；重新核查活动工程'),
 ('73-main-usb-first-routes.png','主板 USB 首轮实际走线；后续修正长度'),
 ('74-main-controls-autorouting-progress.png','原生自动布线进度画面；不表示任务完成'),
 ('75-main-amplifier-shutdown-schematic.png','功放关断控制原理图修复'),
 ('76-main-r6-amplifier-eco-review.png','R6 功放 ECO 复核；整板仍未完成'),
 ('77-main-r6-autorouter-native-exception.png','原生自动布线异常；保留错误画面'),
 ('78-main-r6-amplifier-local-route.png','R6 功放控制局部布线，等待整板复验'),
 ('79-main-r6-cc-routed-drc68.png','R6 CC 和控制线修复后剩 68 条连接错误'),
 ('80-main-r6-before-manual-spacing.png','用户指出布局过密：保留 R6 调整前截图'),
 ('81-main-r7-spacing-first-drc.png','R7 分散布局初版；发现禁布区和差分错误'),
 ('82-r7-thermal-relief-rule-readback.png','只读核实焊盘发散连接；没有放宽设计规则'),
 ('83-main-r7-hand-placement-reopened.png','R7 手焊布局保存重开；布线与整板验收未完成'),
])
if rank>=13:FRAMES.extend([
 ('84-main-r7-hand-solder-reviewed-placement.png','电容转向和支撑避让修复；此视图下缘未完整显示'),
 ('85-main-r7-hand-solder-reviewed-full-board.png','手焊布局完整视图；207 条连接错误及 1 条差分错误'),
 ('86-main-r7-local-routes-reopened-drc165.png','电源/功放/马达局部重布；165 条连接错误及 1 条差分错误，未完成'),
])
if rank>=14:FRAMES.extend([
 ('87-main-r7-claude-r4-fixes-reopened-drc158.png','Claude R4 两处开路修复后重开；158 条连接错误及 1 条差分错误，未完成'),
])
if rank>=15:FRAMES.extend([
 ('88-r7-20261101-before-silkscreen.png','续作起点：先核对保存版本，再整理丝印与剩余走线'),
 ('89-r7-silkscreen-r2-top.png','顶面位号分开摆放；没有通过缩小文字隐藏碰撞'),
 ('90-r7-silkscreen-r2-bottom.png','底面位号整理；按实际焊盘和装配空间核对'),
 ('91-r7-native-drc-zero.png','全部网络连通后首次原生 DRC 零错误；画面下缘被面板遮挡'),
 ('93-r7-connected-top-full.png','完整顶面复查；后续仍需电气元件与 USB 回流修正'),
 ('94-r7-connected-bottom-full.png','底面布线复查；同一 XY 投影视图，不是装配镜像'),
 ('96-r7-electrical-fixed-drc-zero.png','Claude 电气修正及 BOM 同步后 DRC 零错误；下缘有遮挡'),
 ('97-r7-usb-guards-drc-zero.png','USB 接地保护带及地桥修复后再次 DRC 零错误'),
 ('100-r7-final-top-layout.png','最终顶面原生截图；双层手焊布局，实板测试尚未执行'),
 ('101-r7-final-bottom-layout.png','最终底面原生截图；制造文件另有镜像装配预览'),
])
if rank>=16:FRAMES.extend([
 ('102-r5-warning-13-after-resistor-units.png','4 项阻值单位警告消除；仍有 13 项自建封装匹配警告'),
 ('104-r8-d1-smd-api-drc-failure.png','D1 修改异常：贴片焊盘误成通孔，DRC 15 项；保留失败记录'),
 ('105-r8-schematic-13-custom-land-warnings.png','料号、器件实体与推荐焊盘修复；13 项库差异仍可见'),
 ('106-r8-main-final-drc-zero.png','R8 主板原生 DRC 0；下缘有遮挡，原理图库差异尚未放行'),
])
if rank>=17:FRAMES.extend([
 ('107-fable51-main-native-drc0.png','Fable 5.1 复审期间重新检查：主板 DRC 0，完整底面取景'),
 ('108-fable51-sch-13-warning-instances.png','原理图 1 类警告涉及 13 器件；保留零警告要求，暂缓发版'),
])
font='/System/Library/Fonts/Supplemental/Arial Unicode.ttf'
title=ImageFont.truetype(font,27);small=ImageFont.truetype(font,18)
W=1360;H=800;shots=[];manifest=[]
for i,(name,caption) in enumerate(FRAMES,1):
    path=ROOT/'screenshots'/name;src=Image.open(path).convert('RGB')
    canvas=Image.new('RGB',(W,H),'#10191f');draw=ImageDraw.Draw(canvas)
    dt=datetime.datetime.fromtimestamp(path.stat().st_mtime,datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
    draw.text((24,15),f'{i:02d} / {len(FRAMES):02d}  {caption}',font=title,fill='#ffca78' if i in [4,5,11]else '#e7f2f6')
    draw.text((24,55),f'实采时间：{dt}   |   阶段截图回放 · 非连续录屏',font=small,fill='#b6cbd6')
    src.thumbnail((W-24,H-130),Image.Resampling.LANCZOS);canvas.paste(src,((W-src.width)//2,90))
    footer='双层主板 DRC 0；原理图 13 项库匹配差异未放行；未实板测试' if rank>=16 else ('含历史失败与修复；末帧为双层打样设计，实板测试未执行'if rank>=15 else'PACK V0.3 · 双层工作稿：整板布线、制造放行与实板测试尚未完成')
    if rank>=17:footer='主板 DRC 0；原理图 13 器件库匹配警告未清零；用户暂缓发版，未实测'
    draw.text((24,H-31),footer,font=small,fill='#ffcf8f')
    shots.append(canvas)
    manifest.append({'frame':i,'source':'../screenshots/'+name,'captured_at':dt,'caption':caption,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
palette=[im.quantize(colors=256,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)for im in shots]
gif=OUT/f'PCB-layout-progress-{revision}.gif';palette[0].save(gif,save_all=True,append_images=palette[1:],duration=[2700]*(len(shots)-1)+[6000],loop=0,disposal=2,optimize=False)
sw=1000 if rank>=15 else W;sh=round(H*sw/W)
strip=Image.new('RGB',(sw,sh*len(shots)))
for i,im in enumerate(shots):strip.paste(im.resize((sw,sh),Image.Resampling.LANCZOS),(0,i*sh))
strip.save(OUT/f'PCB-layout-progress-long-strip-{revision}.png')
(OUT/f'frames-{revision}.json').write_text(json.dumps({'continuous_recording':False,'routing_complete':rank>=15,'physical_tests_performed':False,'frames':manifest,'gaps':['Not every operation was captured.','07/08 show clipped schematic views; 10/11 include view-framing limits. Originals retained.','Some API changes between 14 and 15 share one final capture; no interpolated or fabricated steps.','Frames 70-72 belong to the paused key-board work and are not included in this main-board reel.','Placement movements and routing are sampled milestones, not continuous mouse trajectories.','84 clips the lower board edge; later complete-board views include100/101.','The transient same-net via-hole violation was preserved as native JSON, without a screenshot; no frame was fabricated.','USB guard candidate failures and checkpoint54 ground split have JSON evidence, not continuous UI capture.','98/99 still clipped despite fit-board command; retained as originals but omitted from this reel.']},ensure_ascii=False,indent=2))
if rank>=16:
    mf=OUT/f'frames-{revision}.json';meta=json.loads(mf.read_text());meta.update(native_schematic_library_warning_count=13,manufacturing_release_approved=False)
    meta['gaps'].append('103 shows the library panel, not DRC proof; omitted.106 clips the lower board edge; actual DRC count is visible.')
    mf.write_text(json.dumps(meta,ensure_ascii=False,indent=2))
check=Image.open(gif);assert check.n_frames==len(shots)
for i in range(check.n_frames):check.seek(i);check.load()
print(json.dumps({'gif':str(gif),'frames':check.n_frames,'bytes':gif.stat().st_size,'long_strip_size':strip.size},ensure_ascii=False))
