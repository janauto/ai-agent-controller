# -*- coding: utf-8 -*-
from pathlib import Path
import json,math,hashlib,zipfile,struct
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
P=Path(__file__).resolve().parent
meshes=json.loads((P/'mesh.json').read_text());check=json.loads((P/'geometry-check.json').read_text())
idmeshes=[m for m in meshes if m['group']=='ID_PROPOSED']
def render(ax,items,right,up,title):
 right=np.array(right,float);right/=np.linalg.norm(right);up=np.array(up,float);up-=right*right.dot(up);up/=np.linalg.norm(up);depth=np.cross(right,up)
 faces=[];colors=[];ds=[]
 light=np.array([-.4,.5,.9]);light/=np.linalg.norm(light)
 for m in items:
  v=np.array(m['vertices']);t=np.array(m['triangles']);f=v[t];n=np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-9)
  keep=np.sum(n*depth,axis=-1)>1e-7;f=f[keep];n=n[keep]
  c=np.array(m['color'])[None,:]*(.82+.18*np.abs(np.sum(n*light,axis=-1))[:,None]);faces.extend(np.stack((np.sum(f*right,axis=-1),np.sum(f*up,axis=-1)),axis=-1));colors.extend(c);ds.extend(np.sum(f.mean(axis=1)*depth,axis=-1))
 for m in items:
  if not m['name'].startswith('KEY_'):continue
  front=m['name'] in ['KEY_L','KEY_R']
  if (front and depth[2]>.5) or (not front and depth[2]<-.5):
   from scipy.spatial import ConvexHull
   v=np.array(m['vertices']);xy=np.stack((np.sum(v*right,axis=-1),np.sum(v*up,axis=-1)),axis=1);h=ConvexHull(xy);pts=xy[h.vertices];pts=np.vstack([pts,pts[0]]);ax.plot(pts[:,0],pts[:,1],color='#60685f',lw=.65,zorder=5)
 order=np.argsort(ds);pol=PolyCollection(np.array(faces)[order],facecolors=np.array(colors)[order],edgecolors='face',linewidths=.05,antialiaseds=False,rasterized=True)
 ax.add_collection(pol);ax.set_xlim(-55,55);ax.set_ylim((-45 if abs(up[1])<.5 else -8),(45 if abs(up[1])<.5 else 150));ax.set_aspect('equal');ax.axis('off');ax.set_title(title,fontsize=10,color='#36493e')
fig,axs=plt.subplots(2,3,figsize=(15,10),dpi=170)
for ax,args in zip(axs.flat,[([1,0,0],[0,1,0],'FRONT +Z'),([-1,0,0],[0,1,0],'REAR -Z'),([0,0,-1],[0,1,0],'RIGHT +X'),([0,0,1],[0,1,0],'LEFT -X'),([1,0,0],[0,0,-1],'TOP +Y'),([1,0,0],[0,0,1],'BOTTOM -Y')]):render(ax,idmeshes,*args)
fig.suptitle('THUMB ARC / ID-MD R2 / ORTHOGRAPHIC RECONSTRUCTION',fontsize=15);fig.text(.02,.02,'mm | tentative dimensions: 49.01 W x 140.00 H x 42.20 D | exact bounds: geometry-check.json | PCB unchanged',fontsize=9)
fig.tight_layout(rect=[0,.04,1,.95]);fig.savefig(P/'six-views.png');plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(12,8),dpi=160)
render(axs[0],idmeshes,[.8,0,-.6],[0,1,0],'ID reconstructed surfaces')
render(axs[1],[m for m in meshes if m['group'] in ['SOURCE_PCB','PERIPHERAL_PROPOSALS']],[1,0,0],[0,1,0],'PCB and peripheral proposals / shell hidden')
fig.tight_layout();fig.savefig(P/'assembly-reference.png');plt.close(fig)
# Editable 2D projected wire outlines from actual tessellation; DXF units mm.
lines=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
for label,right,up,ox,oy in [('FRONT',[1,0,0],[0,1,0],0,0),('REAR',[-1,0,0],[0,1,0],65,0),('RIGHT',[0,0,-1],[0,1,0],125,0)]:
 # Profile silhouette convex hull is explicitly reference only, no false precision.
 from scipy.spatial import ConvexHull
 for m in idmeshes:
  v=np.array(m['vertices']);xy=np.stack((np.sum(v*right,axis=-1)+ox,np.sum(v*up,axis=-1)+oy),axis=1);h=ConvexHull(xy);pts=xy[h.vertices]
  lines+=['0','LWPOLYLINE','8',label+'_'+m['name']+'_HULL_REFERENCE','90',str(len(pts)),'70','1']
  for x,y in pts:lines+=['10',str(x),'20',str(y)]
lines+=['0','ENDSEC','0','EOF'];(P/'projection-hulls-reference.dxf').write_text('\n'.join(lines))
pdfmetrics.registerFont(TTFont('STSong-Light','/Library/Fonts/Arial Unicode.ttf'));W,H=842,595
c=canvas.Canvas(str(P/'ThumbArc_ID_MD_handoff.pdf'),pagesize=(W,H));c.setTitle('拇指弧 ID-MD 交接 R2')
def start(title,sub=''):
 c.setFillColorRGB(.12,.19,.16);c.setFont('STSong-Light',22);c.drawString(36,H-45,title)
 c.setFont('STSong-Light',10);c.setFillColorRGB(.35,.39,.37);c.drawString(36,H-66,sub)
def text(rows,y=480):
 c.setFillColorRGB(.15,.19,.17);c.setFont('STSong-Light',12)
 for row in rows:
  c.drawString(42,y,row);y-=24
def finish(n):
 c.setFont('STSong-Light',9);c.setFillColorRGB(.45,.48,.45);c.drawString(36,20,'2026-11-05 / THUMB ARC / ID 意图交接 + 参数化重建 R2 / 非制造放行');c.drawRightString(W-36,20,str(n));c.showPage()
def pic(file,x,y,w,h):c.drawImage(str(P/file),x,y,w,h,preserveAspectRatio=True,anchor='c',mask='auto')
start('拇指弧 · ID → MD 交接 R2','已选外观：用户当轮附图。尺度/内部布置：按新 E24-R7 输入重建的待校核提案。R1 已因形态偏差被用户否定。')
pic('inputs/approved.png',36,105,540,380)
c.setFont('STSong-Light',12)
for i,s in enumerate(['外观基准：用户认可附图','原生：FreeCAD + 重建参数','交换：ID / PCB外设装配 STEP','图纸：实际重建模型六视图','约束：PCB 原始几何不缩放','形面重建并非图像精确反求','按键/灯光/握持仍需 MD 实现']):c.drawString(600,455-i*39,s)
finish(1)
start('01 / 三维外形与六视图','图纸来自交付的实际 CAD 网格；不是 AI 生成的六视图。暂定网格近似外包络：宽49.01 × 高140.00 × 深42.20 mm。')
pic('six-views.png',36,55,770,460);finish(2)
start('02 / 固定 PCB 与外设空间','X：左右；Y：向头部；Z：朝拇指正面。底部为Y=0。右手掌侧需保持无键。')
pic('assembly-reference.png',36,170,520,330)
c.setFont('STSong-Light',11)
for i,s in enumerate(['PCB STEP：215个原始实体','仅平移 (-12,+8,-2.5) mm','禁止缩放、镜像、改变板框','Gerber板框：24×94.5 mm','STEP板体：23.975×94.475','STEP板厚：1.199975 mm','整体源件高：101.193 mm','模块超出板体：约6.72 mm','电池20×40×6：未确认占位']):c.drawString(578,475-i*27,s)
text(['板框以 Gerber 名义轮廓为准；STEP 的约0.013 mm边缘差异不自行修板。',
      '源件顶端越界按用户提供模型原样保留；模块模型配准与天线区域仍需 ECAD 复核。',
      '电池为历史名义占位，非用户所提供的实际电芯模型。'],y=136);finish(3)
start('03 / 组件与按键接口','全部位置为本轮布局提案。外设原件是简化包络，端子、线缆、公差与有效按压方向未完备。')
text(['器件                              源件名义包络             本轮安装区 / 必须复核',
 'SKHLAJA010 ×4             6×3.5×4.3 mm          前L/R与后VOICE/DRAW，各独立直压',
 'LD0832AA ×1                 Ø8×3.2 mm               正面下段Y43附近；刚性安装/避振/引线',
 '1510 扬声器 ×1               15×10×3.5 mm          正面下段Y20附近；前腔与密封垫',
 '电池 未确认                     20×40×6 mm            背部Y20–60；PCM/膨胀/引线未计',
 '前键中心                        (±10,114) X/Y           同色曲面键帽；一道/两道触觉刻线意图',
 '后键中心                        (2,85),(-2,68) X/Y    同灰近齐平；自然弯曲指腹落点待试握',
 '接口原则：开关本体由内架受力，键帽预压/导向/止挡不能依赖焊点或PCB弯曲。',
 '后键应保留触觉差异与防误触，不能仅靠极小外观缝隙定义功能。',
 '四开关包络与可用空间已建模，简化模型不含引脚或独立按钮杆，不能认定键程匹配。',
 '扬声器腔体、马达固定、电池托架、线束插头与弯曲半径均由 MD 继续设计。'],y=480);finish(4)
start('04 / CMF、分件与光学意图','选定的是白灰拇指弧方案；其他线程的金属壳/胶囊按键不替代本基准。')
text(['主壳：温白、细哑光、低光泽；塑料基材/表面工艺由供应商样板确认。',
 '后握面：石灰色、细哑光；软触涂层或二次包胶属于备选工艺，未冻结。',
 '前键：与主壳同色同曲率；一道/两道浅刻线区分。R2 BRep未刻字，需MD定义深度。',
 '后键：与后握面同色，细分缝，低凸起，浅指腹定位；运动与复位独立。',
 '拇指弧：由前键下缘接续侧面收腰的连续线，作为产品识别，不额外堆装饰。',
 '光学：上肩短段冷白光，低亮柔和、无灯珠颗粒；外观图示意，未冻结色温与亮度。',
 'PCB输入未证明存在LED及驱动。本包未虚构灯板；需利用已验证电源/接口再设计。',
 '导光件、遮光壁、定位支承、出光厚度和线束占位尚待设计，不可切板换取装入。',
 'R2分件：前壳、后握面、4颗键帽，均可独立编辑/导出。',
 'R2后壳分界由高度样条分界构造生成，沿肩部至腰部收拢；需继续对照原图审形。',
 '外观决定：连续头部、自然肩部、适度收腰、无掌侧按键、同色隐藏键面。'],y=480);finish(5)
start('05 / MD 接续清单与接口保留','ID 形态可以继续深化，当前交付不等于完整机械设计。')
text(['01 试握：右手真实尺寸；拇指双键触及，中指/无名指落点，防误触与虎口压点。',
 '02 曲面：以已选附图审形；重建模型肩部、灰面边界和按键轮廓需再次比对。',
 '03 壁厚：1.6 mm截面内缩只是构造预算，不是全域最小壁厚或注塑拔模证明。',
 '04 装配：PCB三孔安装、承力内架、定位柱、紧固件、拆装路径与维修方式。',
 '05 外设：实物测量三份占位件；补开关行程/端子、扬声器插头、马达引线。',
 '06 电池：含PCM最大包体、真实NTC、软包余量、线束及固定，禁止挤压电芯。',
 '07 I/O：USB插头插拔包络、MIC声道/密封、扬声器出音孔和防尘网。',
 '08 天线：模块超板模型原位保留；塑料壳、金属/线束/手握附近RF需复核。',
 '09 灯光：确认供电/控制与光学堆叠后再确定导光件；不默认为既有PCB具备。',
 '10 验证：FDM试握与试装→机构键程→声学/振动/电池→跌落/RF/量产工艺。',
 '关键：已选外观图优先；R2暂定尺寸与摆放不能静默升级为用户冻结尺寸。'],y=480);finish(6)
start('06 / 实际检查与交付索引','机器可读完整结果见 geometry-check.json；输入校验见 inputs/sources.json。')
text(['原生FCStd保存重开：通过；可编辑截面Loft与分件保留。',
 '所有ID实体有效：'+str(all(v['valid'] for v in check['id_parts'].values())),
 'STEP回读有效：'+str(check['step_valid'])+'；ID实体数：'+str(check['step_solids']),
 'PCB源实体保留：'+str(check['source_solid_count'])+'；PCB/壳体交叠 mm³：'+format(check['pcb_shell_overlap_mm3'],'.6f'),
 '外围占位与壳/PCB静态交叠：详见结果；不是完整装配净空验证。',
 '精确源模型：inputs/pcb.step / gerber.zip / switch,motor,speaker.step。',
 '装配交换：ThumbArc_ID_with_PCB_peripherals.step；ID交换：ThumbArc_ID_surfaces.step。',
 '原生源：ThumbArc_ID_MD_R2.FCStd；重建：build_model.py + parameters.json + inputs。',
 '图纸：six-views.png；projection-hulls-reference.dxf 为投影凸包，仅轮廓布局参考。',
 '固定轮廓Gerber、附图、原外设STEP原件保留，SHA-256可核对。',
 '结论：ID → MD 工作起点，外观图冻结；本轮尺寸/分件/内部安装仍为提案。'],y=480);finish(7)
c.save();print('PDF AND DRAWINGS READY')
