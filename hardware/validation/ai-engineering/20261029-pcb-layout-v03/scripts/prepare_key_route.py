"""Prepare a small two-layer key PCB route from its independently read native pads."""
import argparse,json
from pathlib import Path
P=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser();a.add_argument('--snapshot',required=True);a.add_argument('--output',required=True);args=a.parse_args();d=json.loads((P/args.snapshot).read_text())['result'];parts={v['component']['designator']:v for v in d['devices']};assert len(parts)==2
sw=next(k for k in parts if k.startswith('SW'));wire=next(k for k in parts if k.startswith('J'));pins={k:{q['padNumber']:(q['net'],q['x']*.0254,q['y']*.0254)for q in v['pads']}for k,v in parts.items()};sig=pins[sw]['1'][0];assert pins[sw]['2'][0]==sig and pins[wire]['1'][0]==sig and all(pins[sw][k][0]=='GND'for k in ['3','4'])and pins[wire]['2'][0]=='GND';assert parts[sw]['component']['layer']==1 and parts[wire]['component']['layer']==2
cy=parts[sw]['component']['y']*.0254;top=cy+2.75;bottom=cy-2.75;lines=[]
def line(net,layer,a,b):
 if a!=b:lines.append({'net':net,'layer':layer,'a':list(a),'b':list(b),'width':.25 if layer==1 else .3})
# Split each row at the via branch. Avoid ambiguous partial overlaps.
for net,nums,x,vy,wirepin in [(sig,['1','2'],4.05,top,'1'),('GND',['3','4'],4.95,bottom,'2')]:
 left,right=sorted([pins[sw][n][1:]for n in nums]);assert abs(left[1]-right[1])<.003
 junction=(x,left[1]);line(net,1,left,junction);line(net,1,junction,right);line(net,1,junction,(x,vy));_,wx,wy=pins[wire][wirepin];elbow=(wx,vy-abs(x-wx)if vy>cy else vy+abs(x-wx));line(net,2,(x,vy),elbow);line(net,2,elbow,(wx,wy))
plan={'source_snapshot':Path(args.snapshot).name,'scope':'Two-layer key PCB: both switch terminals routed; bottom manual solder pads; no via-in-pad','switch_ref':sw,'wire_ref':wire,'lines':lines,'vias':[{'net':sig,'xy':[4.05,top],'diameter':.6,'drill':.3},{'net':'GND','xy':[4.95,bottom],'diameter':.6,'drill':.3}]};(P/args.output).write_text(json.dumps(plan,indent=2)+'\n');print({'lines':len(lines),'vias':2,'key':sw})
