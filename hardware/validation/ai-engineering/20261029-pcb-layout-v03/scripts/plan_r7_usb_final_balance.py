"""Offline native-length balancing, preserving pair corridor and component poses."""
import json,math
from pathlib import Path
from audit_copper_connectivity import native_records
P=Path(__file__).resolve().parents[1];source='main-r7-20261101-controls-usb-reopened.json'
d=json.loads((P/'snapshots'/source).read_text())['result'];rs={h.get('id'):(h,b)for h,b in native_records(d)}
length={n:sum(math.hypot(b['endX']-b['startX'],b['endY']-b['startY'])*.0254 for h,b in rs.values()if h['type']=='LINE'and b['netName']==n)for n in ('USB_D_PLUS','USB_D_MINUS','USB_D_PLUS_MCU','USB_D_MINUS_MCU')}
delta=(length['USB_D_MINUS']-length['USB_D_PLUS'])/2
ids=['4220dac4d95812d5','d31e585b382c0278','c94502cb0312855f','6d2e3be86484a4c7'];lines=[]
for i,oid in enumerate(ids):
 b=rs[oid][1];a=[b['startX']*.0254,b['startY']*.0254];z=[b['endX']*.0254,b['endY']*.0254]
 if i!=0:a[1]+=delta
 if i!=3:z[1]+=delta
 lines.append(dict(net=b['netName'],layer=b['layerId'],width=b['width']*.0254,a=a,b=z))
ids+=['eaaa4f0daa4e74a0','a02b568170706eff','a28e56476e6c02e5','5c3d462a80bf7545']
# The previous clock obstruction has been rerouted; move the positive via to
# balance the two MCU-side trace sums, with native coordinates as the reference.
x0=rs['eaaa4f0daa4e74a0'][1]['centerX']*.0254;y=rs['eaaa4f0daa4e74a0'][1]['centerY']*.0254
x=x0+(length['USB_D_MINUS_MCU']-length['USB_D_PLUS_MCU'])/math.sqrt(2)
b=rs['a02b568170706eff'][1];lines.append(dict(net='USB_D_PLUS_MCU',layer=1,width=.2,a=[b['startX']*.0254,b['startY']*.0254],b=[x,y]))
b=rs['a28e56476e6c02e5'][1];a=[b['startX']*.0254,b['startY']*.0254];corner=[x,a[1]+x-a[0]];assert corner[1]<y
lines += [dict(net='USB_D_PLUS_MCU',layer=2,width=.2,a=a,b=corner),dict(net='USB_D_PLUS_MCU',layer=2,width=.2,a=corner,b=[x,y])]
plan=dict(source_snapshot=source,lines=lines,vias=[dict(net='USB_D_PLUS_MCU',xy=[x,y],diameter=.6,drill=.3)],remove_primitive_ids=ids,scope='USB native copper-length balance proposal; exact spacing, rebuilt pour and DRC required',measurement_before=length,main_half_extension_mm=delta)
(P/'snapshots/main-r7-20261101-usb-final-balance.json').write_text(json.dumps(plan,indent=2));print(length,'new MCU via',x,y,'main extension',delta)
