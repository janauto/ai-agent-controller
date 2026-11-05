import sys
sys.path.insert(0,'/tmp/pack-v03-e21-cache');import route_audio as a
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,ax=plt.subplots(figsize=(10,15))
for n,ls,g,i in a.obs:
 if g.geom_type=='Polygon':
  x,y=g.exterior.xy;ax.fill(x,y,color='#b8b8b8'if 1 in ls else'#adc4e0',alpha=.5)
for ls,g in a.special:
 if g.geom_type=='Polygon':x,y=g.exterior.xy;ax.fill(x,y,color='#ffaaaa',alpha=.3)
for q in a.json.loads((a.C/'audio-plan.json').read_text()):
 if q['type']=='line':x,y=zip(*q['points']);ax.plot(x,y,color='red'if q['layers']==[1]else'blue',linewidth=1.5)
 else:ax.scatter(*q['points'][0],color='green',s=20)
for ref in ['U1','U3','U4','SW5','SW6','SW7']:
 c=next(c for c in a.r['components']if c['designator']==ref);ax.text(c['x']*.0254,c['y']*.0254,ref)
ax.set(xlim=(0,24),ylim=(32,91),aspect='equal');ax.grid();fig.savefig(a.C/'plan.png',dpi=150)
