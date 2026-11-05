import json,sys
from pathlib import Path
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle,Rectangle
C=Path('/tmp/pack-v03-e21-cache');r=json.loads((C/'E23-bottom-readback.json').read_text())['result'];plan=json.loads((C/'E23-route-bottom-v1-plan.json').read_text());remove=plan['remove'];rows=[tuple(map(json.loads,s.split('||',1)))for s in r['source'].split('|\n')if s.strip()]
fig,axs=plt.subplots(1,2,figsize=(18,20))
for ax,lay in zip(axs,[1,2]):
 for h,b in rows:
  if h.get('id')in remove:continue
  n=b.get('netName');t=h['type'];color={'GND':'#bbbbbb','3V3':'#b51d1d','VSYS':'#e67d17','VBUS_FUSED':'#e67d17','USB_D_PLUS':'#9b49c3','USB_D_MINUS':'#9b49c3'}.get(n,'#65978c')
  if t=='LINE'and b['layerId']==lay:
   xx=[b['startX']*.0254,b['endX']*.0254];yy=[b['startY']*.0254,b['endY']*.0254];ax.plot(xx,yy,color=color,lw=b['width']*.0254*8)
   if n!='GND'and 60<sum(yy)/2<93:ax.text(sum(xx)/2,sum(yy)/2,n,fontsize=4.5)
  if t=='VIA':ax.add_patch(Circle((b['centerX']*.0254,b['centerY']*.0254),b['viaDiameter']*.0254/2,color=color))
 for ref,pp in r['pins'].items():
  for p in pp:
   if p['layer']not in [lay,12]:continue
   x,y=p['x']*.0254,p['y']*.0254
   if not 60<y<93:continue
   ax.plot(x,y,'s',color='#333',ms=4);ax.text(x+.12,y+.1,ref+'.'+p['padNumber'],fontsize=5)
 ax.set(xlim=(0,24),ylim=(60,93),aspect='equal',title=f'Layer {lay} retained obstacles; not routed');ax.set_xticks(range(25));ax.set_yticks(range(60,94));ax.grid(alpha=.25)
fig.tight_layout();fig.savefig(C/'E23-obstacles.png',dpi=150)
