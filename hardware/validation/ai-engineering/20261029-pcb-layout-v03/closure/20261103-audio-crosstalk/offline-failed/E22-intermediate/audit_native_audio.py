from pathlib import Path
import json,math,sys,hashlib,collections
from shapely.geometry import Point,LineString,box,Polygon
from shapely.affinity import rotate,translate,scale
from shapely.ops import unary_union
C=Path('/tmp/pack-v03-e21-cache')
name=sys.argv[1];raw=json.loads((C/(name+'.json')).read_text())['result'];source=raw['source'];before=json.loads((C/'E22-open.json').read_text())['result']['source']
def parse(s):return [[json.loads(l) for l in row.split('||',1)]for row in s.split('|\n')if row.strip()]
rs=parse(source);old=parse(before)
def body(rs,types):return{h['id']:b for h,b in rs if h['type']in types}
selected={'I2S_BCLK','I2S_WS','MIC_DOUT','SPK_DIN','CHG_INT','AMP_EN','USB_VBUS_PRESENT','I2C_SDA'}
obs=[]
for h,b in rs:
 if h['type']=='LINE':g=LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2);ls={b['layerId']}
 elif h['type']=='VIA':g=Point(b['centerX']*.0254,b['centerY']*.0254).buffer(b['viaDiameter']*.0254/2);ls={1,2}
 else:continue
 obs.append((h['id'],b.get('netName',''),ls,g,h['type']))
usb=unary_union([g for i,n,ls,g,t in obs if n.startswith('USB_D')]);metrics={}
for n in sorted(selected):
 g=unary_union([g for i,nn,ls,g,t in obs if nn==n]);lines=[b for h,b in rs if h['type']=='LINE'and b.get('netName')==n]
 metrics[n]={'line_length_mm':round(sum(math.hypot(b['endX']-b['startX'],b['endY']-b['startY'])*.0254 for b in lines),3),'vias':sum(nn==n and t=='VIA'for i,nn,ls,gg,t in obs),'line_count':len(lines),'min_usb_projection_clearance_mm':None if g.is_empty else round(g.distance(usb),4),'usb_copper_projection_overlap_mm2':round(g.intersection(usb).area,7)}
a=body(old,{'RULE'});b=body(rs,{'RULE'});assert a==b,'NATIVE RULES CHANGED'
o={i:b for i,b in body(old,{'LINE','VIA'}).items()if b.get('netName')not in selected};new=body(rs,{'LINE','VIA'});changed=[i for i,b in o.items()if new.get(i)!=b]
result={'metrics':metrics,'native_rules_unchanged':True,'preserved_nontarget_routes_unchanged':not changed,'changed_nontarget_ids':changed,'temporary_guides':[h['id']for h,b in rs if h.get('id') in {x[0]['id'] for x in json.loads((C/'E22-stage-plan.json').read_text())['guides']}],'not_a_native_drc_or_physical_test':True}
(C/(name+'-audit.json')).write_text(json.dumps(result,indent=2,ensure_ascii=False));print(json.dumps(result,ensure_ascii=False,indent=2))
