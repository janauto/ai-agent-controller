import native_route_model as m,json
p=json.loads((m.C/'E24-WS-plane-bridges-plan.json').read_text());m.load('E24-WS-amp-geometry');a=m.a
for q in p['routes']:
 pts=q['points'];out=[pts[0]];i=0
 while i<len(pts)-1:
  for j in range(len(pts)-1,i,-1):
   try:m.validate({**q,'points':[pts[i],pts[j]]});a.new.pop();break
   except RuntimeError:continue
  out.append(pts[j]);i=j
 m.validate({**q,'points':out})
m.write_plan('E24-WS-plane-bridges-clean','E24-WS-amp-geometry',{});print(a.new)
