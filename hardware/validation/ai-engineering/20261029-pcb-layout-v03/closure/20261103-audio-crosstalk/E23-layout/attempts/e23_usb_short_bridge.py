import native_route_model as m
m.load('E23-H21-readback')
for q in [
 {'type':'line','net':'USB_VBUS_SENSE','layers':[1],'points':[(9.9,69.2),(10.2,69.5),(10.2,70.25)],'width':.16},
 {'type':'line','net':'USB_VBUS_SENSE','layers':[2],'points':[(9.9,69.2),(9.8,69.3),(9.8,69.85),(10.2,70.25)],'width':.16},
 {'type':'via','net':'USB_VBUS_SENSE','layers':[1,2],'points':[(10.2,70.25)],'diameter':.5}]:m.validate(q)
m.write_plan('E23-H22-USB-short','E23-H21-readback',{});print('short manual USB sense bridge: 1via, about2.6mm trace')
