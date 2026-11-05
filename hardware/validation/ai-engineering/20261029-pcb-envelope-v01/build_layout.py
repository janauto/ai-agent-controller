"""Dimensioned PCB packaging study. No copper routing or live EDA writes."""
from pathlib import Path
import json,csv,itertools,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle,Polygon,FancyArrowPatch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
P=Path(__file__).resolve().parent; ROOT=P.parents[3]
font_manager.fontManager.addfont('/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Regular.otf')
plt.rcParams.update({'font.family':'Noto Sans CJK SC','axes.unicode_minus':False,'font.size':10,'svg.fonttype':'none'})
BG='#f3f5f2';INK='#203a3b';GREEN='#218c78';ORANGE='#df9640';BLUE='#528aa2';GREY='#9aa9ac'
shell=json.loads((P/'id-shell.json').read_text()); net=json.loads((ROOT/'hardware/validation/ai-engineering/20261029-readable-schematic/final-verified.json').read_text())['result']['netlist']['components']
parts={c['props']['Designator']:c for c in net.values()}
def basis(normal):
 n=np.array(normal,dtype=float);n/=np.linalg.norm(n);u=np.array([1.,0,0]);u-=np.dot(u,n)*n;u/=np.linalg.norm(u);v=np.cross(n,u);return np.column_stack([u,v,n])
boards={}
def board(k,w,h,t,c,n=[0,0,1]):boards[k]={'name':k,'size':[w,h,t],'center':list(c),'matrix':basis(n).tolist(),'outline':'rectangle; corner fillet and holes deferred'}
board('MAIN',24,48,1,[0,73,-7]);board('USB',16,14,1,[0,9.5,-8.5])
board('MIC',8,8,.8,[-12,99,3],[0,1,.2])
board('KEY_L',9,9,.8,[-8.5,103.5,8],[0,1,.2]);board('KEY_R',9,9,.8,[8.5,107,-10],[0,1,.2])
for k,anchor in [('KEY_V','voice'),('KEY_S','draw')]:
 a=shell['anchors'][anchor]; n=np.array(a['normal']);board(k,9,9,.8,np.array(a['point'])-6.3*n,n)
placed=[]
def put(ref,b,x,y,w,h,height,side='A',note='简化封装/装配预算，非完整焊盘'):
 q=parts[ref]['props'];bd=boards[b];T=np.array(bd['matrix']);c=np.array(bd['center']);sgn=1 if side=='A' else -1
 center=c+T@np.array([x,y,sgn*(bd['size'][2]/2+height/2)])
 placed.append({'ref':ref,'mpn':q.get('Manufacturer Part',''),'value':q.get('Value',''),'board':b,'side':side,'local_xy':[x,y],'body_mm':[w,h,height],'center':center.tolist(),'matrix':T.tolist(),'note':note})
# Main board local origin at center (0,73,-7); CAD origin lower left (0,0).
def main(ref,x,y,w,h,z,side='A',note='简化封装/装配预算，非完整焊盘'):put(ref,'MAIN',x,y-73,w,h,z,side,note)
main('U1',0,90.55,18,25.5,3.1,note='原厂v1.8名义尺寸；天线端候选伸出主板6.3mm，落板线须按封装图复核')
for row in [('U2',-7,73,3,2.5,1),('U4',0,70,3,3,1.2),('U6',7,70,4.9,3,1.2),('U5',-6,64,1.6,.9,1),('U8',0,63,3,3,1.2),('L1',5.8,63,4.2,4.2,2.2),('J2',-7.5,57,5,4.5,3.5),('J3',0,56,4,4.5,3.5),('J4',7.5,56,4,4.5,3.5)]:main(*row)
for ref,x in [('SW5',-7.5),('SW6',0),('SW7',7.5)]:main(ref,x,53,6.4,5.2,1.5,'B')
pos={'R1':(-9,76),'R2':(-6,76),'C1':(0,76),'C2':(3,76),'C4':(-2.5,72.5),'C5':(0,74.5),'C6':(3,74.5),'C7':(-4,67),'C8':(0,67),'C9':(4,67),'C10':(9,66),'C11':(-9,64),'C12':(-9,61),'C13':(-5,61),'C14':(-3,64),'C15':(9,74),'C16':(-6,69),'C17':(-1.5,59.5),'C18':(3,59.5),'C19':(8.5,59.5),'C20':(0,66),'R4':(-3,75),'R5':(6,74),'R6':(-3,57),'R9':(1.5,65.5)}
for ref,(x,y) in pos.items():main(ref,x,y,2.3 if ref in ['C17','C18','C19'] else 1.8,1.4 if ref in ['C17','C18','C19'] else 1.0,1.2 if ref.startswith('C') else .7, 'B' if ref=='C20' else 'A')
for i,ref in enumerate(['R10','R11','R12','R13','R14']):main(ref,-9+i*4.5,61,1.8,1,.7,'B')
for ref,x,y,w,h,z in [('J1',0,5.5,8.94,7.35,3.5),('F1',-5,12.3,4.5,3.2,1.5),('D1',0,12.3,3.6,1.8,1.5),('U9',5.5,12.3,2.9,2.8,1.5),('R7',-6,7,1.8,1,.7),('R8',6,7,1.8,1,.7)]:put(ref,'USB',x,y-8.8,w,h,z)
put('U3','MIC',0,0,3.5,2.7,1.2);put('C3','MIC',-2,2.5,1.8,1,1.2);put('R3','MIC',2,2.5,1.8,1,.7)
for ref,k in [('SW1','KEY_L'),('SW2','KEY_R'),('SW3','KEY_V'),('SW4','KEY_S')]:put(ref,k,0,0,6.4,5.2,1.5)
assert len(placed)==56 and set(p['ref'] for p in placed)==set(parts)
extra=[{'ref':'BAT','center':[0,29,1],'body_mm':[20,40,6],'matrix':np.eye(3).tolist(),'color':GREY,'note':'未选型电池占位，不代表700mAh；预留包络22×44×8'}, {'ref':'SPK','center':[0,29,-13],'body_mm':[20,14,4],'matrix':np.eye(3).tolist(),'color':BLUE,'note':'扬声器占位，未定型号/阻抗/声腔'}, {'ref':'MOTOR','center':[0,23,8],'body_mm':[10,10,3.7],'matrix':np.eye(3).tolist(),'color':ORANGE,'note':'马达占位10×10×3.7，未定型号'}]
harness=[{'name':'USB_LINK','points':[[0,14,-7],[11.3,18,-.2],[11.3,46,-.2],[10,50,-7]],'signals':'VBUS,GND,D+,D−；差分双绞/受控FPC方案待定','length':'裁线候选55–65mm'}, {'name':'BAT_LINK','points':[[0,49,1],[-7.5,52,0],[-7.5,57,-5]],'signals':'VBAT,GND,NTC → J2','length':'裁线候选25–35mm'}, {'name':'SPK_LINK','points':[[10,29,-13],[11,38,-10],[11,48,-7],[0,56,-5]],'signals':'SPK+/SPK− → J3','length':'裁线候选45–55mm'}, {'name':'MOTOR_LINK','points':[[5,23,8],[11,25,3],[11,45,3],[7.5,56,-5]],'signals':'MOTOR+/MOTOR− → J4','length':'裁线候选50–60mm'}]
for b,k in [('KEY_L','L'),('KEY_R','R'),('KEY_V','V'),('KEY_S','S'),('MIC','MIC')]:
 c=boards[b]['center'];harness.append({'name':k+'_LINK','points':[[10,68,-5],[11.3,74,2],[14 if c[0]>=0 else -14,96,3],[c[0],c[1],c[2]]] if b!='KEY_S' else [[10,68,-5],[11.3,60,2],[11.3,43,7],[c[0],c[1],c[2]]],'signals':'3V3/GND/BCLK/WS/DOUT（MIC）' if b=='MIC' else 'KEY_'+k+',GND','length':'按三维路径+两端余量裁线；候选，未做线束展开'})
data={'revision':'PACK-V0.1','units':'mm','authority':'2026-10-29 用户采用最终R2/R3网表选型；C背键ID基线','main_origin':'左下角 x=0,y=0 对应整机(-12,49,-7)，A面朝+Z','boards':boards,'components':placed,'unselected_load_envelopes':extra,'harness':harness,'height_limits':{'MAIN_A':4.5,'MAIN_A_bottom_4mm_strip':2.0,'MAIN_B':1.5,'MAIN_assembled':7,'USB_A':4,'USB_B':0,'MIC_A':1.5,'KEY_A':1.5,'wire_channel':[3,2.5],'wire_turn_pocket':[6,6,4]},'rf_status':'UNKNOWN:15mm目标净空与顶部R键小板冲突；物理可摆放不等于RF验收'}
(P/'layout-v01.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
with (P/'56件预布局坐标.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['位号','料号','分板','面','板中心局部X','板中心局部Y','整机X','整机Y','整机Z','包络宽','包络高','器件厚','备注'])
 for p in placed:w.writerow([p['ref'],p['mpn'],p['board'],p['side'],*p['local_xy'],*p['center'],*p['body_mm'],p['note']])
# Export only the proposed outline, in mm: no tracks, holes or fake pads.
dxf=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
for a,b in [((0,0),(24,0)),((24,0),(24,48)),((24,48),(0,48)),((0,48),(0,0))]:dxf+=['0','LINE','8','BOARD_OUTLINE','10',str(a[0]),'20',str(a[1]),'30','0','11',str(b[0]),'21',str(b[1]),'31','0']
dxf+=['0','ENDSEC','0','EOF'];(P/'MAIN_24x48mm_候选板框.dxf').write_text('\n'.join(dxf)+'\n')
# Plot helpers.
def verts(o):
 s=np.array(o.get('body_mm',o.get('size')))/2;c=np.array(o['center']);T=np.array(o['matrix']);return np.array([c+T@(s*np.array(v)) for v in itertools.product([-1,1],repeat=3)])
faces=[[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]]
def box3(ax,o,col,alpha=1,shift=(0,0,0)):
 v=verts(o)+shift;v=v[:,[0,2,1]]
 if not hasattr(ax,'_box_faces'):ax._box_faces=[];ax._box_colors=[]
 from matplotlib.colors import to_rgba
 ax._box_faces.extend([v[f] for f in faces]);ax._box_colors.extend([to_rgba(col,alpha)]*len(faces))
def dim(ax,a,b,label,offset=(0,0),fs=9):
 a=np.array(a);b=np.array(b);o=np.array(offset);ax.plot(*np.array([a,a+o]).T,color=INK,lw=.6);ax.plot(*np.array([b,b+o]).T,color=INK,lw=.6);ax.annotate('',b+o,a+o,arrowprops={'arrowstyle':'<->','lw':.8,'color':INK});m=(a+b)/2+o;ax.text(*m,label,ha='center',va='center',fontsize=fs,bbox={'facecolor':BG,'edgecolor':'none','pad':1})
def baseax(ax,title):
 ax.set_title(title,loc='left',fontsize=14,fontweight='bold',color=INK,pad=14);ax.set_aspect('equal');ax.axis('off');ax.set_facecolor(BG)
def save(fig,name):
 fig.savefig(P/(name+'.png'),dpi=170,facecolor=BG,bbox_inches='tight');fig.savefig(P/(name+'.svg'),facecolor=BG,bbox_inches='tight');plt.close(fig)
def color(p):return '#b7c7cb' if p['ref']=='U1' else BLUE if p['ref'].startswith('J') else ORANGE if p['ref'].startswith('SW') else '#384f57'
# Overview: dimensioned front and side + 3D assembled proxy.
fig=plt.figure(figsize=(17,10),facecolor=BG);gs=fig.add_gridspec(1,3,left=.05,right=.97,bottom=.23,top=.84,wspace=.25)
fig.text(.05,.95,'PCB 初步板框与装配堆叠',fontsize=26,color=INK,weight='bold');fig.text(.05,.904,'PACK V0.1  ·  R2/R3 最终网表 56 件  ·  C 背键 ID 基线  ·  单位 mm',fontsize=12,color=INK)
ax=fig.add_subplot(gs[0,0]);baseax(ax,'01  正视空间 / 主板在电池后上方')
rings=np.array(shell['rings']);caprings=np.array(shell['meshes'][1]['vertices'][:6*89*3]).reshape(6,89,3); silhouette_rings=list(rings)+list(caprings);front=np.array([[r[:,0].min(),r[:,1].mean()] for r in silhouette_rings]+[[r[:,0].max(),r[:,1].mean()] for r in silhouette_rings[::-1]])
ax.add_patch(Polygon(front,fc='#d9ded8',ec='#9daaa5',alpha=.55))
for b,bd in boards.items():
 if b=='MAIN':ax.add_patch(Rectangle((-12,49),24,48,fc=GREEN,ec=INK,lw=1.2))
 elif b=='USB':ax.add_patch(Rectangle((-8,2.5),16,14,fc=GREEN,ec=INK))
for p in placed:
 if p['board']=='MAIN' and p['side']=='A':
  x,y,z=p['center'];w,h,_=p['body_mm'];ax.add_patch(Rectangle((x-w/2,y-h/2),w,h,fc=color(p),ec=INK,lw=.3))
ax.add_patch(Rectangle((-11,7),22,44,fc='none',ec=ORANGE,ls='--'));ax.add_patch(Rectangle((-10,9),20,40,fc=GREY,ec=INK));ax.text(0,28,'电池占位\n20 × 40 × 6\n容量待定',ha='center',va='center',fontsize=10,color='white')
ax.add_patch(Rectangle((-9,97),18,6.3,fc=ORANGE,ec=ORANGE,alpha=.8));ax.text(0,88,'U1\nN8R8',ha='center',fontsize=9)
for h in harness[:2]:v=np.array(h['points']);ax.plot(v[:,0],v[:,1],color=ORANGE,lw=1.8)
dim(ax,(-12,49),(12,49),'24',offset=(0,-5));dim(ax,(-12,49),(-12,97),'48',offset=(-13,0));ax.text(14,101,'天线伸出 6.3',fontsize=8,color='#a56d22');ax.text(0,4,'USB',ha='center',fontsize=8)
ax.set_xlim(-34,36);ax.set_ylim(-4,117)
ax=fig.add_subplot(gs[0,1]);baseax(ax,'02  侧视堆叠 / A 面朝指腹侧')
side=np.array([[r[:,2].min(),r[:,1].mean()] for r in silhouette_rings]+[[r[:,2].max(),r[:,1].mean()] for r in silhouette_rings[::-1]])
ax.add_patch(Polygon(side,fc='#d9ded8',ec='#9daaa5',alpha=.55))
ax.add_patch(Rectangle((-9,53),7,44,fc=GREEN,alpha=.16,ec=GREEN));ax.add_patch(Rectangle((-7.5,49),1,48,fc=GREEN,ec=INK))
for p in placed:
 if p['ref']=='U1':v=verts(p);ax.add_patch(Rectangle((v[:,2].min(),v[:,1].min()),np.ptp(v[:,2]),np.ptp(v[:,1]),fc='#b7c7cb',ec=INK))
for p in extra:
 x,y,z=p['center'];w,h,t=p['body_mm'];ax.add_patch(Rectangle((z-t/2,y-h/2),t,h,fc=p['color'],ec=INK));ax.text(z,y,p['ref'],rotation=90 if p['ref']=='BAT' else 0,ha='center',va='center',fontsize=8)
for b in ['KEY_V','KEY_S','KEY_L','KEY_R','MIC']:
 v=verts(boards[b]);from scipy.spatial import ConvexHull
 vv=v[:,[2,1]];h=ConvexHull(vv);ax.add_patch(Polygon(vv[h.vertices],fc=GREEN,ec=INK,lw=.5))
dim(ax,(-9,54),(-2,54),'总包络 7.0',offset=(0,23),fs=8);ax.text(-23,106,'掌侧 −Z',fontsize=9);ax.text(5,106,'+Z 指腹侧',fontsize=9);ax.text(4,59,'A面 ≤4.5\n底边4mm带 ≤2.0\nB面 ≤1.5\nPCB 1.0',fontsize=9,linespacing=1.6);ax.text(-24,14,'SPK/MOTOR：\n未选型占位',fontsize=8)
ax.set_xlim(-29,29);ax.set_ylim(-4,117)
ax=fig.add_subplot(gs[0,2],projection='3d');ax.set_title('03  装配示意 / 简化封装与线束',fontsize=14,color=INK,loc='left',pad=12)
for r in list(rings[::4])+list(caprings[::2]):ax.plot(r[:,0],r[:,2],r[:,1],color='#bdc7c0',alpha=.48,lw=.6)
for i in [0,24,48,72]:r=rings[:,i];ax.plot(r[:,0],r[:,2],r[:,1],color='#9aaba1',alpha=.45,lw=.7)
for bd in boards.values():box3(ax,bd,GREEN)
for p in placed:box3(ax,p,color(p))
for p in extra:box3(ax,p,p['color'],1)
ax.add_collection3d(Poly3DCollection(ax._box_faces,facecolors=ax._box_colors,edgecolors='#254047',linewidths=.3))
for h in harness:v=np.array(h['points']);ax.plot(v[:,0],v[:,2],v[:,1],color=ORANGE,lw=1.5)
ax.set_xlim(-28,28);ax.set_ylim(-26,26);ax.set_zlim(0,116);ax.set_box_aspect([52,46,116]);ax.view_init(18,58);ax.axis('off');ax.set_facecolor(BG)
fig.text(.05,.158,'建议摆件起点',fontsize=14,weight='bold',color=INK)
fig.text(.05,.116,'主板 24 × 48 × 1.0     USB 小板 16 × 14 × 1.0     MIC 8 × 8 × 0.8     四键各 9 × 9 × 0.8',fontsize=12,color=INK)
fig.text(.05,.078,'线束通道：宽 3.0 × 高 2.5；转弯/出线袋 6 × 6 × 4。主板上下表面分别量器件限高，主板底边4mm带的A面限高2.0，线束另走通道。',fontsize=11,color=INK)
fig.text(.05,.035,'待核对：顶部 R 键靠近板载天线；电池/扬声器/马达为占位。几何草案可用于摆件，未布线、未验证 RF 或制造公差。',fontsize=10,color='#9b6a26')
save(fig,'01_板框限高与装配堆叠')
# Detailed board placement, all 56 reference designators.
fig=plt.figure(figsize=(17,11),facecolor=BG);gs=fig.add_gridspec(2,4,left=.05,right=.96,bottom=.14,top=.84,wspace=.5,hspace=.5)
fig.text(.05,.95,'56 件器件预布局 · 分板与坐标',fontsize=25,color=INK,weight='bold');fig.text(.05,.90,'矩形为封装占位；连线尚未布置。新分板焊线焊盘需要回写原理图与 PCB，未增加未标明的连接器。',fontsize=11,color=INK)
for idx,side in enumerate(['A','B']):
 ax=fig.add_subplot(gs[:,idx]);baseax(ax,'主板 '+side+' 面'+(' / 器件朝 +Z' if side=='A' else ' / 同一坐标，未镜像'))
 ax.add_patch(Rectangle((-12,-24),24,48,fc='#e1eee7',ec=GREEN,lw=1.5))
 for p in placed:
  if p['board']!='MAIN' or p['side']!=side:continue
  x,y=p['local_xy'];w,h,_=p['body_mm'];ax.add_patch(Rectangle((x-w/2,y-h/2),w,h,fc=color(p),ec=INK,lw=.5));ax.text(x,y,p['ref'],fontsize=7 if not p['ref'].startswith('C') else 6,ha='center',va='center',color='white' if p['ref']!='U1' else INK)
 if side=='A':
  ax.add_patch(Rectangle((-9,24),18,6.3,fill=False,ec=ORANGE,lw=1.5,ls='--'));ax.text(0,33,'天线端伸出 6.3 mm',ha='center',fontsize=9,color='#9b6a26')
 else:ax.text(0,9,'背面其余位置暂留\n布线 / 接线 / 测试点\n限高 ≤1.5 mm',ha='center',fontsize=10,color=INK,linespacing=1.7)
 dim(ax,(-12,-24),(12,-24),'24 mm',offset=(0,-4));dim(ax,(-12,-24),(-12,24),'48 mm',offset=(-4,0));ax.set_xlim(-22,18);ax.set_ylim(-33,37)
for b,loc,title in [('USB',(0,2),'USB · 6 件'),('MIC',(0,3),'麦克风 · 3 件')]:
 ax=fig.add_subplot(gs[loc]);baseax(ax,title);w,h,t=boards[b]['size'];ax.add_patch(Rectangle((-w/2,-h/2),w,h,fc='#e1eee7',ec=GREEN))
 for p in placed:
  if p['board']!=b:continue
  x,y=p['local_xy'];pw,ph,_=p['body_mm'];ax.add_patch(Rectangle((x-pw/2,y-ph/2),pw,ph,fc=color(p),ec=INK,lw=.5));ax.text(x,y,p['ref'],ha='center',va='center',fontsize=8,color='white')
 ax.text(0,-h/2-2,f'{w} × {h} × {t}',ha='center',fontsize=10);ax.set_xlim(-11,11);ax.set_ylim(-11,11)
ax=fig.add_subplot(gs[1,2:]);baseax(ax,'四个功能键 · 独立小板 / 沿键面法线安装')
for i,(b,ref) in enumerate([('KEY_L','SW1'),('KEY_R','SW2'),('KEY_V','SW3'),('KEY_S','SW4')]):
 x=i*14;ax.add_patch(Rectangle((x,0),9,9,fc='#e1eee7',ec=GREEN));ax.add_patch(Rectangle((x+1.3,1.9),6.4,5.2,fc=ORANGE,ec=INK));ax.text(x+4.5,4.5,ref,ha='center',va='center',fontsize=8);ax.text(x+4.5,11,b.replace('KEY_',''),ha='center',fontsize=10)
ax.text(24,-4,'每块 9 × 9 × 0.8；SW1/2：ABE010，SW3/4：AFE010',ha='center',fontsize=10);ax.set_xlim(-4,58);ax.set_ylim(-7,15)
fig.text(.05,.08,'主板 43 件 + USB 6 件 + MIC 3 件 + 四键 4 件 = 56 件，位号与最终网表逐一对应。',fontsize=12,color=INK)
fig.text(.05,.04,'坐标 CSV 使用各板中心原点；主板左下角坐标 = CSV局部坐标 + (12,24)。孔位暂不钻，先用边缘支承。',fontsize=10,color=INK)
save(fig,'02_56件器件预布局')
print('Generated 2 PNG + SVG, dimension DXF, parameter JSON and 56-row CSV')
