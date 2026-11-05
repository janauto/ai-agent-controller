"""独立参考实现（评分用，不给被测代理看）。FreeCAD 自带 Python 运行：
/Applications/FreeCAD.app/Contents/Resources/bin/python ref_build.py <输出目录> [T4]
"""
import sys, json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part
from pathlib import Path
V = A.Vector
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
T4 = len(sys.argv) > 2 and sys.argv[2] == 'T4'

OUTLINE = [(2,0),(0,9.5),(0,94.5),(24,94.5),(24,9.5),(22,0)]
HOLES = [(5,14.5),(19,14.5),(12,72.5)]

def poly_face(pts, z=0):
    P=[V(x,y,z) for x,y in pts]; P.append(P[0])
    return Part.Face(Part.makePolygon(P))

def pcb(dx=0, dy=0, z0=0):
    s = poly_face([(x+dx,y+dy) for x,y in OUTLINE], z0).extrude(V(0,0,1.2))
    for x,y in HOLES:
        s = s.cut(Part.makeCylinder(1.1, 3, V(x+dx,y+dy,z0-0.9)))
    return s

def t1(clearance=0.3, wall=1.6, floor=1.6, gap=4.0):
    base = poly_face(OUTLINE, 0)
    inner = base.makeOffset2D(clearance, join=2)
    outer = base.makeOffset2D(clearance+wall, join=2)
    zb = -(gap+floor)
    def at(face, z, h):
        f=face.copy(); f.translate(V(0,0,z)); return f.extrude(V(0,0,h))
    s = at(outer, zb, 1.2-zb).cut(at(inner, -gap, 1.2+gap+1))
    for x,y in HOLES:
        s = s.fuse(Part.makeCylinder(2.2, gap, V(x,y,-gap)))
    for x,y in HOLES:
        s = s.cut(Part.makeCylinder(0.8, 5.0, V(x,y,-5.0)))
    s = s.cut(Part.makeBox(10, 10, 1.2+gap, V(7,-8,-gap)))
    return s.removeSplitter()

def t2(R=40, t=0.9, L=22, W=15, post_d=2.0, post_len=3.5, fillet=0.3):
    ax = V(0,-W, -(R-t))
    outer = Part.makeCylinder(R, 2*W, ax, V(0,1,0))
    inner = Part.makeCylinder(R-t, 2*W, ax, V(0,1,0))
    shell = outer.cut(inner).common(Part.makeBox(L, W, 10, V(-L/2,-W/2,-5)))
    shell = shell.removeSplitter()
    top = [f for f in shell.Faces if 'Cylinder' in str(f.Surface) and abs(f.Surface.Radius-R)<1e-6][0]
    shell = shell.makeFillet(fillet, top.Edges)
    s = shell.fuse(Part.makeCylinder(post_d/2, post_len+0.05, V(0,0,-post_len)))
    for sx in (1,-1):
        leg = Part.makeBox(1.0, 2.0, 2.5+0.05, V(sx*9.0-0.5, -1.0, -2.5))
        hx = sx*9.0 + (0.5 if sx>0 else -0.9)
        hook = Part.makeBox(0.4, 2.0, 0.6, V(hx, -1.0, -2.5))
        s = s.fuse(leg).fuse(hook)
    return s.removeSplitter()

SECTIONS = [(0,46,40),(30,50,44),(74,30.8,25.3),(100,48,42),(116,40,30)]
def ellipse_wire(y, w, d):
    e = Part.Ellipse(V(w/2,y,0), V(0,y,d/2), V(0,y,0))
    return Part.Wire(e.toShape())

def t3(wall=2.0, usb_w=10, usb_h=4):
    outer = Part.makeLoft([ellipse_wire(*s) for s in SECTIONS], True, False)
    ins = []
    for i,(y,w,d) in enumerate(SECTIONS):
        yy = wall if i==0 else (116-wall if i==len(SECTIONS)-1 else y)
        ins.append(ellipse_wire(yy, w-2*wall, d-2*wall))
    inner = Part.makeLoft(ins, True, False)
    s = outer.cut(inner)
    s = s.cut(Part.makeBox(usb_w, wall+2, usb_h, V(-usb_w/2, -1, -usb_h/2)))
    big = 200
    front = s.common(Part.makeBox(big, big, big, V(-big/2,-50,0))).removeSplitter()
    back  = s.common(Part.makeBox(big, big, big, V(-big/2,-50,-big))).removeSplitter()
    return front, back

def save(shape, name):
    shape.exportStep(str(OUT/name)); return shape

if __name__ == '__main__':
    info={}
    if not T4:
        save(t1(),'T1_tray.step'); save(t2(),'T2_keycap.step')
        f,b=t3(); save(f,'T3_front.step'); save(b,'T3_back.step')
    else:
        save(t1(clearance=0.5, wall=2.0),'T4_tray.step')
        f,b=t3(wall=1.6); save(f,'T4_front.step'); save(b,'T4_back.step')
    save(pcb(),'PCB_dxf.step'); save(pcb(-12,2.5,-0.6),'PCB_in_shell.step')
    for p in sorted(OUT.glob('*.step')):
        s=Part.read(str(p)); info[p.name]={'valid':s.isValid(),'solids':len(s.Solids),'volume':round(s.Volume,4),
            'bbox':[round(v,3) for v in (s.BoundBox.XMin,s.BoundBox.YMin,s.BoundBox.ZMin,s.BoundBox.XMax,s.BoundBox.YMax,s.BoundBox.ZMax)]}
    (OUT/'ref-info.json').write_text(json.dumps(info,indent=1,ensure_ascii=False))
    print(json.dumps(info,ensure_ascii=False))
