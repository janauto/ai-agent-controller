import json, math, hashlib, datetime
from pathlib import Path
from collections import Counter
from shapely.geometry import Polygon,LineString,Point,box
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
C=Path('/tmp/pack-v03-e21-cache');D=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261103-audio-crosstalk/E23-layout')
base=json.loads((C/'E21-recovery-snapshot.json').read_text())['result'];geo=json.loads((C/'geometry.json').read_text())['result'];docs=json.loads((C/'E21-archive-docs.json').read_text())
rows=[tuple(map(json.loads,s.split('||',1)))for s in base['source'].split('|\n')if s.strip()]
components={x['designator']:x for x in geo['components']};src={h.get('id'):b for h,b in rows if h['type']=='COMPONENT'}
assert base['pcbDrc']==[] and base['schDrc']==[]
for c in components.values():
 b=src[c['primitiveId']];assert abs(c['x']-b['x'])<1e-5 and abs(c['y']-b['y'])<1e-5 and c['rotation']==b['angle']
# Only coordinates/pads are reused from older geometry; baseline source and model attributes remain E21.
def simple_poly(path):
 assert all(not isinstance(x,str)or x=='L' for x in path),'unsupported curve in body'
 v=[x*.0254 for x in path if isinstance(x,(int,float))];return Polygon(list(zip(v[::2],v[1::2])))
def body(c):
 shapes=[simple_poly(b['path']) for h,b in docs[c['footprint']['uuid']]['records'] if h['type']=='POLY' and b.get('layerId')==48 and not any(x in ['ARC','CIRCLE','R']for x in b['path']if isinstance(x,str))]
 if not shapes:return None
 g=unary_union(shapes)
 if c['layer']==2:g=scale(g,xfact=1,yfact=-1,origin=(0,0))
 return translate(rotate(g,c['rotation'],origin=(0,0)),c['x']*.0254,c['y']*.0254)
bodies={ref:body(c)for ref,c in components.items()}
def pad_shape(p):
 a=p['pad']
 if a[0]=='POLYGON':
  # Known mic arc pads are already global; source polygon vertex approximation is used only for bounds.
  v=[x*.0254 for x in a[1] if isinstance(x,(int,float))];return Polygon(list(zip(v[::2],v[1::2]))).buffer(0)
 w,h=a[1]*.0254,a[2]*.0254;g=box(-w/2,-h/2,w/2,h/2)
 if a[0] in ['ELLIPSE','ROUND']:g=scale(Point(0,0).buffer(1),w/2,h/2)
 if a[0]=='OVAL':g=LineString([(-max(w-h,0)/2,-max(h-w,0)/2),(max(w-h,0)/2,max(h-w,0)/2)]).buffer(min(w,h)/2)
 return translate(rotate(g,p['rotation'],origin=(0,0)),p['x']*.0254,p['y']*.0254)
pads=[{'ref':ref,'number':p['padNumber'],'net':p['net'],'layers':{1,2}if p['layer']==12 else {p['layer']},'g':pad_shape(p)}for ref,pp in geo['pins'].items()for p in pp]
variants={'A_prior_translation':{'U4':(8.5,48,180),'C14':(5.5,48,90),'C15':(5,43,180),'R5':(7,50.7,0)},'B_rotated_amp':{'U4':(8.5,48,270),'C14':(8.8,44.6,90),'C15':(5,43,180),'R5':(5.2,47.2,0),'R20':(4.3,50,0)}}
variants['C_rotated_decoupling']={**variants['B_rotated_amp'],'C14':(8.8,44.6,270),'C15':(11.1,44.6,270)}
variants['D_mic_fixed_port']={**variants['C_rotated_decoupling'],'U3':(4.71032332,67.71400986,90),'C3':(3.25,64.6,270),'R3':(8.0,67.3,0)}
variants['E_mic_clearance_revised']={**variants['D_mic_fixed_port'],'C3':(3.0,64.1,270)}
variants['F_bottom_amp']={**variants['E_mic_clearance_revised'],'U4':(11.5,64.8,0,2),'C14':(14.9,63.9,0,2),'C15':(14.9,61.3,0,2),'R5':(11.5,59.0,0,2),'R20':(19.2,64.0,0,2)}
def moved(g,ref,m):
 if ref not in m:return g
 c=components[ref];x,y=c['x']*.0254,c['y']*.0254;nx,ny,ang=m[ref][:3];newlayer=m[ref][3]if len(m[ref])>3 else c['layer']
 g=rotate(g,-c['rotation'],origin=(x,y))
 if newlayer!=c['layer']:g=scale(g,xfact=1,yfact=-1,origin=(x,y))
 return translate(rotate(g,ang,origin=(x,y)),nx-x,ny-y)
results={}
for name,moves in variants.items():
 bb={ref:moved(g,ref,moves) if g is not None else None for ref,g in bodies.items()};pp=[{**p,'g':moved(p['g'],p['ref'],moves),'layers':{moves[p['ref']][3]}if p['ref']in moves and len(moves[p['ref']])>3 else p['layers']}for p in pads]
 near=[];cp=[];affected={};pinpos={}
 for ref in moves:
  c=components[ref]
  for other,g in bb.items():
   if other==ref or g is None or bb[ref] is None or (moves[ref][3]if len(moves[ref])>3 else c['layer'])!=(moves[other][3]if other in moves and len(moves[other])>3 else components[other]['layer']):continue
   gap=bb[ref].distance(g)
   if gap<2:near.append({'a':ref,'b':other,'body_clearance_mm':round(gap,4)})
  for p in pp:
   if p['ref']!=ref:continue
   pinpos[f"{ref}.{p['number']}"]={'net':p['net'],'xy_mm':[round(p['g'].centroid.x,5),round(p['g'].centroid.y,5)]}
   for q in pp:
    if q['ref']==ref or not p['layers'].intersection(q['layers']):continue
    gap=p['g'].distance(q['g'])
    if gap<.152:cp.append({'a':ref+'.'+p['number'],'b':q['ref']+'.'+q['number'],'gap':round(gap,4)})
   for h,b in rows:
    if h['type']!='LINE' or b['layerId']not in p['layers'] or b['netName']==p['net']:continue
    g=LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2)
    if p['g'].distance(g)<.152:affected[h['id']]={'net':b['netName'],'ref':ref}
 result={'variant':name,'applied_to_native':False,'moves_absolute_mm_deg':moves,'same_face_body_gaps_under_2mm':sorted(near,key=lambda x:x['body_clearance_mm']),'body_gaps_below_handwork_target_1mm':[x for x in near if x['body_clearance_mm']<.9999],'pad_pair_conflicts':cp,'existing_routes_requiring_review':affected,'pin_positions':pinpos,'body_source':'embedded footprint layer48 nominal package outline; not tolerance or 3D validation','native_drc':'NOT_RUN','signal_integrity':'NOT_VALIDATED'}
 results[name]=result;(D/'candidates'/f'{name}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
 fig,axs=plt.subplots(1,2,figsize=(13,9)); bounds=box(1,55,23,74)if name=='F_bottom_amp'else box(1,37,18,58)
 for ax,after in zip(axs,[False,True]):
  bs=bb if after else bodies;ps=pp if after else pads
  for ref,g in bs.items():
   if g is None or not g.intersects(bounds):continue
   geoms=list(g.geoms)if hasattr(g,'geoms')else[g]
   for gg in geoms:ax.fill(*gg.exterior.xy,color='#7bbee4'if ref in moves else '#ddd',alpha=.5)
   if g.centroid.within(bounds):ax.text(g.centroid.x,g.centroid.y,ref,fontsize=8,ha='center',va='center')
  for p in ps:
   g=p['g']
   if not g.intersects(bounds):continue
   geoms=list(g.geoms)if hasattr(g,'geoms')else[g]
   for gg in geoms:ax.fill(*gg.exterior.xy,color='#c62525'if 1 in p['layers']else '#3967b7',alpha=.65)
  ax.set(xlim=(bounds.bounds[0],bounds.bounds[2]),ylim=(bounds.bounds[1],bounds.bounds[3]),aspect='equal',xlabel='X / mm',ylabel='Y / mm',title='Offline proposed placement (UNROUTED)'if after else 'E21 baseline placement');ax.grid(alpha=.2)
 fig.suptitle(name+' | Source-derived comparison, NOT native screenshots or acceptance evidence');fig.tight_layout();fig.savefig(D/'evidence'/f'{name}.png',dpi=150);plt.close(fig)
summary={'date':'2026-11-03','baseline_sha256':hashlib.sha256((C/'E21-recovery-snapshot.epro2').read_bytes()).hexdigest(),'baseline_checks':{'pcb':base['pcbDrc'],'sch':base['schDrc']},'variants':{n:{'body_gap_fail_count':len(v['body_gaps_below_handwork_target_1mm']),'pad_conflicts':len(v['pad_pair_conflicts']),'affected_existing_lines':len(v['existing_routes_requiring_review'])}for n,v in results.items()},'mic_body_unchanged':False,'mic_port_preservation':'D/E/F rotate around nominal acoustic hole; independently verify native hole after apply','native_checks_not_performed_by_this_script':True}
(D/'checks'/'placement-screen-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(summary,ensure_ascii=False,indent=2))
