import route_audio as a,json,collections,math
C=a.C
plan=json.loads((C/'audio-plan.json').read_text());coll=json.loads((C/'audio-collision.json').read_text());remove={v['id']for v in coll['existing']};assert not any(v['kind']!='LINE'for v in coll['existing'])
a.obs=[x for x in a.obs if not x[3].startswith('NEWPOWER')];a.new=plan.copy();existing={i for n,ls,g,i in a.obs}; groups=collections.defaultdict(list)
for h,b in a.rows:
 if h['type']!='LINE'or b.get('netName')in a.NETS:continue
 pts=[(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]
 if h['id']in remove:groups[(b['netName'],b['layerId'])].append((h,b,pts))
 elif h['id']not in existing:a.obs.append((b['netName'],{b['layerId']},a.LineString(pts).buffer(b['width']*.0254/2),h['id']))
a.obs=[x for x in a.obs if x[3]not in remove]
controlnets={net for net,layer in groups}
for h,b in a.rows:
 if b.get('netName')not in controlnets or h.get('id')in remove:continue
 if h['type']=='LINE':a.new.append({'type':'line','net':b['netName'],'layers':[b['layerId']],'points':[(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)],'width':b['width']*.0254,'existing':True})
 if h['type']=='VIA':a.new.append({'type':'via','net':b['netName'],'layers':[1,2],'points':[(b['centerX']*.0254,b['centerY']*.0254)],'diameter':b['viaDiameter']*.0254,'existing':True})

tasks=[]
for (net,layer),edges in groups.items():
 graph=collections.defaultdict(list);coords={}
 for h,b,pts in edges:
  k=[tuple(round(v,4)for v in p)for p in pts]
  for u,pt in zip(k,pts):coords[u]=pt
  graph[k[0]].append(k[1]);graph[k[1]].append(k[0])
 todo=set(graph)
 while todo:
  seed=todo.pop();seen={seed};queue=[seed]
  while queue:
   for v in graph[queue.pop()]:
    if v not in seen:seen.add(v);todo.discard(v);queue.append(v)
  end=[u for u in seen if len(graph[u])==1]
  if len(end)<2:raise RuntimeError(('odd cluster',net,layer,seen))
  pairs=[];done={end[0]};rest=set(end[1:])
  while rest:
   u,v=min(((u,v)for u in done for v in rest),key=lambda t:math.dist(*t));pairs.append((coords[u],coords[v]));done.add(v);rest.remove(v)
  for u,v in pairs:tasks.append((net,layer,u,v))
(C/'control-repair-tasks.json').write_text(json.dumps({'remove_ids':sorted(remove),'tasks':tasks},indent=2))
print('tasks',len(tasks),collections.Counter(n for n,l,u,v in tasks),flush=True)
for i,(n,l,u,v) in enumerate(sorted(tasks,key=lambda x:math.dist(x[2],x[3]))):
 print('task',i,n,l,u,v,flush=True)
 a.route(n,u,v,l,l)
(C/'combined-plan.json').write_text(json.dumps([x for x in a.new if not x.get("existing")],indent=2,default=int))
