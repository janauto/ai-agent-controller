#!/usr/bin/env python3
"""复核 README「板外墨量 0」：把丝印/阻焊/锡膏坐标点对板框多边形做点在多边形判定。"""
import re, sys, json, pathlib

OUTLINE = [(2.0,0.0),(0.0,9.5),(0.0,94.5),(24.0,94.5),(24.0,9.5),(22.0,0.0)]

def inside(x,y,poly):
    n=len(poly); ins=False
    for i in range(n):
        x1,y1=poly[i]; x2,y2=poly[(i+1)%n]
        if ((y1>y)!=(y2>y)):
            xt=(x2-x1)*(y-y1)/(y2-y1)+x1
            if x<xt: ins=not ins
    return ins

def dist_to_edge(x,y,poly):
    best=1e9; n=len(poly)
    for i in range(n):
        x1,y1=poly[i]; x2,y2=poly[(i+1)%n]
        dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
        t=0 if L2==0 else max(0,min(1,((x-x1)*dx+(y-y1)*dy)/L2))
        px,py=x1+t*dx,y1+t*dy
        best=min(best,((x-px)**2+(y-py)**2)**0.5)
    return best

def pts(path):
    txt=path.read_text(errors="replace")
    scale=10**int(re.search(r"%FSLAX(\d)(\d)",txt).group(2))
    cx=cy=0; out=[]
    for line in txt.splitlines():
        m=re.search(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0?([123])\*",line.strip())
        if not m: continue
        if m.group(1) is not None: cx=int(m.group(1))/scale
        if m.group(2) is not None: cy=int(m.group(2))/scale
        out.append((cx,cy,m.group(3)))
    return out

d=pathlib.Path(sys.argv[1]); res={}
for p in sorted(d.iterdir()):
    if p.suffix.upper() not in (".GTO",".GBO",".GTS",".GBS",".GTP",".GBP"): continue
    P=pts(p); out=[(x,y) for x,y,_ in P if not inside(x,y,OUTLINE)]
    # 板内但离边 <0.3mm 的点（嘉立创建议铜/墨离边 >=0.3mm）
    near=[(x,y,round(dist_to_edge(x,y,OUTLINE),4)) for x,y,_ in P if inside(x,y,OUTLINE) and dist_to_edge(x,y,OUTLINE)<0.3]
    res[p.name]={"points":len(P),"outside_count":len(out),
                 "outside_samples":[[round(a,4),round(b,4)] for a,b in out[:8]],
                 "inside_near_edge_lt_0_3mm":len(near),
                 "near_samples":near[:8],
                 "min_edge_distance_mm":round(min((dist_to_edge(x,y,OUTLINE) for x,y,_ in P if inside(x,y,OUTLINE)),default=-1),4)}
print(json.dumps(res,ensure_ascii=False,indent=1))
