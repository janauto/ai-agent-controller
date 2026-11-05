import route_audio as a,json
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
r=json.loads((a.C/'E22-stopped.json').read_text())['result'];rows=[[json.loads(l) for l in row.split('||',1)]for row in r['source'].split('|\n')if row.strip()]
obs=[(n,ls,g,i)for n,ls,g,i in a.obs if '.'in i]
for h,b in rows:
 if h['type']=='LINE':obs.append((b['netName'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
 if h['type']=='VIA':obs.append((b['netName'],{1,2},a.Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),h['id']))
fig,axs=plt.subplots(1,2,figsize=(15,9))
colors={'3V3':'orange','GND':'gray','I2S_BCLK':'blue','I2S_WS':'green','MIC_DOUT':'red','SPK_DIN':'magenta','CHG_INT':'purple','USB_VBUS_PRESENT':'brown','AMP_EN':'cyan','I2C_SDA':'lime'}
for layer,ax in enumerate(axs,1):
 for n,ls,g,i in obs:
  if layer not in ls or not g.intersects(a.box(1.8,66,6.5,71)):continue
  x,y=g.exterior.xy;ax.fill(x,y,color=colors.get(n,'black'),alpha=.65)
  if '.'in i:ax.text(g.centroid.x,g.centroid.y,i,fontsize=6)
 ax.set(xlim=(1.8,6.5),ylim=(66,71),aspect='equal',title=f'Native partial layer {layer}');ax.grid(alpha=.3)
fig.savefig(a.C/'E22-native-mic.png',dpi=170)
