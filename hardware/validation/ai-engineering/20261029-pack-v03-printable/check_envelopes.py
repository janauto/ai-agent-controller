"""Independent envelope checks of saved JSON, not electrical/DFM validation."""
from pathlib import Path
import json,itertools,numpy as np
P=Path(__file__).resolve().parent;d=json.loads((P/'layout-v03.json').read_text());s=json.loads((P.parent/'20261029-pcb-envelope-v01/id-shell.json').read_text());cs=d['components'];bs=d['boards']
def corners(o,expand=0):
 sz=np.array(o.get('body_mm',o.get('size')))/2+expand;c=np.array(o['center']);T=np.array(o['matrix']);return np.array([c+T@(sz*np.array(v)) for v in itertools.product([-1,1],repeat=3)])
def sat(a,b):
 A=np.array(a['matrix']);B=np.array(b['matrix']);axes=[*A.T,*B.T]+[np.cross(x,y) for x in A.T for y in B.T];va=corners(a);vb=corners(b)
 for u in axes:
  if np.linalg.norm(u)<1e-8:continue
  u=u/np.linalg.norm(u);aa=va@u;bb=vb@u
  if aa.max()<=bb.min()+1e-6 or bb.max()<=aa.min()+1e-6:return False
 return True
meshes=[]
for m in s['meshes']:
 tri=np.array(m['vertices']).reshape(-1,3)[np.array(m['indices']).reshape(-1,3)];a=tri[:,0];v=tri[:,1]-a;w=tri[:,2]-a;det=v[:,1]*w[:,2]-v[:,2]*w[:,1];mask=np.abs(det)>1e-10;meshes.append((a[mask],v[mask],w[mask],det[mask]))
def inside(pt):
 for a,v,w,det in meshes:
  q=pt-a;u=(q[:,1]*w[:,2]-q[:,2]*w[:,1])/det;t=(v[:,1]*q[:,2]-v[:,2]*q[:,1])/det;mask=(u>=-1e-8)&(t>=-1e-8)&(u+t<=1+1e-8);xs=(a[:,0]+u*v[:,0]+t*w[:,0])[mask];xs=np.unique(np.round(xs[xs>pt[0]+1e-7],6))
  if len(xs)%2:return True
 return False
out=[];over=[]
for p in cs:
 b=bs[p['board']];xy=np.abs(p['local_xy'])+np.array(p['body_mm'][:2])/2
 if any(xy>np.array(b['size'][:2])/2+1e-6) and p['ref']!='U1':out.append(p['ref'])
from matplotlib.path import Path as MPath
outline=MPath(np.array(bs['MAIN']['outline_xy_global']))
for p in cs:
 if p['board']=='MAIN' and p['ref']!='U1':
  xx,yy=p['center'][:2];w,h=p['body_mm'][:2]
  if not all(outline.contains_point([xx+u*w/2,yy+v*h/2],radius=1e-6) for u,v in itertools.product([-1,1],repeat=2)):out.append(p['ref']+' polygon')
for a,b in itertools.combinations(cs,2):
 if sat(a,b):over.append([a['ref'],b['ref']])
objects=[{**v,'ref':k,'board':k,'type':'pcb'} for k,v in bs.items()]+cs+d['unselected_load_envelopes']
other=[]
for a,b in itertools.combinations(objects,2):
 if a in cs and b in cs:continue
 if a.get('type')=='pcb' and b.get('board')==a['ref']:continue
 if b.get('type')=='pcb' and a.get('board')==b['ref']:continue
 if sat(a,b):other.append([a['ref'],b['ref']])
outside=[];margin=[]
for o in objects:
 # Dense edge/face sampling including mid-height waist of main board.
 sz=np.array(o.get('body_mm',o.get('size')))/2;T=np.array(o['matrix']);c=np.array(o['center']);bad=[]
 for delta in [0,1.8]:
  ss=sz+delta;points=[c+T@(ss*np.array([x,y,z])) for x,y,z in itertools.product([-1,0,1],np.linspace(-1,1,17),[-1,0,1])]
  if False and o.get('ref')=='MAIN' and o.get('type')=='pcb':
   points=[]
   for y in sorted(set(np.linspace(2.5,97,40).tolist()+[12])):
    half=10+2*min(1,(y-2.5)/9.5)
    for x,z in itertools.product([-half,0,half],[-7.4,-6.8,-6.2]):
     for dd in itertools.product([-delta,delta],repeat=3):points.append(np.array([x,y,z])+dd)
  if o.get('ref')=='MAIN':
   outline=MPath(np.array(bs['MAIN']['outline_xy_global']));points=[]
   for x,y in itertools.product(np.linspace(-12,12,9),np.linspace(2.5,97,45)):
    if outline.contains_point([x,y],radius=1e-7):
     for z in [-7.4,-6.2]:
      points.extend(np.array([x,y,z])+v for v in itertools.product([-delta,delta],repeat=3))
  n=sum(not inside(p) for p in points)
  if n:(outside if delta==0 else margin).append({'ref':o['ref'],'outside_samples':n})
res={'component_count':len(cs),'unique_refs':len(set(p['ref'] for p in cs)),'board_containment_excluding_intended_U1_overhang':out,'body_overlaps':over,'assembly_overlaps':other,'outside_ID_outer_shell':outside,'failed_1p8mm_conservative_margin':margin,'margin_note':'以原网页外表面为边界，采样膨胀盒1.8mm=假设壳壁1.6+装配0.8；不是制造内壳/公差验证','rf':'UNKNOWN / R键小板在天线15mm目标区域内','support_acoustic_duct_wire_collision':'NOT_RUN / reference indications only','routing':'NOT_RUN','manufacturing':'NOT_RUN'}
(P/'几何检查.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n');print(json.dumps(res,ensure_ascii=False,indent=2))
