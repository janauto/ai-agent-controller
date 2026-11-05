from pathlib import Path
import json,csv,copy,itertools
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle,Polygon,Circle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
P=Path(__file__).resolve().parent;OLD=P.parent/'20261029-pcb-envelope-v01'
font_manager.fontManager.addfont('/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Regular.otf');plt.rcParams.update({'font.family':'Noto Sans CJK SC','axes.unicode_minus':False,'svg.fonttype':'none','font.size':10})
BG='#f3f5f2';INK='#203a3b';GREEN='#218c78';ORANGE='#df9640';BLUE='#528aa2';GREY='#9aa9ac'
shell=json.loads((OLD/'id-shell.json').read_text());d=json.loads((OLD/'layout-v01.json').read_text());d['revision']='PACK-V0.2';d['authority']='用户修订：USB和麦克风集成主板，仅功能按键分板'
b=d['boards'];b.pop('USB');b.pop('MIC');b['MAIN'].update({'size':[24,94.5,1.2],'center':[0,49.75,-6.8],'outline':'lower tapered polygon','outline_xy_global':[[-10,2.5],[10,2.5],[12,12],[12,97],[-12,97],[-12,12]]})
cs=d['components'];by={p['ref']:p for p in cs}
# Coordinates are geometry study, not PCB placement release.
def change(ref,x,y,side='A'):
 p=by[ref];p['board']='MAIN';p['side']=side;p['local_xy']=[x,y-49.75];p['matrix']=np.eye(3).tolist();p['center']=[x,y,-6.8+(1 if side=='A' else -1)*(.6+p['body_mm'][2]/2)]
for p in cs:
 if p['board']=='MAIN':change(p['ref'],p['center'][0],p['center'][1],p['side'])
for ref in ['J1','F1','D1','U9','R7','R8']:change(ref,by[ref]['center'][0],by[ref]['center'][1],'B')
change('U2',7,44,'B');change('U3',-8,75);change('C3',-9,72);change('R3',-5,74)
change('R1',3,75,'B');change('R2',6,75,'B')
d['harness']=[h for h in d['harness'] if h['name'] not in ['USB_LINK','MIC_LINK']]
for h in d['harness']:
 if h['name']=='SPK_LINK':h['points']=[[10,29,-13],[13.5,35,-11.5],[13.5,52,-9],[13.5,56,-1],[0,56,-1]]
 if h['name']=='BAT_LINK':h['points']=[[0,49,1],[-7.5,52,1],[-7.5,57,-1]]
 if h['name']=='MOTOR_LINK':h['points']=[[5,23,8],[13.5,25,3],[13.5,45,3],[7.5,56,-1]]
 h['length']='按三维路径及接插件弯折重新定长；未校核线束体积/对插件'
d['height_limits']={'MAIN_A_upper_y53_97':4.5,'MAIN_A_battery_y16_53':1.5,'MAIN_B_general':1.5,'MAIN_B_USB_y2p5_16':4,'MAIN_total_upper':7.2,'wire_channel':[3,2.5]}
d['mechanical']={'board_thickness_rationale':'1.2mm作为长板刚性评估起点；非FEA结果，板厂与内架协同确认','support_bands_global_y':[[10,15],[52,57],[87,92]],'support':'左右边缘内架支承，USB壳体承力，孔位未钻；不压电池作支撑','imu_center':[7,44,-8],'microphone_acoustic_reserved_xy':[[-11,72],[-5,78]],'sound_path_candidate':[[-8,75,-7.4],[-11,77,-8],[-14,79,-8]],'speaker_sealed_chamber':'lower palm side; dimensions TBD','rf':'R键/天线净空仍待解决，支架避开天线'}
d['main_origin']='左下角包围盒原点(−12,2.5,−6.8)；CSV以板中心为原点，左下角坐标加(12,47.25)。'
(P/'layout-v02.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
with (P/'56件单主板预布局.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f);w.writerow(['位号','型号','板','面','局部X','局部Y','整机X','整机Y','整机Z','宽','高','厚'])
 for p in cs:w.writerow([p['ref'],p['mpn'],p['board'],p['side'],*p['local_xy'],*p['center'],*p['body_mm']])
poly=np.array(b['MAIN']['outline_xy_global']);dx=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES'];local=poly-[ -12,2.5]
for a,c in zip(local,np.roll(local,-1,axis=0)):dx+=['0','LINE','8','BOARD_OUTLINE','10',str(a[0]),'20',str(a[1]),'30','0','11',str(c[0]),'21',str(c[1]),'31','0']
dx+=['0','ENDSEC','0','EOF'];(P/'MAIN_24x94p5mm_集成板框.dxf').write_text('\n'.join(dx)+'\n')
# Reuse only plotting helpers; do not execute or overwrite V0.1.
src=(OLD/'build_layout.py').read_text();exec(src[src.index('# Plot helpers.'):src.index('# Overview:')])
fig=plt.figure(figsize=(17,10),facecolor=BG);gs=fig.add_gridspec(1,3,left=.05,right=.96,bottom=.21,top=.83,wspace=.28)
fig.text(.05,.95,'单主板集成 · 声学与承力布局',fontsize=25,color=INK,weight='bold');fig.text(.05,.901,'PACK V0.2  |  主板 52 件 + 四个功能键  |  USB / 麦克风直接落主板  |  初步尺寸，单位 mm',fontsize=12,color=INK)
ax=fig.add_subplot(gs[0,0]);baseax(ax,'01  一块贯通主板 / A面正投影')
rings=np.array(shell['rings']);cap=np.array(shell['meshes'][1]['vertices'][:6*89*3]).reshape(6,89,3);rr=list(rings)+list(cap);sil=[[r[:,0].min(),r[:,1].mean()]for r in rr]+[[r[:,0].max(),r[:,1].mean()]for r in rr[::-1]];ax.add_patch(Polygon(sil,fc='#d9ded8',ec='#adb8b0',alpha=.5));ax.add_patch(Polygon(poly,fc='#d6e9df',ec=GREEN,lw=1.5))
for lo,hi in d['mechanical']['support_bands_global_y']:
 for x in [-13,11]:ax.add_patch(Rectangle((x,lo),2,hi-lo,fc=ORANGE,alpha=.7))
for p in cs:
 if p['board']!='MAIN':continue
 x,y,z=p['center'];w,h,_=p['body_mm'];ax.add_patch(Rectangle((x-w/2,y-h/2),w,h,fc=color(p),ec=INK,lw=.3,alpha=1 if p['side']=='A'else .35))
ax.add_patch(Rectangle((-11,7),22,44,fc=GREY,ec='#7a8a8f',alpha=.22,ls='--'));ax.text(0,30,'电池在A面前方\n此区域低限高',ha='center',fontsize=9,color=INK)
ax.text(0,87,'U1\nN8R8',ha='center',fontsize=9);ax.text(0,6,'USB / B面',ha='center',fontsize=7,color=INK)
ax.add_patch(Rectangle((-11,72),6,6,fc='none',ec=BLUE,lw=1.5,ls='--'));ax.annotate('MIC 声道区',(-8,75),(-30,81),arrowprops={'arrowstyle':'->','color':BLUE},fontsize=9,color=BLUE)
dim(ax,(-12,16),(12,16),'24',offset=(0,4));dim(ax,(-10,2.5),(-12,97),'94.5',offset=(-14,0));ax.text(14,55,'内架支承\n三段候选',fontsize=8,color='#a16b23');ax.set_xlim(-34,35);ax.set_ylim(-4,117)
ax=fig.add_subplot(gs[0,1]);baseax(ax,'02  剖面 / 声道与载荷分开处理')
ss=[[r[:,2].min(),r[:,1].mean()]for r in rr]+[[r[:,2].max(),r[:,1].mean()]for r in rr[::-1]];ax.add_patch(Polygon(ss,fc='#d9ded8',ec='#adb8b0',alpha=.5));ax.add_patch(Rectangle((-7.4,2.5),1.2,94.5,fc=GREEN,ec=INK))
for p in d['unselected_load_envelopes']:
 x,y,z=p['center'];w,h,t=p['body_mm'];ax.add_patch(Rectangle((z-t/2,y-h/2),t,h,fc=p['color'],ec=INK));ax.text(z,y,p['ref'],ha='center',va='center',rotation=90 if p['ref']=='BAT'else 0,fontsize=8)
for ref in ['U1','U3','J1']:
 p=by[ref];x,y,z=p['center'];w,h,t=p['body_mm'];ax.add_patch(Rectangle((z-t/2,y-h/2),t,h,fc=color(p),ec=INK,lw=.5))
path=np.array(d['mechanical']['sound_path_candidate']);ax.plot(path[:,2],path[:,1],color=BLUE,lw=3);ax.annotate('密封短声道\n侧上方开孔候选',(-8,77),(-29,86),fontsize=9,color=BLUE,arrowprops={'arrowstyle':'->','color':BLUE})
ax.annotate('USB承力座\n插拔力进入内架',(-9,7),(1,12),fontsize=9,color=INK,arrowprops={'arrowstyle':'->','color':ORANGE});ax.text(2,57,'主板厚 1.2\n上区A面 ≤4.5\n电池区A面 ≤1.5\n普通B面 ≤1.5\nUSB区B面 ≤4.0',fontsize=9,linespacing=1.6);ax.text(-28,40,'扬声器独立密封腔\n马达固定到内架\n两者不靠PCB承重',fontsize=8);ax.set_xlim(-32,30);ax.set_ylim(-4,117)
ax=fig.add_subplot(gs[0,2],projection='3d');ax.set_title('03  整机堆叠 / 少两组板间连线',fontsize=14,loc='left',color=INK)
for r in list(rings[::4])+list(cap[::2]):ax.plot(r[:,0],r[:,2],r[:,1],color='#a7b6ac',lw=.5,alpha=.5)
# Polygonal extrusion of MAIN, correct tapered lower edges.
lo=np.column_stack([poly[:,0],np.full(len(poly),-7.4),poly[:,1]]);hi=lo.copy();hi[:,1]=-6.2
ax._box_faces=[lo,hi];ax._box_colors=[GREEN,GREEN]
for i in range(len(poly)):j=(i+1)%len(poly);ax._box_faces.append(np.array([lo[i],lo[j],hi[j],hi[i]]));ax._box_colors.append(GREEN)
for k,bd in b.items():
 if k!='MAIN':box3(ax,bd,GREEN)
for p in cs:box3(ax,p,color(p))
for p in d['unselected_load_envelopes']:box3(ax,p,p['color'])
ax.add_collection3d(Poly3DCollection(ax._box_faces,facecolors=ax._box_colors,edgecolors=INK,linewidths=.3));ax.plot(path[:,0],path[:,2],path[:,1],color=BLUE,lw=2)
for h in d['harness']:
 pp=np.array(h['points']);ax.plot(pp[:,0],pp[:,2],pp[:,1],color='#a47b4f',lw=1.15,ls='--')
ax.text2D(.05,.03,'棕虚线：线束走向；蓝线：声道候选\n不是铜走线，未校核线束体积/接插件',transform=ax.transAxes,fontsize=8,color=INK)
ax.set_xlim(-28,28);ax.set_ylim(-26,26);ax.set_zlim(0,116);ax.set_box_aspect([52,46,116]);ax.view_init(18,58);ax.axis('off');ax.set_facecolor(BG)
fig.text(.05,.145,'主板最大外廓 24 × 94.5 × 1.2；底端宽20，平滑过渡到24。按键小板仍各9 × 9 × 0.8。',fontsize=12,color=INK)
fig.text(.05,.099,'声学：MIC底部声孔 → PCB开孔 → 独立密封声道；不与扬声器共腔。录音时禁止振动，首版不同时播放。',fontsize=11,color=INK)
fig.text(.05,.055,'稳定性：USB壳体承力 + 三段板支承 + 电池独立托架；不让长板、焊点或电池承受按键/插拔载荷。',fontsize=11,color=INK)
fig.text(.05,.018,'边界：声道/支承仅为布局预留，未完成频响、刚度、跌落或RF测试；顶部R键与天线的净空仍需处理。',fontsize=10,color='#9b6a26')
save(fig,'单主板_声学与稳定性堆叠_V02');print('Generated V0.2 PNG/SVG/DXF/CSV/JSON')
