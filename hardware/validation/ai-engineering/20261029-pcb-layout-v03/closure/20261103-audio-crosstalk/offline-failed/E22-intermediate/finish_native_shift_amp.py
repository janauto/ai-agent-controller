exec(open('/tmp/pack-v03-e21-cache/finish_native_solderable.py').read().split("a.route('MIC_DOUT'")[0])
removed=[h['id']for h,b in rows if h['type']=='LINE'and b.get('netName')=='AMP_EN'and b['layerId']==2 and min(b['startY'],b['endY'])*.0254<68 and max(b['startY'],b['endY'])*.0254>69];assert len(removed)==1; a.obs=[o for o in a.obs if o[3]not in removed]
pts=[(3.43989,72.82006),(3.43989,71),(2.9,70.46011),(2.9,66.5),(3.43989,65.96011),(3.43989,61.78008)]
# Preserve exact original terminal coordinates in generated replacement.
b=next(b for h,b in rows if h.get('id')==removed[0]);pts[0]=(b['startX']*.0254,b['startY']*.0254);pts[-1]=(b['endX']*.0254,b['endY']*.0254)
g=a.LineString(pts).buffer(.08)
collisions=[(i,n,round(g.distance(gg),5))for n,ls,gg,i in a.obs if n!='AMP_EN' and 2 in ls and g.distance(gg)<.152]
assert not collisions,collisions
a.new=[{'type':'line','net':'AMP_EN','layers':[2],'points':pts,'width':.16}]
a.route('MIC_DOUT',a.pad('U3',6),a.pad('R3',1))
a.route('I2S_WS',a.pad('U3',1),a.pad('U1',5))
(a.C/'E22-local-completion-shift-plan.json').write_text(json.dumps({'remove':removed,'add':a.new},indent=2,default=int))
