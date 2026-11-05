from pathlib import Path
import json,sys,ast,math
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as Patch, Circle
C=Path('/tmp/pack-v03-e20-cache');P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261102-independent-fixes';sys.path.insert(0,str(P/'scripts'))
def records(n):
 r=json.loads((C/(n+'.json')).read_text())['result'];m={}
 for line in r['source'].splitlines():
  h,b=line.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))if b.rstrip('|')else None;m[(h['type'],h.get('id',h['type']))]=b
 return [(k[0],k[1],b)for k,b in m.items()if b]
old=records('E20-baseline-document');new=records('E20C-final-reopened-check')
fig,axs=plt.subplots(2,3,figsize=(15,12),gridspec_kw={'width_ratios':[1.3,1,1.2]});fig.patch.set_facecolor('#f4f7fa')
configs=[('USB protection transition',(11,17.5,5.5,16.5),{'USB_D_PLUS':'#e5484d','USB_D_MINUS':'#4169e1'}),('VBUS and USB corridor',(0,10,25,65),{'USB_D_PLUS':'#4169e1','USB_D_MINUS':'#34a6dd','VBUS_FUSED':'#ed4545','GND':'#63a88c'}),('MCU supply neck',(0,7,87.5,94.5),{'3V3':'#e5484d','MCU_EN':'#b784d4','I2S_BCLK':'#4169e1','GND':'#63a88c'})]
for row,rs in enumerate([old,new]):
 for col,(name,bounds,colors)in enumerate(configs):
  ax=axs[row,col];ax.set_facecolor('#f4f7fa');x0,x1,y0,y1=bounds
  for typ,id,b in rs:
   if typ=='LINE'and b.get('layerId')in[1,2]:
    x=[b['startX']*.0254,b['endX']*.0254];y=[b['startY']*.0254,b['endY']*.0254]
    if max(x)<x0 or min(x)>x1 or max(y)<y0 or min(y)>y1:continue
    net=b.get('netName');isfocus=net in colors;ax.plot(x,y,color=colors.get(net,'#ccd3dc'),lw=max(.4,b['width']*.0254*5),solid_capstyle='round',alpha=1 if isfocus else .4,zorder=3 if isfocus else 1)
   if typ=='VIA':
    x=b['centerX']*.0254;y=b['centerY']*.0254
    if not(x0<=x<=x1 and y0<=y<=y1):continue
    ax.add_patch(Circle((x,y),b['viaDiameter']*.0254/2,facecolor=colors.get(b.get('netName'),'#aeb6c2'),edgecolor='none',zorder=4));ax.add_patch(Circle((x,y),b['holeDiameter']*.0254/2,facecolor='#f4f7fa',edgecolor='none',zorder=5))
  ax.set(xlim=(x0,x1),ylim=(y0,y1),xlabel='X / mm',ylabel='Y / mm',title=('BEFORE - R9E19'if row==0 else'AFTER - E20C')+'\n'+name);ax.set_aspect('equal');ax.grid(alpha=.15)
  for net,color in colors.items():ax.plot([],[],color=color,label=net,lw=3)
  ax.legend(fontsize=7,loc='upper right')
fig.suptitle('Recorded native geometry comparison | Common XY projection\nTracks/vias only; not a screenshot, impedance result or continuous recording',fontsize=15)
fig.tight_layout(rect=(0,0,1,.94));fig.savefig(D/'E20C-before-after-routing.png',dpi=170);plt.close(fig)
metrics={}
for name,rs in[('before',old),('after',new)]:
 nets={}
 for typ,id,b in rs:
  if typ=='LINE'and b.get('layerId')in[1,2]and b.get('netName')in['USB_D_PLUS','USB_D_MINUS','VBUS_FUSED']:
   v=nets.setdefault(b['netName'],{'track_segments':0,'sum_track_length_mm':0,'vias':0});v['track_segments']+=1;v['sum_track_length_mm']+=math.hypot(b['endX']-b['startX'],b['endY']-b['startY'])*.0254
  if typ=='VIA'and b.get('netName')in['USB_D_PLUS','USB_D_MINUS','VBUS_FUSED']:nets.setdefault(b['netName'],{'track_segments':0,'sum_track_length_mm':0,'vias':0})['vias']+=1
 metrics[name]=nets
metrics['scope']='Deduplicated native LINE sum including branches; not endpoint electrical length or differential skew';(D/'E20C-routing-metrics.json').write_text(json.dumps(metrics,indent=2));print(metrics)
