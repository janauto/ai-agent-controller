"""Inspect saved POURED geometry, including arcs and thermal spokes, in mm."""
import argparse,json,math,pathlib
from shapely.geometry import Polygon,LineString,Point,GeometryCollection
from shapely.ops import unary_union
P=pathlib.Path(__file__).resolve().parents[1]
SCALE=.254  # POURED uses internal 10-mil units; validated against the board bounds below.
CLOSURE_TOLERANCE_MM=1e-10  # Numerical closure only; not a copper clearance tolerance.
def points(a):
    assert isinstance(a[0],(int,float)) and isinstance(a[1],(int,float))
    out=[(a[0]*SCALE,a[1]*SCALE)];i=2
    while i<len(a):
        if a[i]=='L':i+=1;continue
        if a[i]=='ARC':
            theta=math.radians(a[i+1]);end=(a[i+2]*SCALE,a[i+3]*SCALE);start=out[-1]
            dx,dy=end[0]-start[0],end[1]-start[1]
            assert abs(math.sin(theta/2))>1e-10
            cx=(start[0]+end[0])/2-dy/(2*math.tan(theta/2))
            cy=(start[1]+end[1])/2+dx/(2*math.tan(theta/2))
            radius=math.hypot(start[0]-cx,start[1]-cy);initial=math.atan2(start[1]-cy,start[0]-cx)
            n=max(2,math.ceil(abs(math.degrees(theta))/.5))
            out.extend((cx+radius*math.cos(initial+theta*j/n),cy+radius*math.sin(initial+theta*j/n)) for j in range(1,n))
            out.append(end);i+=4
        else:
            assert isinstance(a[i],(int,float)) and isinstance(a[i+1],(int,float)),a[i:i+4]
            out.append((a[i]*SCALE,a[i+1]*SCALE));i+=2
    return out
def geometry(f):
    value=GeometryCollection()
    for a in f['path']:
        coords=points(a)
        if f['fill']:
            # Native closed arcs can end ~1e-15 mm from their starting point.
            # Remove only that numerical closing sliver. Real crossings still
            # fail is_valid; do not buffer(0) or repair arbitrary geometry.
            if len(coords)>2 and math.dist(coords[0],coords[-1])<=CLOSURE_TOLERANCE_MM:
                coords[-1]=coords[0]
            shape=Polygon(coords)
            assert shape.is_valid,'Invalid sampled pour ring'
            value=value.symmetric_difference(shape)
        else:value=value.union(LineString(coords).buffer(f['strokeWidth']*SCALE/2,32))
    return value
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--snapshot',default='snapshots/u8-power-ground-reopened-readback.json');ap.add_argument('--output',default='reports/bottom-pour-contact-audit.json');args=ap.parse_args()
    data=json.loads((P/args.snapshot).read_text())['result']
    records=[(json.loads(l.split('||',1)[0]),json.loads(l.split('||',1)[1].rstrip('|'))) for l in data['source'].splitlines() if '||' in l]
    fills=[b['pourFill'] for h,b in records if h['type']=='POURED'];assert len(fills)==1
    copper=unary_union([geometry(f) for f in fills[0]])
    xmin,ymin,xmax,ymax=copper.bounds
    assert .2<xmin<.4 and .2<ymin<.4 and 23.6<xmax<23.8 and 94.1<ymax<94.3,copper.bounds
    parts=list(copper.geoms) if hasattr(copper,'geoms') else [copper]
    conductors=[('pour.'+str(i),{2},part) for i,part in enumerate(parts)]
    main_index=max(range(len(parts)),key=lambda i:parts[i].area)
    targets=[]
    for h,b in records:
        if h['type']=='VIA' and b['netName']=='GND':
            xy=(b['centerX']*.0254,b['centerY']*.0254)
            disk=Point(xy).buffer(b['viaDiameter']*.0254/2,32)
            conductors.append((h['id'],{1,2},disk))
            targets.append({'id':h['id'],'xy_mm':xy,'copper_gap_mm':copper.distance(disk),'contact_area_mm2':copper.intersection(disk).area})
        if h['type']=='LINE' and b['netName']=='GND':
            conductors.append((h['id'],{b['layerId']},LineString([(b['startX']*.0254,b['startY']*.0254),(b['endX']*.0254,b['endY']*.0254)]).buffer(b['width']*.0254/2,32)))
    for dv in data['devices']:
        for pad in dv['pads']:
            if pad['net']=='GND' and pad['layer']==2 and pad['pad'][0]=='RECT':
                from shapely.geometry import box
                from shapely.affinity import rotate,translate
                w,h=pad['pad'][1]*.0254,pad['pad'][2]*.0254
                shape=translate(rotate(box(-w/2,-h/2,w/2,h/2),pad['rotation'],origin=(0,0)),pad['x']*.0254,pad['y']*.0254)
                conductors.append((dv['component']['designator']+'.'+pad['padNumber'],{2},shape))
                targets.append({'id':dv['component']['designator']+'.'+pad['padNumber'],'xy_mm':[pad['x']*.0254,pad['y']*.0254],'copper_gap_mm':copper.distance(shape),'contact_area_mm2':copper.intersection(shape).area})
    parents=list(range(len(conductors)))
    def root(i):
        while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
        return i
    for i,(_,layers,shape) in enumerate(conductors):
        for j,(_,other_layers,other) in enumerate(conductors[:i]):
            if layers&other_layers and shape.distance(other)<.0001:parents[root(i)]=root(j)
    connected={name:root(i)==root(main_index) for i,(name,_,_) in enumerate(conductors)}
    for t in targets:t['connected_to_main_ground_in_geometry']=connected[t['id']]
    critical={name:connected[name] for name in ['U2.1','U2.6','U2.7','f6ef2c19cbcde932']}
    report={'snapshot':args.snapshot,'units':'mm','scope':'Sampled bottom pour plus native GND tracks/vias and rectangular bottom GND pads; not full-board electrical or impedance validation','area_mm2':copper.area,'bounds_mm':copper.bounds,'bottom_copper_components':len(parts),'targets':targets,'IMU_critical_ground':critical,'IMU_critical_ground_connected':all(critical.values())}
    (P/args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='targets'},ensure_ascii=False))
