from pathlib import Path
C=Path('/tmp/pack-v03-e21-cache');s=(C/'e23_route_bottom.py').read_text();exec(s[:s.index('# Route high-edge')])
from scipy.ndimage import label
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
b,v=a.masks('I2S_WS');fig,axs=plt.subplots(1,2,figsize=(14,9))
for l,ax in enumerate(axs):
 lab,n=label(~b[l]);pt=a.pad('U3',1)if l==0 else a.pad('U4',14);_,y,x=a.decode(a.node(pt,l+1));k=lab[y,x];print('side',l+1,'pincomponent',k,'pixels',int((lab==k).sum()),'viaavailable',int(((lab==k)&~v).sum()),'p',pt,flush=True)
 ax.imshow(b[l],origin='lower',extent=(a.xs[0],a.xs[-1],a.ys[0],a.ys[-1]),alpha=.65,cmap='Greys');ax.imshow(v,origin='lower',extent=(a.xs[0],a.xs[-1],a.ys[0],a.ys[-1]),alpha=.15,cmap='Reds')
 for ref in ['U3','U4','C3','C10','U8','R17']:
  for p in r['pins'][ref]:
   if p['layer']==l+1:ax.text(p['x']*.0254,p['y']*.0254,ref+'.'+p['padNumber'],fontsize=8)
 ax.set(xlim=(2,14),ylim=(62,71),title=f'Layer{l+1} grey=trace-blocked/red=via-blocked');ax.grid()
fig.tight_layout();fig.savefig(C/'E23-masks.png',dpi=140)
