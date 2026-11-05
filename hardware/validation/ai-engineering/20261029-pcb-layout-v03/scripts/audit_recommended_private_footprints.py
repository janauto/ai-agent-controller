"""Read reopened native geometry, preserving actual library UUIDs."""
import json,pathlib
from shapely.geometry import Polygon,box
P=pathlib.Path(__file__).resolve().parents[1]
def poly(path):
    if isinstance(path[0],list):assert len(path)==1;path=path[0]
    assert all(not isinstance(x,str) or x=='L' for x in path)
    a=[x*.0254 for x in path if isinstance(x,(int,float))]
    return Polygon(zip(a[::2],a[1::2]))
reports=[]
for ref in ['u4','u5','u6']:
    data=json.loads((P/f'snapshots/private-{ref}-recommended-reopened.json').read_text())['result']
    plan=json.loads((P/f'snapshots/{ref}-recommended-footprint-plan.json').read_text())
    records=[];header=None
    for line in data['source'].splitlines():
        if '||' not in line:continue
        h,b=line.split('||',1);h=json.loads(h);b=b.rstrip('|')
        if not b:continue
        b=json.loads(b)
        if h['type']=='DOCHEAD':header=b
        else:records.append([h,b])
    assert header['uuid']==plan['uuid']
    pads={b['num']:b for h,b in records if h['type']=='PAD'}
    assert pads.keys()==plan['pads'].keys()
    for n,b in pads.items():
        q=plan['pads'][n];assert b['layerId']==1 and b['hole'] is None
        for field,expected in [('centerX',q['x']),('centerY',q['y']),('topSolderExpansion',q['mask'])]:assert abs(b[field]*.0254-expected)<1e-5
        assert b['padAngle']==q['angle'] and b['topPasteExpansion']==q['paste']
        assert b['defaultPad']['padType']==q['type']
        for dim in ['width','height']:assert abs(b['defaultPad'][dim]*.0254-q[dim])<1e-5
    fills=[b for h,b in records if h['type']=='FILL' and b['layerId']==7]
    assert len(fills)==len(plan['paste_polygons'])
    windows=[poly(b['path']) for b in fills];assert all(x.is_valid for x in windows)
    area=sum(x.area for x in windows);assert abs(area-plan['paste_area_mm2'])<1e-5
    if ref=='u4':assert all(box(-.615,-.615,.615,.615).covers(w) for w in windows)
    if ref=='u5':
        for w in windows:assert abs((w.bounds[2]-w.bounds[0])-.25)<1e-5 and abs((w.bounds[3]-w.bounds[1])-.25)<1e-5
        body=[poly(b['path']) for h,b in records if h['type']=='POLY' and b['layerId']==48]
        assert len(body)==1 and abs(body[0].area-1.61*1.06)<1e-5
    (P/f'sources/footprint-{ref.upper()}-R1-private.json').write_text(json.dumps({'header':header,'records':records,'provenance':f'private-{ref}-recommended-reopened.json'},indent=2))
    reports.append({'ref':ref.upper(),'private_uuid':plan['uuid'],'source':plan['source'],'pads':len(pads),'explicit_paste_windows':len(fills),'explicit_paste_area_mm2':area,'automatic_pad_paste_count':sum(b['topPasteExpansion']==0 for b in pads.values()),'ep_paste_fraction':area/1.23**2 if ref=='u4' else None,'holes':0,'pass':True,'scope':'Private geometry only; not yet installed on PCB; physical reflow untested'})
(P/'reports/U4-U5-U6-private-footprint-audit.json').write_text(json.dumps(reports,indent=2));print(json.dumps(reports,indent=2))
