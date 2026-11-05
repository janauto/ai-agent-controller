import sys; sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
sys.path.insert(0, sys.argv[1])
import FreeCAD, Part
import build as B
p=dict(B.T3)
pcb=B.pcb_solid(p['pcb_dx'],p['pcb_dy'],p['pcb_bottom_z'])
import math
for w in (2.0,1.6):
  for deg in (5,4,3,2):
    p['wall']=w
    B.loft=lambda secs,deg=deg: Part.makeLoft([B.ellipse_wire(*s) for s in secs], True, False, False, deg)
    f,b=B.build_t3(p)
    # 内腔在 Y=64.6 处的半宽（Z=0 截线）
    print('wall',w,'deg',deg,'vol diff', pcb.Volume-pcb.cut(f).Volume, pcb.Volume-pcb.cut(b).Volume, 'front valid',f.isValid(),len(f.Solids),len(b.Solids))
