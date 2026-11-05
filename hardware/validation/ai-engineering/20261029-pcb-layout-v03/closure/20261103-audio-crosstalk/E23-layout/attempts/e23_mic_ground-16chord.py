import native_route_model as m,math,json
m.load('E23-H20-readback');a=m.a;cx,cy=4.71032332,68.50001286
for rad in [.65,.67,.70]:
 try:
  pts=[(cx+rad*math.cos(i*math.pi/8),cy+rad*math.sin(i*math.pi/8))for i in range(17)]
  m.validate({'type':'line','net':'GND','layers':[1],'points':pts,'width':.16});print('ring pass radius',rad);break
 except RuntimeError as e:print('ring fail',rad,str(e)[:700]);a.new=[]
else:raise RuntimeError('all ring candidates fail')
m.validate({'type':'line','net':'GND','layers':[1],'points':[a.pad('U3',2),(4.65,67.25),(4.65,67.85)],'width':.2})
m.validate({'type':'via','net':'GND','layers':[1,2],'points':[(4.65,67.25)],'diameter':.5})
m.write_plan('E23-H21-mic-ground','E23-H20-readback',{})
print('ring and U3 local ground, pending global connection')
