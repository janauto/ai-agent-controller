#!/usr/bin/env python3
"""Draw native footprint coordinates on separate faces; this is not an EDA screenshot."""
import argparse,json,pathlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as Patch, Circle
from matplotlib.font_manager import FontProperties
from shapely.ops import unary_union
import check_geometry as g
from audit_copper_connectivity import pad_shape

ap=argparse.ArgumentParser();ap.add_argument('before',type=pathlib.Path);ap.add_argument('after',type=pathlib.Path);ap.add_argument('output',type=pathlib.Path);a=ap.parse_args()
cache=pathlib.Path('/tmp/pack-v03-footprints-assembly.json')
if cache.exists():g._footprint_cache.update(json.loads(cache.read_text()))
font=FontProperties(fname='/System/Library/Fonts/STHeiti Light.ttc')
fig,axes=plt.subplots(1,4,figsize=(13,13.5),layout='constrained')
fig.patch.set_facecolor('#f5f6f2')
for ax,(file,side,title) in zip(axes,[(a.before,1,'调整前 · A 面'),(a.after,1,'手焊布局 · A 面'),(a.before,2,'调整前 · B 面'),(a.after,2,'手焊布局 · B 面')]):
    data=json.loads(file.read_text())['result']
    ax.add_patch(Patch(list(g.OUTLINE.exterior.coords),facecolor='#e1ede7',edgecolor='#276758',lw=1.5))
    for x,y in [(5,14.5),(19,14.5),(12,72.5)]:
        ax.add_patch(Circle((x,y),2.5,fill=False,ec='#b67833',ls='--',lw=.8));ax.add_patch(Circle((x,y),1.1,fc='white',ec='#8a714f',lw=.8))
    for dv in data['devices']:
        c=dv['component']
        if c['layer']!=side:continue
        bodies=[]
        for h,p in g.load_footprint(c)['records']:
            shape=None;isbody=h['type']=='POLY' and p.get('layerId')==48
            if isbody:shape=g.transform(g.pathshape(p['path']),c);bodies.append(shape)
            if h['type']=='PAD':shape=g.transform(pad_shape(p),c)
            if shape is None:continue
            for part in list(shape.geoms)if hasattr(shape,'geoms')else[shape]:
                ax.add_patch(Patch(list(part.exterior.coords),facecolor='#398d79' if isbody else '#e4b968',edgecolor='#195646'if isbody else '#8c702f',lw=.35,alpha=.7 if isbody else 1))
        center=unary_union(bodies).centroid if bodies else None
        x,y=(center.x,center.y)if center is not None else(c['x']*.0254,c['y']*.0254)
        ax.text(x,y,c['designator'],ha='center',va='center',fontsize=6.3,color='#102e28',bbox=dict(facecolor='white',alpha=.7,pad=.1,edgecolor='none'))
    ax.set_title(title,fontproperties=font,fontsize=14,pad=12);ax.set_aspect('equal');ax.set_xlim(-1.8,25.8);ax.set_ylim(-1.5,104)
    ax.set_xticks([0,12,24]);ax.set_yticks(range(0,101,10));ax.grid(alpha=.13);ax.set_facecolor('#f5f6f2');ax.set_xlabel('X / mm');ax.tick_params(labelsize=8)
fig.suptitle('PACK V0.3 · 双层主板手工焊接布局对比',fontproperties=font,fontsize=21)
fig.text(.5,.003,'原生回读坐标绘图，非软件截图；A/B 使用同一 XY 坐标。仅展示器件与焊盘，走线待重整；不代表发板或实板验收。',ha='center',fontproperties=font,fontsize=9,color='#535f58')
fig.savefig(a.output,dpi=170,facecolor=fig.get_facecolor());plt.close(fig)
print(a.output)
