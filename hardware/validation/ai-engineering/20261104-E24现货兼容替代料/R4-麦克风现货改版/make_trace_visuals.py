# coding: utf-8
from pathlib import Path
import json, math, io
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle,Polygon,Rectangle
from shapely.geometry import LineString
from matplotlib.font_manager import FontProperties
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageSequence
R=Path(__file__).resolve().parent;C=Path('/tmp/pack-v03-e21-cache');O=R/'阶段回放';O.mkdir(exist_ok=True)
font='/System/Library/Fonts/STHeiti Medium.ttc';fp=FontProperties(fname=font);pf=ImageFont.truetype(font,25);small=ImageFont.truetype(font,20)
def rows(s):
 a=[]
 for l in s.splitlines():
  if '||' in l:
   h,b=l.split('||',1);h=json.loads(h)
   if h['type']!='BLOB':a.append((h,json.loads(b.rstrip('|'))))
 return a
hole=(4.71032332,68.50001286);cx=154.5008*.0254;cy=2696.8509*.0254
geom=rows(json.loads((R/'E24-bom-r4-U3-hole-fix.json').read_text())['result']['footprint'])
stages=[('01','声孔原状：0.4 mm','E24-bom-r4-U3-hole-fix','source',.4,'电气连接可沿用，但孔径小于新麦克风建议值'),('02','失败候选：0.6 mm','E24-bom-r4-U3-hole-fix','source',.6,'完整DRC新增4项孔到走线间距错误'),('03','局部修线后：0.6 mm','E24-bom-r4-U3-local-clearance','source',.6,'native DRC 0；独立检查发现同器件焊盘间距仅0.258 mm'),('04','最终候选：0.5 mm','E24-bom-r4-closed-reopen','source',.5,'完整DRC 0；最小名义孔到焊盘间距约0.308 mm；整板HOLD')]
frames=[]
for idx,title,n,key,diam,caption in stages:
 s=json.loads((C/(n+'.json')).read_text())['result'][key];rr=rows(s)
 fig,ax=plt.subplots(figsize=(10,7),dpi=140);ax.set_facecolor('#101820');fig.patch.set_facecolor('#f7f9fb')
 for h,b in rr:
  if h['type']=='LINE':
   x=[b['startX']*.0254,b['endX']*.0254];y=[b['startY']*.0254,b['endY']*.0254]
   if min(x)>7 or max(x)<1.5 or min(y)>70.5 or max(y)<66.4:continue
   col=('#e75454'if b['layerId']==1 else '#4b8fff')if b['netName']in['GND','CHG_INT']else '#80878d'
   track=LineString(list(zip(x,y))).buffer(b['width']*.0254/2,resolution=24);ax.add_patch(Polygon(list(track.exterior.coords),fc=col,ec='none',alpha=.9))
 for h,b in geom:
  if h['type']!='PAD':continue
  p=b['defaultPad']
  if p['padType']=='POLYGON':
   nums=[x for x in p['path']if isinstance(x,(int,float))];xy=[(cx+x*.0254,cy+y*.0254)for x,y in zip(nums[::2],nums[1::2])];ax.add_patch(Polygon(xy,fc='#d5b46c',ec='#e6cb87',lw=.5))
  else:
   w=p['width']*.0254;hh=p['height']*.0254
   if b['padAngle']%180==90:w,hh=hh,w
   ax.add_patch(Rectangle((cx+b['centerX']*.0254-w/2,cy+b['centerY']*.0254-hh/2),w,hh,fc='#d5b46c',ec='#e6cb87',lw=.5))
 ax.add_patch(Circle(hole,diam/2,fc='white',ec='#fff',zorder=10));ax.plot(*hole,marker='+',color='#222',ms=7,zorder=11)
 ax.set_xlim(1.5,7);ax.set_ylim(66.4,70.5);ax.set_aspect('equal');ax.set_xlabel('X / mm');ax.set_ylabel('Y / mm');ax.set_title(title,fontproperties=fp,fontsize=18,pad=15);ax.text(.01,-.16,caption,transform=ax.transAxes,fontproperties=fp,fontsize=10);fig.text(.5,.025,'原生源数据几何可视化 · 非界面截图 · 非连续录屏',ha='center',fontproperties=fp,fontsize=10)
 fig.tight_layout(rect=[0,.07,1,1]);f=O/(idx+'.png');fig.savefig(f);plt.close(fig);im=Image.open(f).convert('RGB');im=ImageOps.contain(im,(1280,900));canvas=Image.new('RGB',(1280,900),'#f7f9fb');canvas.paste(im,((1280-im.width)//2,(900-im.height)//2));frames.append(canvas)
frames[0].save(O/'麦克风声孔与局部修线回放-非连续录屏.gif',save_all=True,append_images=frames[1:],duration=[2300,3000,3500,3500],loop=0)
# Retain original real screenshot replay and append the explicitly-labelled source-data frames.
old=R.parents[1]/'20261029-pcb-layout-v03/closure/20261103-audio-crosstalk/E23-layout/evidence/E21-E24真实阶段回放-非连续录屏.gif'
if old.exists():
 orig=Image.open(old);allframes=[];dur=[]
 for fr in ImageSequence.Iterator(orig):
  z=ImageOps.contain(fr.convert('RGB'),(1280,900));cv=Image.new('RGB',(1280,900),'#111');cv.paste(z,((1280-z.width)//2,(900-z.height)//2));allframes.append(cv);dur.append(fr.info.get('duration',2000))
 allframes+=frames;dur +=[2300,3000,3500,3500];allframes[0].save(O/'E21-E24至BOM-R4-阶段记录混合回放.gif',save_all=True,append_images=allframes[1:],duration=dur,loop=0)
(O/'说明.md').write_text('本轮四帧依据已保存原生源坐标绘制，明确标为几何可视化，不是伪造界面截图。混合长回放先保留原有真实截图阶段，再追加四帧工程几何图，均为非连续录屏。0.6mm阶段失败与DRC漏检保留；最终0.5mm仍是HOLD候选。未录得的GUI逐次点击和历史BCLK变更来源不补造。原生真实整板导出另见../原生缩略图/。\n')
print([p.name for p in O.glob('*.gif')])
