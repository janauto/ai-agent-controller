exec(open('/tmp/pack-v03-e21-cache/e24_mic_ground_probe.py').read().split("a.route('MIC_DOUT'")[0])
import numpy as np
from scipy.ndimage import label
from collections import Counter
block,vm=a.masks('MIC_DOUT');labs=[];counts=[]
for l in [0,1]:
 lab,n=label(~block[l]);labs.append(lab);counts.append(n)
par=list(range(sum(counts)+2))
def root(i):
 while par[i]!=i:par[i]=par[par[i]];i=par[i]
 return i
pairs=np.unique(np.stack([labs[0][~vm],labs[1][~vm]],axis=1),axis=0)
for u,v in pairs:
 if u and v:par[root(int(u))]=root(int(v)+counts[0]+1)
roots=[]
for l in [0,1]:
 mapping=np.array([0]+[root(i+(counts[0]+1 if l else 0))for i in range(1,counts[l]+1)]);roots.append(mapping[labs[l]])
for ref,num,lay in [('U1',6,1),('U3',6,1),('R3',1,1)]:
 ll,y,x=a.decode(a.node(a.pad(ref,num),lay));rr=roots[ll][y,x];print(ref,num,'blocked',block[ll,y,x],'region',rr,'totalcells',sum((r==rr).sum()for r in roots));
 for l in [0,1]:
  yy,xx=np.where(roots[l]==rr)
  if len(xx): print('layer',l+1,'bounds',[a.xs[xx.min()],a.ys[yy.min()],a.xs[xx.max()],a.ys[yy.max()]])
np.savez('/tmp/pack-v03-e21-cache/E24-MIC-regions.npz',roots=roots,block=block)
