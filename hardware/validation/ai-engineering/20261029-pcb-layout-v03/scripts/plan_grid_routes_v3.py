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
import struct
import subprocess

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
ap.add_argument('--include-ground-pours', action='store_true', help='For GND-only planning, include each saved pour island as a connectivity target; native rebuild remains required')
args = ap.parse_args()
seed = json.loads((P / args.seed_plan).read_text())
assert all(x['net'] in args.nets or isinstance(x['net'],str) for x in seed.get('lines',[]))

# Load the same trusted footprint/rule parser used by the independent route check.
# Stop before its proposed-route comparison/output section; no native API is involved.
parser = (P / 'scripts/audit_u8_power_plan.py').read_text()
argv_saved = sys.argv
sys.argv = ['geometry-model', '--snapshot', args.snapshot, '--plan', args.seed_plan]
context = {'__name__': 'routing_geometry_model', '__file__': str(P / 'scripts/audit_u8_power_plan.py')}
exec(compile(parser.split('proposed=[', 1)[0], str(P / 'scripts/audit_u8_power_plan.py'), 'exec'), context)
sys.argv = argv_saved
obstacles = context['obstacles']
if args.include_ground_pours:
    assert args.nets == ['GND'], 'Saved-pour targets are restricted to GND-only proposals'
    from audit_copper_connectivity import build_nodes, robust_contact
    ground_nodes, _ = build_nodes(context['D'])
    for name, layers, shape_, kind in ground_nodes['GND']:
        if kind == 'pour': obstacles.append((name,'GND',layers,shape_,kind))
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
def covered(shape):
    shapely.prepare(shape)
    return shapely.intersects_xy(shape, XX, YY)

new_lines, new_vias, events = list(seed.get('lines',[])), list(seed.get('vias',[])), list(seed.get('events',[]))
for i,v in enumerate(new_lines):
    obstacles.append(('seed.line.'+str(i),v['net'],{v['layer']},LineString([v['a'],v['b']]).buffer(v['width']/2,32),'line'))
for i,v in enumerate(new_vias):
    obstacles.append(('seed.via.'+str(i),v['net'],{1,2},Point(*v['xy']).buffer(v['diameter']/2,32),'via'))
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
            if a[2] & b[2] and a[3].distance(b[3]) < 1e-5 and (not args.include_ground_pours or robust_contact(a[3],b[3])):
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
    via_bad += [r['shape'].buffer(.3+.003) for r in regions if any(k in r['prohibit'] for k in ('VIA','TRACK'))]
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
    directions = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
    edges=np.zeros((2,H,W),dtype=np.uint16)
    for l in (0,1):
        for d,(dx,dy) in enumerate(directions):
            x0,x1=max(0,-dx),min(W,W-dx);y0,y1=max(0,-dy),min(H,H-dy)
            ok=allowed[l,y0:y1,x0:x1] & allowed[l,y0+dy:y1+dy,x0+dx:x1+dx]
            by,bx=np.nonzero(ok & ~(interior[l,y0:y1,x0:x1] & interior[l,y0+dy:y1+dy,x0+dx:x1+dx]))
            if len(bx):
                coords=np.stack([np.stack([xs[bx+x0],ys[by+y0]],axis=-1),np.stack([xs[bx+x0+dx],ys[by+y0+dy]],axis=-1)],axis=1)
                ok[by,bx] &= ~shapely.intersects(blocked[l],shapely.linestrings(coords))
            edges[l,y0:y1,x0:x1] |= ok.astype(np.uint16) << d
    payload=struct.pack('<II',W,H)+source.astype(np.uint8).tobytes()+goal.astype(np.uint8).tobytes()+(via_ok & allowed[0] & allowed[1]).astype(np.uint8).tobytes()+edges.astype('<u2').tobytes()+heuristic.astype('<f8').tobytes()
    raw=subprocess.run(['/tmp/pack-v03-grid-astar'],input=payload,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
    count,expanded,cost=struct.unpack('<IId',raw[:16])
    assert len(raw)==16+4*count
    if not count:return None,{'reason':'no path or expansion limit','expanded':expanded}
    path=np.frombuffer(raw[16:],dtype='<u4').tolist()
    assert source.reshape(-1)[path[0]] and goal.reshape(-1)[path[-1]]
    return path,{'expanded':expanded,'cost_grid_units':cost,'solver':'grid_astar.cpp; exact continuous edge masks'}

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
