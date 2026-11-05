import route_audio as a
import json,math,sys,time
from pathlib import Path
from shapely.geometry import Point,LineString,Polygon,box
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
import numpy as np
from shapely import contains_xy,prepare
C=a.C;r=json.loads((C/'E23-H2-readback.json').read_text())['result'];a.r=r
rows=[tuple(map(json.loads,s.split('||',1)))for s in r['source'].split('|\n')if s.strip()]
full={'I2S_BCLK','I2S_WS','MIC_DOUT','SPK_DIN','PA_GAIN','AMP_SD','SPK_OUT_P','SPK_OUT_N','AMP_EN','USB_VBUS_PRESENT','CHG_INT','I2C_SCL'}
local={'98fc1a37f3bea96e','6f6a57d100678dbb','01e428f9ed2e9c99','957d8e444f1421e7','68808fb2eca6de4a','ce2890a38d724d63','3009a6643034436f','fb8760b71d943e13','6a077678731971f8','81ede8378973417c'}
remove={};obs=[];pads=[]
for h,b in rows:
 t=h['type'];n=b.get('netName','');id=h.get('id')
 if t not in ['LINE','VIA']:continue
 g=LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2)if t=='LINE'else Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2)
 ls={b['layerId']}if t=='LINE'else{1,2}
 why=None
 if n in full:why='affected audio/control network'
 if id in local:why='local old power/control segment'
 if n=='VSYS' and g.intersects(box(2,37,10,50)):why='old amplifier supply branch'
 if n=='GND' and t=='LINE' and ls=={1} and (g.intersects(box(4,38,11.6,51)) or g.intersects(box(2.2,66.5,6.8,72))):why='old amplifier/microphone ground branch'
 if n=='GND'and g.intersects(box(2.8,62,15,90))and not any(g.intersects(Point(x,y).buffer(.6))for x,y in [(9.1,87.35),(10.5,86),(10.5,84.6)]):why='local ground stitching to reconstruct after audio route'
 if why:remove[id]={'type':t,'net':n,'reason':why};continue
 obs.append((n,ls,g,id))
for ref,pp in r['pins'].items():
 for p in pp:
  ap=p['pad'];typ=ap[0]
  if typ=='POLYGON':g=a.pathpoly(ap[1])
  else:
   w,hh=ap[1]*.0254,ap[2]*.0254;g=box(-w/2,-hh/2,w/2,hh/2)
   if typ in ['ELLIPSE','ROUND']:g=scale(Point(0,0).buffer(1),w/2,hh/2)
   if typ=='OVAL':g=LineString([(-max(w-hh,0)/2,-max(hh-w,0)/2),(max(w-hh,0)/2,max(hh-w,0)/2)]).buffer(min(w,hh)/2)
   g=translate(rotate(g,p['rotation'],origin=(0,0)),p['x']*.0254,p['y']*.0254)
  row=(p['net'],{1,2}if p['layer']==12 else {p['layer']},g,ref+'.'+p['padNumber']);obs.append(row);pads.append(row)
# Remove old copper that conflicts with moved pads, retaining exact IDs/reasons.
fixed=[]
for n,ls,g,id in obs:
 if '.' not in id and any(n!=pn and ls.intersection(pl) and g.distance(pg)<.152 for pn,pl,pg,pi in pads):
  remove[id]={'type':'LINE_OR_VIA','net':n,'reason':'existing copper collides with newly placed pad'}
 else:fixed.append((n,ls,g,id))
a.obs=obs=fixed;a.new=[];a.special=[]
# Keep true mechanical regions. No new native rule and no artificial USB region is applied to CAD.
for h,b in rows:
 if h['type']=='REGION'and 'TRACK'in b.get('prohibitType',[]):
  for path in b['path']:a.special.append(({1,2}if b['layerId']==12 else{b['layerId']},a.pathpoly(path)))
for xy in [(12,72.5),(5,14.5),(19,14.5)]:a.special.append(({1,2},Point(*xy).buffer(2.5)))
# Project copper separation goal; engineering screening, not vendor or native DRC rule.
for n,ls,g,id in obs:
 if n.startswith('USB_D'):a.special.append(({1,2},g.buffer(.35)))
# Acoustic drill keepout, same center after rotation. Native footprint hole radius0.2mm.
a.special.append(({1,2},Point(4.71032332,68.50001286).buffer(.3524)))
base_masks=a.masks
# No new via copper within0.10mm of any component pad (handwork criterion).
def masks(n):
 b,v=base_masks(n);g=unary_union([g.buffer(.35)for nn,ll,g,id in pads]);prepare(g);v|=contains_xy(g,a.X,a.Y);return b,v
a.masks=masks
failed=[];done=[]
def attempt(n,ref1,p1,ref2,p2,width=.16):
 assert next(p['net']for p in r['pins'][ref1]if p['padNumber']==str(p1))==n,(n,ref1,p1)
 assert next(p['net']for p in r['pins'][ref2]if p['padNumber']==str(p2))==n,(n,ref2,p2)
 a.width=width
 try:a.route(n,a.pad(ref1,p1),a.pad(ref2,p2),next(p['layer']for p in r['pins'][ref1]if p['padNumber']==str(p1)),next(p['layer']for p in r['pins'][ref2]if p['padNumber']==str(p2)));done.append([n,ref1,p1,ref2,p2])
 except RuntimeError as e:failed.append({'net':n,'from':[ref1,p1],'to':[ref2,p2],'error':str(e)});print('FAIL',e,flush=True)
def xy(n,p,q,l1=1,l2=1,width=.16):
 a.width=width
 try:a.route(n,p,q,l1,l2);done.append([n,p,q])
 except RuntimeError as e:failed.append({'net':n,'from':p,'to':q,'error':str(e)});print('FAIL',e,flush=True)
def preset_line(net,layer,points,w=.16):
 g=LineString(points).buffer(w/2)
 bad=[(id,n,round(g.distance(gg),4))for n,ll,gg,id in obs if n!=net and layer in ll and g.distance(gg)<.152]
 for q in a.new:
  gg=LineString(q['points']).buffer(q.get('width',.16)/2)if q['type']=='line'else Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
  if q['net']!=net and layer in q['layers']and g.distance(gg)<.152:bad.append(('planned',q['net'],round(g.distance(gg),4)))
 if bad:raise RuntimeError(('invalid preset line',net,bad))
 a.new.append({'type':'line','net':net,'layers':[layer],'points':points,'width':w})
def preset_via(net,pt):
 g=Point(*pt).buffer(.25)
 bad=[(id,n,round(g.distance(gg),4))for n,ll,gg,id in obs if n!=net and g.distance(gg)<.152]
 for q in a.new:
  gg=LineString(q['points']).buffer(q.get('width',.16)/2)if q['type']=='line'else Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
  if q['net']!=net and g.distance(gg)<.152:bad.append(('planned',q['net'],round(g.distance(gg),4)))
 if bad:raise RuntimeError(('invalid preset via',net,pt,bad))
 near=[id for n,ll,gg,id in pads if g.distance(gg)<.1]
 if near:raise RuntimeError(('via near pad',net,pt,near))
 a.new.append({'type':'via','net':net,'layers':[1,2],'points':[pt],'diameter':.5})
lanes=[('I2S_BCLK',4,7.8,78.4,[(7.8,78.4),(7.8,72.05),(8.05,71.8)]),('I2S_WS',5,7.1,78.1,[(7.1,78.1),(7.1,71.55),(6.35,70.8)]),('MIC_DOUT',6,6.4,78.4,[(6.4,78.4),(6.4,71.6)]),('SPK_DIN',7,5.7,78.1,[(5.7,78.1),(5.7,72.4)])]
for net,pin,x,y,pts in lanes:
 p=a.pad('U1',pin);preset_line(net,1,[p,(x-.3,p[1]),(x,p[1]-.3),(x,y)]);preset_via(net,(x,y));preset_line(net,2,pts);preset_via(net,pts[-1])
for net,pin,pt in [('AMP_EN',9,(4.75,83.54)),('USB_VBUS_PRESENT',8,(5,84.81)),('CHG_INT',19,(10.1,77.1))]:
 preset_line(net,1,[a.pad('U1',pin),pt]);preset_via(net,pt)
preset_line('I2C_SCL',1,[a.pad('U1',17),(7.55,75.2),(8.25,74.5),(8.5,74.5)]);preset_via('I2C_SCL',(8.5,74.5))
for net,pin,pt in [('MIC_DOUT',6,(4.71,65.5)),('I2S_WS',1,(6.4,66.43)),('I2S_BCLK',4,(3.05,67.25))]:
 preset_line(net,1,[a.pad('U3',pin),pt]);preset_via(net,pt)
preset_line('3V3',1,[a.pad('C3',1),(2.35,65.45),(2.35,70.8),a.pad('R4',1)],.25)
preset_line('I2S_WS',2,[a.pad('U4',14),(8.1,64.549),(7.8,64.249),(7.8,64.0)]);preset_via('I2S_WS',(7.8,64.0))
preset_line('I2S_BCLK',2,[a.pad('U4',16),(9.6,65.5498),(9.6,66.3)]);preset_via('I2S_BCLK',(9.6,66.3))
preset_line('SPK_DIN',2,[a.pad('U4',1),(10.75,66.8),(10.65,66.9),(10,66.9)]);preset_via('SPK_DIN',(10,66.9))
preset_line('CHG_INT',1,[a.pad('U5','A1'),(5.4,59.2)]);preset_via('CHG_INT',(5.4,59.2))
preset_line('CHG_INT',1,[a.pad('R4',2),(5.1,70.954),(5.1,70.5)]);preset_via('CHG_INT',(5.1,70.5))
preset_line('I2C_SCL',1,[a.pad('U5','B1'),(5.8,60.8),(6,60.6)]);preset_via('I2C_SCL',(6,60.6))
preset_line('I2S_BCLK',2,[(3.05,67.25),(3.05,68.9),(4.2,70.05),(4.2,71.25),(5.65,71.25)]);preset_via('I2S_BCLK',(5.65,71.25))
preset_line('I2S_BCLK',1,[(5.65,71.25),(5.65,70.0),(7.15,68.5),(9.45,68.5),(9.45,66.65),(9.6,66.5),(9.6,66.3)])
preset_line('USB_VBUS_PRESENT',2,[a.pad('R19',2),(14.05,68.6),(14.55,68.1)]);preset_via('USB_VBUS_PRESENT',(14.55,68.1))
# Search only a short R2 escape with exact copper/via masks, before global routing.
a.width=.16;bp,vp=a.masks('I2C_SCL');pt=a.pad('R2',2);dd=(a.X-pt[0])**2+(a.Y-pt[1])**2;inds=np.flatnonzero((~vp)&(~bp[0])&(~bp[1])&(dd<2.5**2));inds=sorted(inds,key=lambda ix:dd.ravel()[ix]);tried=[];escape_ok=False
for ix in inds:
 yy,xx=divmod(int(ix),a.W);q=(float(a.xs[xx]),float(a.ys[yy]))
 if any(math.dist(q,qq)<.3 for qq in tried):continue
 tried.append(q);before=len(a.new)
 try:
  preset_via('I2C_SCL',q);a.route('I2C_SCL',pt,q,2,2)
  length=sum(LineString(qq['points']).length for qq in a.new[before:]if qq['type']=='line')
  if length>3:raise RuntimeError('local escape detour')
  print('R2 verified local escape',q,length,flush=True);escape_ok=True;break
 except RuntimeError:a.new=a.new[:before]
 if len(tried)>=24:break
if not escape_ok:raise RuntimeError('R2 no short legal escape; do not apply')
# Freeze short local power and return paths before audio trunks.
attempt('VSYS','U4',7,'U4',8,.2)
attempt('VSYS','U4',7,'C14',1,.25)
attempt('VSYS','C14',1,'C15',1,.4)
attempt('VSYS','C14',1,'C10',1,.4)
attempt('VSYS','C14',1,'R5',1,.25)
xy('VSYS',a.pad('C14',1),(8,58.4),l1=2,width=.4)
attempt('3V3','U3',5,'C3',1,.25)
attempt('3V3','C3',1,'C19',1,.3)
attempt('3V3','R4',1,'C3',1,.25)
for pin in [3,11,15]:attempt('GND','U4',pin,'U4',17,.2)
attempt('PA_GAIN','R5',2,'U4',2)
attempt('AMP_SD','R20',2,'U4',4)
attempt('CHG_INT','R4',2,'U5','A1')
attempt('USB_VBUS_PRESENT','U10',1,'R19',2)
attempt('MIC_DOUT','U1',6,'U3',6)
attempt('MIC_DOUT','U3',6,'R3',1)
attempt('I2S_BCLK','U1',4,'U3',4)
attempt('I2S_WS','U1',5,'U3',1)
attempt('SPK_DIN','U1',7,'U4',1)
attempt('I2S_WS','U3',1,'U4',14)
attempt('I2S_BCLK','U3',4,'U4',16)
attempt('SPK_OUT_N','U4',10,'J3',2,.25)
attempt('SPK_OUT_P','U4',9,'J3',1,.25)
attempt('AMP_EN','U1',9,'R20',1)
attempt('USB_VBUS_PRESENT','U1',8,'U10',1)
attempt('USB_VBUS_PRESENT','U10',1,'R19',2)
for net in ['CHG_INT','I2C_SCL']:
 pp=[(ref,p['padNumber'])for ref,ps in r['pins'].items()for p in ps if p['net']==net]
 for ref,pn in pp[1:]:attempt(net,pp[0][0],pp[0][1],ref,pn)
# Ground via placements deferred until source-derived collision inspection, prior to native acceptance.
result={'source':'E23-H2-readback.json','remove':remove,'routes':a.new,'completed':done,'failed':failed,'native_applied':False,'native_drc':'NOT_RUN','usb_screening_clearance_mm':.35}
(C/'E23-H-route-v18-plan.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=int));print('SUMMARY',len(done),'done',len(failed),'failed',len(remove),'removed',flush=True)
