from pathlib import Path
import json,math
C=Path('/tmp/pack-v03-e21-cache');s=(C/'e23_route_bottom-v5.py').read_text();exec(s[:s.index('# Freeze short')])
plan=json.loads((C/'E23-route-bottom-v5-plan.json').read_text());a.new=[q for q in plan['routes']if q['net']in {'VSYS','3V3','GND','PA_GAIN','AMP_SD'}];failed=[];gdone=[]
for ref,pn in [('U4',3),('U4',11),('C14',2),('C15',2),('U3',2),('C3',2),('R3',2)]:
 p=a.pad(ref,pn);lay=next(pp['layer']for pp in r['pins'][ref]if pp['padNumber']==str(pn));a.width=.25;b,v=a.masks('GND');dd=(a.X-p[0])**2+(a.Y-p[1])**2;good=~v&~b[0]&~b[1]&(dd<2.5**2)
 inds=np.flatnonzero(good);inds=sorted(inds,key=lambda ix:dd.ravel()[ix]);kept=False;tried=[]
 for ix in inds:
  yy,xx=divmod(int(ix),a.W);pt=(float(a.xs[xx]),float(a.ys[yy]))
  if any(math.dist(pt,q)<.25 for q in tried):continue
  tried.append(pt);before=len(a.new)
  try:
   preset_via('GND',pt);a.route('GND',p,pt,lay,lay)
   length=sum(LineString(q['points']).length for q in a.new[before:]if q['type']=='line')
   if length>3:raise RuntimeError('detour')
   gdone.append({'pad':ref+'.'+str(pn),'via':pt,'new_length':length});kept=True;break
  except RuntimeError:a.new=a.new[:before]
  if len(tried)>=12:break
 if not kept:failed.append(ref+'.'+str(pn))
out={**plan,'routes':a.new,'completed_stage':'local power ground gain shutdown only','ground_via_connections':gdone,'failed_ground':failed,'native_applied':False};(C/'E23-power-stage-plan.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=int));print('GROUND SUMMARY',gdone,failed,flush=True)
