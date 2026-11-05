import native_route_model as m
m.load('E24-WS-amp-geometry');a=m.a
lookup={h.get('id'):(h,b)for h,b in m.rows}
def xy(id):
 h,b=lookup[id];return (b['centerX']*.0254,b['centerY']*.0254)if h['type']=='VIA'else((b['startX']+b['endX'])*.0254/2,(b['startY']+b['endY'])*.0254/2)
for start,end,sl,tl in [(a.pad('R18',2),xy('d95deae9b678eb3a'),2,1),(xy('beb3ffe935444843'),xy('599b7f883599b4a4'),1,1)]:a.route('GND',start,end,sl,tl)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-WS-ground-bridges','E24-WS-amp-geometry',{})
