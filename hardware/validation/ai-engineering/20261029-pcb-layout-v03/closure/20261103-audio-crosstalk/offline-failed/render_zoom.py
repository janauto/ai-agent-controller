import route_audio as a,json
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,axs=plt.subplots(1,2,figsize=(14,10))
q=json.loads((a.C/'latest-route-plan.json').read_text())
for l,ax in enumerate(axs,1):
 for n,ls,g,i in a.obs:
  if l not in ls or (n=='SPK_DIN'and'.'not in i)or i.startswith('NEWPOWER'):continue
  if g.geom_type=='Polygon':
   x,y=g.exterior.xy;ax.fill(x,y,color={'3V3':'orange','GND':'gray','USB_VBUS_PRESENT':'purple','AMP_EN':'cyan'}.get(n,'#aaaaaa'),alpha=.6)
 for v in q:
  if v.get('existing')or l not in v['layers']:continue
  color={'I2S_BCLK':'blue','I2S_WS':'green','MIC_DOUT':'red','SPK_DIN':'magenta'}.get(v['net'],'black')
  if v['type']=='line':x,y=zip(*v['points']);ax.plot(x,y,color=color,linewidth=2)
  else:ax.add_patch(plt.Circle(v['points'][0],v.get('diameter',.5)/2,color=color))
 ax.set(xlim=(0,13),ylim=(66,92),aspect='equal',title=f'Layer{l}');ax.set_xticks(range(14));ax.set_yticks(range(66,93));ax.grid(alpha=.25)
fig.savefig(a.C/'zoom.png',dpi=150)
