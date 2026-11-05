import sys; sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
sys.path.insert(0, sys.argv[1])
import FreeCAD, Part
import build as B
p=dict(B.T3)
f,b=B.build_t3(p)
pcb=B.pcb_solid(p['pcb_dx'],p['pcb_dy'],p['pcb_bottom_z'])
for s,n in ((f,'front'),(b,'back')):
    c=s.common(pcb)
    for so in c.Solids: print(n, so.Volume, so.BoundBox)
for s,n in ((f,'front'),(b,'back')):
    d=pcb.distToShape(s)
    print(n,'min dist',d[0], d[1][:2])
    c=s.common(pcb)
    print(n,'common isValid',c.isValid(),'faces',len(c.Faces),[ (fa.Surface.__class__.__name__, round(fa.Area,6)) for fa in c.Faces][:10])
# 另一种判定：主板减壳体后体积变化
for s,n in ((f,'front'),(b,'back')):
    print(n,'pcb.cut 体积差', pcb.Volume - pcb.cut(s).Volume)
