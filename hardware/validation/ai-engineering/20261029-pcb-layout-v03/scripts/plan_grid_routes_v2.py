"""Offline two-layer A* proposals. Never writes EDA; native DRC remains mandatory.

Uses actual cached footprint geometry and the established spacing/keepout parser.
Existing copper is retained. Pours are excluded because they must be rebuilt.
Outputs only proposals; exact continuous-geometry precheck is a separate command.
"""
import argparse
import heapq
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from scipy.ndimage import binary_erosion, distance_transform_edt

P = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument('--snapshot', required=True)
ap.add_argument('--seed-plan', required=True)
ap.add_argument('--nets', nargs='+', required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--grid', type=float, default=.1)
ap.add_argument('--width', type=float, default=.16)
args = ap.parse_args()
seed = json.loads((P / args.seed_plan).read_text())
assert not seed.get('lines') and not seed.get('vias'), 'Seed must contain only optional component moves'

# Load the same trusted footprint/rule parser used by the independent route check.
# Stop before its proposed-route comparison/output section; no native API is involved.
parser = (P / 'scripts/audit_u8_power_plan.py').read_text()
argv_saved = sys.argv
sys.argv = ['geometry-model', '--snapshot', args.snapshot, '--plan', args.seed_plan]
context = {'__name__': 'routing_geometry_model', '__file__': str(P / 'scripts/audit_u8_power_plan.py')}
exec(compile(parser.split('proposed=[', 1)[0], str(P / 'scripts/audit_u8_power_plan.py'), 'exec'), context)
sys.argv = argv_saved
obstacles = context['obstacles']
rules, outline = context['rules'], context['g'].OUTLINE
regions = context['regions']
for item in context['fresh_skqg_keepouts'](context['D']):
    regions.append({'id': item['ref']+'.mechanical.'+str(item['side']),
                    'shape': Polygon(item['polygon_mm']), 'layers': {item['layer']},
                    'prohibit': ['TRACK', 'VIA']})

step = args.grid
xmin, ymin, xmax, ymax = outline.bounds
xs = np.arange(math.floor(xmin / step), math.ceil(xmax / step)+1) * step
ys = np.arange(math.floor(ymin / step), math.ceil(ymax / step)+1) * step
XX, YY = np.meshgrid(xs, ys)
H, W = XX.shape
cells = H * W
def flat(layer, y, x): return layer*cells + y*W+x
def decode(index):
    layer, v = divmod(index, cells)
    y, x = divmod(v, W)
    return layer, y, x
def point(index):
    _, y, x = decode(index)
    return [round(float(xs[x]), 6), round(float(ys[y]), 6)]
def union(shapes): return unary_union(shapes) if shapes else Polygon()
def covered(shape): return shapely.intersects_xy(shape, XX, YY)

new_lines, new_vias, events = [], [], []
start_time = time.time()

def groups(net):
    own = [o for o in obstacles if o[1] == net]
    parents = list(range(len(own)))
    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    for i, a in enumerate(own):
        for j in range(i):
            b = own[j]
            if a[2] & b[2] and a[3].distance(b[3]) < 1e-5:
                parents[root(i)] = root(j)
    result = {}
    for i, o in enumerate(own): result.setdefault(root(i), []).append(o)
    return list(result.values())

def make_masks(net, width):
    blocked, allowed = [], []
    for layer in (1, 2):
        shapes = [o[3].buffer(rules.get('line', o[4])+width/2+.003)
                  for o in obstacles if layer in o[2] and o[1] != net]
        shapes += [r['shape'].buffer(width/2+.003) for r in regions
                   if layer in r['layers'] and 'TRACK' in r['prohibit']]
        geom = union(shapes)
        shapely.prepare(geom)
        blocked.append(geom)
        allowed.append(covered(outline.buffer(-rules.get('line', 'edge')-width/2-.003)) & ~covered(geom))
    via_bad = [o[3].buffer(rules.get('via', o[4])+.3+.003)
               for o in obstacles if o[1] != net]
    # Hole clearance remains independent of net, including holes created earlier.
    via_bad += [o[3].buffer(.303) for o in obstacles if o[4]=='via']
    # No new via in any pad, including pads of this same net.
    via_bad += [o[3].buffer(.3+.003) for o in obstacles if o[4] in ('pad', 'th_pad')]
    via_bad += [r['shape'].buffer(.3+.003) for r in regions if 'VIA' in r['prohibit']]
    via_ok = covered(outline.buffer(-rules.get('via', 'edge')-.3-.003)) & ~covered(union(via_bad))
    masks = np.array(allowed)
    interior = np.array([binary_erosion(a, structure=np.ones((3, 3))) for a in allowed])
    return blocked, masks, interior, via_ok

def group_mask(group):
    return np.array([covered(union([o[3] for o in group if l in o[2]]).buffer(-.04)) for l in (1,2)])

def route(net, group_a, group_b, width):
    blocked, allowed, interior, via_ok = make_masks(net, width)
    source = group_mask(group_a) & allowed
    goal = group_mask(group_b) & allowed
    starts = np.flatnonzero(source.reshape(-1))
    if not len(starts) or not goal.any(): return None, 'no legal pad escape on this grid'
    heuristic = distance_transform_edt(~goal.any(axis=0))
    gscore = np.full(2*cells, np.inf)
    parent = np.full(2*cells, -1, dtype=np.int64)
    queue = []
    for n in starts:
        l,y,x = decode(int(n)); gscore[n] = 0
        heapq.heappush(queue, (float(heuristic[y,x]), 0., int(n)))
    directions = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
    expanded = 0
    while queue:
        _, cost, current = heapq.heappop(queue)
        if cost > gscore[current]+1e-8: continue
        l,y,x = decode(current)
        if goal[l,y,x]:
            path = [current]
            while parent[path[-1]] >= 0: path.append(int(parent[path[-1]]))
            return path[::-1], {'expanded': expanded, 'cost_grid_units': cost}
        expanded += 1
        if expanded > 800000: return None, 'search expansion limit'
        for dx,dy in directions:
            nx,ny = x+dx,y+dy
            if not(0<=nx<W and 0<=ny<H) or not allowed[l,ny,nx]: continue
            if not(interior[l,y,x] and interior[l,ny,nx]):
                edge = LineString([(xs[x],ys[y]),(xs[nx],ys[ny])])
                if blocked[l].intersects(edge): continue
            nxt = flat(l,ny,nx); nc = cost + (math.sqrt(2) if dx and dy else 1)
            if nc+1e-8 < gscore[nxt]:
                gscore[nxt]=nc;parent[nxt]=current
                heapq.heappush(queue,(nc+float(heuristic[ny,nx]),nc,nxt))
        if via_ok[y,x] and allowed[1-l,y,x]:
            nxt=flat(1-l,y,x);nc=cost+18
            if nc+1e-8 < gscore[nxt]:
                gscore[nxt]=nc;parent[nxt]=current
                heapq.heappush(queue,(nc+float(heuristic[y,x]),nc,nxt))
    return None, 'no path'

def add_path(net, path, width):
    # Compress collinear grid steps without altering the searched centerline.
    legs=[];segment_start=path[0];previous=path[0];direction=None
    for current in path[1:]:
        l,y,x=decode(previous); ll,yy,xx=decode(current)
        if l!=ll:
            if segment_start!=previous: legs.append((segment_start,previous))
            xy=point(current);new_vias.append({'net':net,'xy':xy,'diameter':.6,'drill':.3})
            obstacles.append(('planned.via.'+str(len(new_vias)),net,{1,2},Point(*xy).buffer(.3,32),'via'))
            segment_start=current;direction=None
        else:
            nd=(xx-x,yy-y)
            if direction is not None and nd!=direction:
                legs.append((segment_start,previous));segment_start=previous
            direction=nd
        previous=current
    if segment_start!=previous: legs.append((segment_start,previous))
    for a,b in legs:
        layer=decode(a)[0]+1;aa,bb=point(a),point(b)
        new_lines.append({'net':net,'layer':layer,'width':width,'a':aa,'b':bb})
        obstacles.append(('planned.line.'+str(len(new_lines)),net,{layer},LineString([aa,bb]).buffer(width/2,32),'line'))

for net in args.nets:
    if net not in context['D']['nets']: raise ValueError('Unknown net '+net)
    width=args.width
    for iteration in range(50):
        components=groups(net)
        if len(components)<=1:
            print(net,'connected in proposal',flush=True);break
        pairs=sorted((min(a[3].distance(b[3]) for a in ga for b in gb),i,j)
                     for i,ga in enumerate(components) for j,gb in enumerate(components[:i]))
        success=False
        for _,i,j in pairs[:8]:
            path,info=route(net,components[i],components[j],width)
            if path:
                add_path(net,path,width);events.append({'net':net,'iteration':iteration,'groups_before':len(components),'search':info})
                print(net,'joined groups',len(components),'steps',len(path),flush=True);success=True;break
        if not success:
            events.append({'net':net,'unresolved_groups':len(components),'reason':info})
            print(net,'UNRESOLVED',len(components),info,flush=True);break
    output=dict(seed,source_snapshot=Path(args.snapshot).name,grid_mm=step,lines=new_lines,vias=new_vias,
                scope='OFFLINE PROPOSAL: exact geometry audit and native DRC required',events=events,
                elapsed_seconds=time.time()-start_time)
    (P/args.out).write_text(json.dumps(output,indent=2))
print('Proposal saved',args.out,'lines',len(new_lines),'vias',len(new_vias),flush=True)
