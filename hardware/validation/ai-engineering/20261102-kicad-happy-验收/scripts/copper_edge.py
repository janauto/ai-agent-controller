#!/usr/bin/env python3
"""铜层离板边核查：对板框多边形(含底部两处倒角)做点在多边形与最近边距离，
并区分「区域(G36)顶点=真实铜边」与「描线(D01/D02)中心线=需再减半线宽」。"""
import re, sys, pathlib, collections
OUT = [(2.0,0.0),(0.0,9.5),(0.0,94.5),(24.0,94.5),(24.0,9.5),(22.0,0.0)]
def inside(x,y,poly):
    n=len(poly); ins=False
    for i in range(n):
        x1,y1=poly[i]; x2,y2=poly[(i+1)%n]
        if (y1>y)!=(y2>y):
            if x<(x2-x1)*(y-y1)/(y2-y1)+x1: ins=not ins
    return ins
def dedge(x,y,poly):
    best=1e9; n=len(poly)
    for i in range(n):
        x1,y1=poly[i]; x2,y2=poly[(i+1)%n]
        dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
        t=0 if L2==0 else max(0,min(1,((x-x1)*dx+(y-y1)*dy)/L2))
        best=min(best,((x-(x1+t*dx))**2+(y-(y1+t*dy))**2)**0.5)
    return best
for f in ("Gerber_TopLayer.GTL","Gerber_BottomLayer.GBL"):
    p=pathlib.Path(sys.argv[1])/f
    txt=p.read_text(errors="replace"); sc=10**5
    ap={}
    for m in re.finditer(r"%ADD(\d+)([A-Za-z_][\w.]*),?([^*]*)\*%",txt):
        v=[]
        for q in m.group(3).split("X"):
            try: v.append(float(q))
            except ValueError: pass
        ap[m.group(1)]=(m.group(2),v)
    cur=None;cx=cy=0;in_rg=False
    best_rg=(1e9,None); best_dr=(1e9,None,None); outside=[]
    for ln in txt.splitlines():
        ln=ln.strip()
        if ln.startswith("G36"): in_rg=True; continue
        if ln.startswith("G37"): in_rg=False; continue
        s=re.match(r"^(?:G54)?D(\d{2,})\*$",ln)
        if s and int(s.group(1))>=10: cur=s.group(1); continue
        m=re.search(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0?([123])\*",ln)
        if not m: continue
        if m.group(1) is not None: cx=int(m.group(1))/sc
        if m.group(2) is not None: cy=int(m.group(2))/sc
        if not inside(cx,cy,OUT): outside.append((round(cx,4),round(cy,4),"region" if in_rg else "draw"))
        dd=dedge(cx,cy,OUT)
        if in_rg:
            if dd<best_rg[0]: best_rg=(dd,(round(cx,4),round(cy,4)))
        else:
            w=0
            if cur in ap:
                t,v=ap[cur]
                if v: w=v[0] if t=="C" else min(v[0],v[1]) if len(v)>1 else v[0]
            if dd<best_dr[0]: best_dr=(dd,(round(cx,4),round(cy,4)),w)
    print(f"=== {f} ===")
    print(f"  区域(G36)顶点最近板边距离 = {best_rg[0]:.4f} mm  @ {best_rg[1]}   （区域顶点即真实铜边）")
    print(f"  描线中心线最近板边距离 = {best_dr[0]:.4f} mm  @ {best_dr[1]}  当时孔径宽 {best_dr[2]} mm"
          f"  → 铜边约 {best_dr[0]-(best_dr[2] or 0)/2:.4f} mm")
    print(f"  落在板框外的坐标点数 = {len(outside)}  样例 {outside[:5]}")
