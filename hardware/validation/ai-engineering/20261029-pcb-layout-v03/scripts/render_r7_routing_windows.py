from pathlib import Path
import sys,json
import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
from shapely.geometry import box
P=Path(__file__).resolve().parents[1];sys.argv=['geo','--snapshot','/tmp/main-r7-20261101-routed-reopened.json','--plan','snapshots/main-r7-20261101-controls-stage2.json'];ctx={'__name__':'geo','__file__':str(P/'scripts/audit_u8_power_plan.py')};src=(P/'scripts/audit_u8_power_plan.py').read_text();exec(compile(src.split('def conflicts',1)[0],ctx['__file__'],'exec'),ctx)
windows=[('SPK_DIN',1,(7.5,42.5,11,46)),('IMU_INT',2,(18.5,39,22,43)),('KEY_LEFT',1,(7.4,74.3,14.8,78.2)),('KEY_RIGHT',2,(7.4,74.3,14.8,78.2)),('USB_CC1',2,(10.5,5.5,16.5,10.5)),('SPK_DIN',1,(1.2,83.5,6,88.8))]
fig,axs=plt.subplots(3,2,figsize=(14,17));nets=sorted({o[1]for o in ctx['obstacles']+ctx['proposed']});colors={n:plt.cm.tab20(i%20)for i,n in enumerate(nets)};colors['GND']='#bbbbbb'
for ax,(target,layer,bounds)in zip(axs.flat,windows):
 window=box(*bounds)
 for oid,net,layers,geom,typ in ctx['obstacles']+ctx['proposed']:
  if layer not in layers or not geom.intersects(window):continue
  q=geom.intersection(window)
  for f in q.geoms if hasattr(q,'geoms')else[q]:
   if f.geom_type=='Polygon':ax.fill(*f.exterior.xy,color='#ff00aa'if net==target else colors[net],alpha=.78)
  if typ in('pad','th_pad')and window.covers(geom.centroid):ax.text(geom.centroid.x,geom.centroid.y,oid+'\n'+net,fontsize=5.5,ha='center',va='center')
 ax.set_xlim(bounds[0],bounds[2]);ax.set_ylim(bounds[1],bounds[3]);ax.set_aspect('equal');ax.grid(alpha=.2);ax.set_title(target+' layer '+str(layer)+' (native copper + proposal)')
fig.tight_layout();fig.savefig(P/'demonstration/main-r7-blocked-pad-diagnostics.png',dpi=160)
