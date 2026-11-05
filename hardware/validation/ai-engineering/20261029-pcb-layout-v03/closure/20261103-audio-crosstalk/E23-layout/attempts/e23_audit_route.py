from pathlib import Path
import sys,json
C=Path('/tmp/pack-v03-e21-cache');s=(C/'e23_route_bottom.py').read_text();exec(s[:s.index('# Freeze short')])
from shapely.strtree import STRtree
plan=json.loads((C/sys.argv[1]).read_text());fixed=[(n,ls,g,id,False)for n,ls,g,id in obs];nn=[]
for i,q in enumerate(plan['routes']):
 g=LineString(q['points']).buffer(q['width']/2)if q['type']=='line'else Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
 nn.append((q['net'],set(q['layers']),g,f'new{i}',True))
objs=fixed+nn;tree=STRtree([o[2]for o in objs]);bad=[];near=[]
for i,(n,ls,g,id,new)in enumerate(objs):
 if not new:continue
 for j in tree.query(g.buffer(.152)):
  n2,ll,gg,id2,new2=objs[j]
  if n!=n2 and ls&ll and (not new2 or j<i)and g.distance(gg)<.15199:bad.append([id,id2,n,n2,round(g.distance(gg),6)])
for i,q in enumerate(plan['routes']):
 if q['type']!='via':continue
 g=Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
 for n,ls,gg,id in pads:
  if g.distance(gg)<.0999:near.append([i,q['net'],id,g.distance(gg)])
usb=unary_union([g for n,ls,g,id in obs if n.startswith('USB_D')]);audio={'I2S_BCLK','I2S_WS','MIC_DOUT','SPK_DIN'};ud=min(g.distance(usb)for n,ls,g,id,new in nn if n in audio)
out={'scope':'all proposed LINE/VIA versus retained LINE/VIA and actual pad geometry; no pour/NPTH/mask/native parity substitute','clearance_conflicts':bad,'via_pad_handwork_gap_conflicts':near,'audio_usb_projection_min_mm':ud,'native_applied':False}
(C/(sys.argv[1].replace('-plan.json','-audit.json'))).write_text(json.dumps(out,ensure_ascii=False,indent=2));print('conflicts',len(bad),'via_pad',len(near),'USBmin',ud)
