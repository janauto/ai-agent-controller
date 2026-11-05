#!/usr/bin/env python3
"""Independent mm-space geometry audit using the saved native footprint library.

This is a placement audit, not a replacement for the EDA DRC or physical tests.
"""
import argparse,itertools,json,math,pathlib
from shapely.geometry import Polygon,Point,box,LineString
from shapely.affinity import rotate,translate,scale
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUTLINE=Polygon([(2,0),(22,0),(24,9.5),(24,94.5),(0,94.5),(0,9.5)])
_footprint_cache={}
def load_footprint(component):
    ref=component['designator'];uuid=component['footprint']['uuid']
    if uuid in _footprint_cache:return _footprint_cache[uuid]
    revised={'e25c6ee053043d71':'footprint-U8-R1.json','1b8e367c1bf5a038':'footprint-SKQG-ABE-R1.json','00f8e6ff3db5d4dc':'footprint-SKQG-AFE-R1.json'}
    revised.update({'1ffe26dbb9a179e5':'footprint-U4-R1.json','dcaef99926b915ab':'footprint-U5-R1.json','6d4f95e9ff991ae3':'footprint-U6-R1.json'})
    revised.update({'8a56f9ba59db6df1':'footprint-U6-R2.json','585aaa85e41104e5':'footprint-U8-R2.json'})
    name=revised.get(uuid,'footprint-'+ref+'.json')
    generic=ROOT/'sources'/('footprint-cache-'+uuid+'.json')
    data=json.loads((generic if generic.exists() else ROOT/'sources'/name).read_text())
    assert data['header']['uuid']==uuid, (ref,'Footprint cache version mismatch')
    _footprint_cache[uuid]=data
    return data
def pathshape(path):
    if path[0]=='CIRCLE':return Point(path[1]*.0254,path[2]*.0254).buffer(path[3]*.0254,32)
    if any(isinstance(v,str) and v!='L' for v in path):raise ValueError('Unsupported curved path')
    a=[v*.0254 for v in path if isinstance(v,(int,float))]
    pts=list(zip(a[::2],a[1::2]));return Polygon(pts)
def transform(shape,c):
    if c['layer']==2:shape=scale(shape,xfact=1,yfact=-1,origin=(0,0))
    shape=rotate(shape,c['rotation'],origin=(0,0))
    return translate(shape,c['x']*.0254,c['y']*.0254)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('snapshot',type=pathlib.Path);ap.add_argument('report',type=pathlib.Path);ap.add_argument('--key-width',type=float,default=9);ap.add_argument('--main-only',action='store_true',help='Audit only parts physically assigned to main; separate key-board reports remain required');a=ap.parse_args()
    d=json.loads(a.snapshot.read_text())['result'];bodies=[];pads=[];unsupported=[]
    for dev in d['devices']:
        c=dev['component'];ref=c['designator']
        if ref in ['SW1','SW2','SW3','SW4']:continue
        f=load_footprint(c)
        nets={p['padNumber']:p['net'] for p in c['pads']}
        for h,p in f['records']:
            if p.get('layerId')==48 and h['type']=='POLY':
                try:bodies.append((ref,c['layer'],transform(pathshape(p['path']),c)))
                except Exception as e:unsupported.append([ref,h['id'],str(e)])
            if h['type']!='PAD':continue
            pp=p['defaultPad'];kind=pp['padType'];w=pp.get('width',0)*.0254;v=pp.get('height',0)*.0254
            try:
                if kind=='POLYGON':shape=pathshape(pp['path'])
                else:
                    if kind=='RECT':shape=box(-w/2,-v/2,w/2,v/2)
                    elif kind=='ELLIPSE':shape=scale(Point(0,0).buffer(1,32),w/2,v/2,origin=(0,0))
                    elif kind=='OVAL':
                        r=min(w,v)/2
                        shape=LineString([(-max(w-v,0)/2,-max(v-w,0)/2),(max(w-v,0)/2,max(v-w,0)/2)]).buffer(r,32)
                    else:raise ValueError('Unsupported pad '+kind)
                    shape=rotate(shape,p.get('padAngle',0),origin=(0,0))
                    shape=translate(shape,p['centerX']*.0254,p['centerY']*.0254)
                pads.append((ref,p['num'],nets.get(p['num'],''),12 if p['layerId']==12 else c['layer'],transform(shape,c)))
            except Exception as e:unsupported.append([ref,h['id'],str(e)])
    report={'input':str(a.snapshot),'units':'mm','unsupported':unsupported,'body_overlap':[],'copper_clearance':[],'pad_outside_main':[],'edge_clearance':[],'mount_keepout':[],'key_board_fit':[]}
    for (r1,l1,g1),(r2,l2,g2) in itertools.combinations(bodies,2):
        if r1!=r2 and l1==l2 and g1.intersection(g2).area>1e-5:report['body_overlap'].append({'a':r1,'b':r2,'area_mm2':round(g1.intersection(g2).area,5)})
    for pa,pb in itertools.combinations(pads,2):
        ra,na,neta,la,ga=pa;rb,nb,netb,lb,gb=pb
        if (neta and neta==netb) or not(la==lb or 12 in (la,lb)):continue
        dist=ga.distance(gb)
        if dist<.152-1e-5:report['copper_clearance'].append({'a':ra+'.'+na,'b':rb+'.'+nb,'nets':[neta,netb],'distance_mm':round(dist,5)})
    for ref,pnum,net,l,g in pads:
        if not OUTLINE.covers(g):report['pad_outside_main'].append({'ref':ref,'pad':pnum,'outside_mm2':round(g.difference(OUTLINE).area,6)})
        dist=g.distance(OUTLINE.boundary)
        if dist<.3-1e-5:report['edge_clearance'].append({'ref':ref,'pad':pnum,'distance_mm':round(dist,6),'required_mm':.3})
    holes=[('H1',5,14.5),('H2',19,14.5),('H3',12,72.5)]
    for name,x,y in holes:
        keep=Point(x,y).buffer(2.5,64)
        for ref,layer,g in bodies:
            if keep.intersection(g).area>1e-6:report['mount_keepout'].append({'hole':name,'ref':ref,'kind':'body','area_mm2':round(keep.intersection(g).area,5)})
        for ref,pnum,net,l,g in pads:
            if keep.intersection(g).area>1e-6:report['mount_keepout'].append({'hole':name,'ref':ref+'.'+pnum,'kind':'copper','area_mm2':round(keep.intersection(g).area,5)})
    for ref,w,h in [('SW1',a.key_width,6.8),('SW2',a.key_width,6.8),('SW3',a.key_width,6.8),('SW4',9,9)]:
        key_components=[dev['component'] for dev in d['devices'] if dev['component']['designator']==ref]
        if not key_components and a.main_only:
            report.setdefault('external_key_boards_requiring_separate_acceptance',[]).append(ref)
            continue
        assert len(key_components)==1, 'Missing or duplicated key board component '+ref
        f=load_footprint(key_components[0])
        xs=[];ys=[]
        for hd,p in f['records']:
            if hd['type']!='PAD':continue
            pad=p['defaultPad'];pw=pad['width']*.0254;ph=pad['height']*.0254;t=math.radians(p.get('padAngle',0));dx=(abs(pw*math.cos(t))+abs(ph*math.sin(t)))/2;dy=(abs(pw*math.sin(t))+abs(ph*math.cos(t)))/2;x=p['centerX']*.0254;y=p['centerY']*.0254
            xs.extend([x-dx,x+dx]);ys.extend([y-dy,y+dy])
        report['key_board_fit'].append({'ref':ref,'board_mm':[w,h],'copper_bbox_mm':[min(xs),min(ys),max(xs),max(ys)],'fits_without_edge_clearance': min(xs)>=-w/2 and max(xs)<=w/2 and min(ys)>=-h/2 and max(ys)<=h/2})
    report['pass']=not any(report[k] for k in ['unsupported','body_overlap','copper_clearance','pad_outside_main','edge_clearance','mount_keepout']) and all(x['fits_without_edge_clearance'] for x in report['key_board_fit'])
    a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items() if k not in ['input']},ensure_ascii=False))
if __name__=='__main__':main()
