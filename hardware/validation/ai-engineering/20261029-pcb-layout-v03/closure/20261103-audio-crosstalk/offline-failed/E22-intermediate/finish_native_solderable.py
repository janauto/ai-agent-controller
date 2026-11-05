import route_audio as a,json
r=json.loads((a.C/'E22-routing-progress.json').read_text())['result'];rows=[list(map(json.loads,l.split('||',1)))for l in r['source'].split('|\n')if l.strip()]
a.obs=[o for o in a.obs if '.'in o[3]]
for h,b in rows:
 if h['type']=='LINE':a.obs.append((b['netName'],{b['layerId']},a.LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2),h['id']))
 if h['type']=='VIA':a.obs.append((b['netName'],{1,2},a.Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2),h['id']))
a.new=[]
original_masks=a.masks
def solder_masks(net):
 block,vm=original_masks(net)
 g=a.unary_union([g.buffer(.25+.10)for n,ls,g,i in a.obs if '.'in i]);a.prepare(g)
 vm |= a.contains_xy(g,a.X,a.Y)
 return block,vm
a.masks=solder_masks
a.route('MIC_DOUT',a.pad('U3',6),a.pad('R3',1))
a.route('I2S_WS',a.pad('U3',1),a.pad('U1',5))
(a.C/'E22-local-completion-solderable-plan.json').write_text(json.dumps(a.new,indent=2,default=int))
