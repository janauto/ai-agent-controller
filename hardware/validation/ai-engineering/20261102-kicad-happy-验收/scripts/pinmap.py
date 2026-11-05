#!/usr/bin/env python3
"""从 IPC-356A 导出 位号-引脚-网络 表，并按器件打印。"""
import re, sys, json, collections, pathlib
f=pathlib.Path(sys.argv[1]); want=set(sys.argv[2:]) if len(sys.argv)>2 else None
comp=collections.defaultdict(dict)
for ln in f.read_text(errors="replace").splitlines():
    if ln[:3] not in ("317","327","367"): continue
    net=ln[3:20].strip(); rest=ln[20:]
    m=re.match(r"\s*([A-Za-z0-9_$.]*)\s*-\s*([A-Za-z0-9]+)",rest)
    if not m: continue
    rd=(m.group(1) or "").strip(); pin=m.group(2)
    if not rd or rd=="VIA": continue
    comp[rd][pin]=net
for rd in sorted(comp, key=lambda s:(re.sub(r"\d+","",s), int(re.sub(r"\D","",s) or 0))):
    if want and rd not in want: continue
    pins=comp[rd]
    def key(p):
        try: return (0,int(p),"")
        except ValueError: return (1,0,p)
    print(f"--- {rd} ({len(pins)} pin) ---")
    print("  "+"; ".join(f"{p}={pins[p]}" for p in sorted(pins,key=key)))
