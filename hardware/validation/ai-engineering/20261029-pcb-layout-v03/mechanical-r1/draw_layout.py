from pathlib import Path
import json,numpy as np,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle,Circle
from matplotlib.font_manager import FontProperties, fontManager
fontManager.addfont('/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Regular.otf')
P=Path(__file__).resolve().parent;d=json.loads((P/'layout-v03.json').read_text());fp=FontProperties(fname='/Users/linxiansheng/Library/Fonts/NotoSansCJKsc-Regular.otf');plt.rcParams.update({'font.family':fp.get_name(),'font.size':9,'axes.unicode_minus':False});bg='#f0f3ed';fig,axs=plt.subplots(1,3,figsize=(14,9),gridspec_kw={'width_ratios':[1,1,1.7]},facecolor=bg)
poly=np.array(d['boards']['MAIN']['outline_xy_global']);colors={'A':'#167a69','B':'#567785'}
for ax,side in zip(axs[:2],['A','B']):
 ax.set_facecolor(bg);ax.add_patch(Polygon(poly,closed=True,fc='#d9e8dc',ec='#176355',lw=1.6));ax.set_aspect('equal');ax.set(xlim=(-15,15),ylim=(0,106));ax.set_title(f'{side}面 · 从各面投影到同一XY坐标',fontproperties=fp,pad=15)
 for c in d['components']:
  if c['board']!='MAIN' or c['side']!=side:continue
  x,y,_=c['center'];w,h,t=c['body_mm'];ax.add_patch(Polygon([(np.array(c['center'])+np.array(c['matrix'])@np.array([sx*w/2,sy*h/2,0]))[:2]for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]],closed=True,fc=colors[side],alpha=.6,ec='white',lw=.6));ax.text(x,y,c['ref'],ha='center',va='center',fontsize=6,color='black')
 for h in d['mounting_holes']:
  x,y=h['center'];ax.add_patch(Circle((x,y),2.5,fc='none',ec='#b77b38',ls='--'));ax.add_patch(Circle((x,y),1.1,fc=bg,ec='#6d533a'))
 if side=='B':
  for y in [17,47,75.0]:ax.add_patch(Rectangle((-12,y-1.2),24,2.4,fc='#b76c3a',alpha=.3))
 ax.plot(-7.29,71,'o',ms=4,color='#27709b');ax.annotate('',xy=(-12,104),xytext=(12,104),arrowprops={'arrowstyle':'<->','color':'#425c50'});ax.text(0,104.5,'24 mm',ha='center',va='bottom');ax.set_xlabel('全局 X / mm',fontproperties=fp);ax.set_ylabel('全局 Y / mm',fontproperties=fp);ax.grid(alpha=.13)
ax=axs[2];ax.set_facecolor(bg);rings=json.loads((P/'source-rings.json').read_text())['rings'];lo=[];hi=[]
for ring in rings:
 a=np.array(ring);i=np.argmin(a[:,2]);j=np.argmax(a[:,2]);lo.append((a[i,2],a[i,1]));hi.append((a[j,2],a[j,1]))
ax.add_patch(Polygon(lo+hi[::-1],closed=True,fc='#d9ded4',ec='#9ca798',alpha=.7));ax.add_patch(Rectangle((-7.4,2.5),1.2,94.5,fc='#237a67',ec='none'))
major=['U1','J1','U3'];parts=[x for x in d['components']if x['ref']in major]+d['unselected_load_envelopes']
for c in parts:
 x,y,z=c['center'];w,h,t=c['body_mm'];ax.add_patch(Rectangle((z-t/2,y-h/2),t,h,fc='#c99b5c',ec='white',alpha=.9));ax.text(z,y,c['ref'],fontsize=8,ha='center',va='center')
for k,b in d['boards'].items():
 if k=='MAIN':continue
 corners=[]
 for a in [-.5,.5]:
  for c in [-.5,.5]:
   v=np.array(b['center'])+np.array(b['matrix'])@np.array([0,b['size'][1]*a,b['size'][2]*c]);corners.append(v)
 q=np.array(corners);ax.add_patch(Rectangle((q[:,2].min(),q[:,1].min()),np.ptp(q[:,2]),np.ptp(q[:,1]),fc='#289382'));ax.annotate(k,xy=(b['center'][2],b['center'][1]),xytext=(24 if k!='KEY_R' else 31,b['center'][1]+(4 if k=='KEY_L'else-4)),fontsize=7,arrowprops={'arrowstyle':'-','lw':.5})
for h in d['harness']:
 a=np.array(h['points']);ax.plot(a[:,2],a[:,1],color='#bf8745',lw=1,alpha=.8)
ax.annotate('A面 ≤4.5',(-3,65),(17,62),fontproperties=fp,arrowprops={'arrowstyle':'-','lw':.5});ax.annotate('A面 ≤1.5',(-5,44),(17,43),fontproperties=fp,arrowprops={'arrowstyle':'-','lw':.5});ax.annotate('B面 ≤1.5',(-8,61),(-29,65),fontproperties=fp,arrowprops={'arrowstyle':'-','lw':.5});ax.annotate('USB专用口袋 ≤4.0',(-10,6),(-33,12),fontproperties=fp,arrowprops={'arrowstyle':'-','lw':.5});ax.set(xlim=(-35,35),ylim=(0,116));ax.set_aspect('equal');ax.set_xlabel('全局 Z / mm（手指侧 →）',fontproperties=fp);ax.set_title('纵向投影 · 隐去壳体筋位便于读取',fontproperties=fp,pad=15);ax.grid(alpha=.13)
fig.suptitle('PACK V0.3 / PCB-R1  |  双层实际摆件与机械同步',fontproperties=fp,fontsize=19,x=.06,ha='left');fig.text(.06,.025,'U1 上移 0.4mm；L/R/V 键板宽 9mm。图示仍为名义包络，局部布线未代表投板或实板验收。',fontproperties=fp,fontsize=10,color='#765b36');fig.subplots_adjust(top=.9,bottom=.09,wspace=.35);fig.savefig(P/'板框与限高.png',dpi=170,facecolor=bg)
