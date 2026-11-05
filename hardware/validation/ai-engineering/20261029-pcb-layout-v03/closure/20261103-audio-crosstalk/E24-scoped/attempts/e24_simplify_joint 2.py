import native_route_model as m,json,copy,math
C=m.C;p=json.loads((C/'E24-MIC-BCLK-joint-plan.json').read_text());m.load('E24-restored-geometry',p['remove']);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
a.new=copy.deepcopy(p['routes']);before=sum(len(q['points'])-1 for q in a.new if q['type']=='line')
for q in a.new[:]:
 if q['type']!='line':continue
 pts=q['points'];out=[pts[0]];i=0
 while i<len(pts)-1:
  j=len(pts)-1
  while j>i+1:
   dx,dy=abs(pts[j][0]-pts[i][0]),abs(pts[j][1]-pts[i][1]);cand={**q,'points':[pts[i],pts[j]]}
   if min(dx,dy)<1e-6 or abs(dx-dy)<1e-6:
    try:m.validate(cand);a.new.pop();break
    except RuntimeError:pass
   j-=1
  out.append(pts[j]);i=j
 q['points']=out
p['routes']=a.new;after=sum(len(q['points'])-1 for q in a.new if q['type']=='line');(C/'E24-MIC-BCLK-clean-plan.json').write_text(json.dumps(p,indent=2));print('segments',before,'->',after,'vias',sum(q['type']=='via'for q in a.new))
