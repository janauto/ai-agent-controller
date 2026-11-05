import sys, time, json
sys.path.insert(0, sys.argv[1])
from md_common import *
t0=time.time()
outer=body_solid(0); inner=body_solid(WALL)
print('outer',stats(outer),'inner',stats(inner), time.time()-t0)
shell=outer.cut(inner); print('shell',stats(shell))
tool,face=parting_tool(); print('tool',tool.isValid(),tool.Volume)
white=shell.common(tool); grey=shell.cut(tool)
print('white',stats(white)); print('grey',stats(grey), time.time()-t0)
for y in [0,30,50,68,90,105,114]:
    print(y,[tuple(round(v,2) for v in p[:2]) for p in silhouette_points(y)])
