"""Bounded audit of the pre-power-route diagnostic export; never a release check."""
import hashlib,json,pathlib,re,zipfile
from shapely.geometry import Polygon,Point,box
P=pathlib.Path(__file__).resolve().parents[1]
archive=P/'reports/u8-fabrication-probe/WIP-NOT-FOR-FAB.zip'
z=zipfile.ZipFile(archive)
text=z.read('Gerber_TopPasteMaskLayer.GTP').decode()
assert '%MOMM*%' in text and '%FSLAX45Y45*%' in text
target=box(11.17,58.79,12.83,62.20)
regions=[]
for raw in re.findall(r'G36\*(.*?)G37\*',text,re.S):
    assert not re.search(r'(?:^|\*)G0[23](?:\*|X|Y)',raw)
    points=[(int(x)/1e5,int(y)/1e5) for x,y in re.findall(r'X(-?\d+)Y(-?\d+)D0[12]',raw)]
    shape=Polygon(points)
    assert shape.is_valid
    if shape.intersects(target):
        assert target.covers(shape)
        regions.append(shape)
flashes=[(int(x)/1e5,int(y)/1e5) for x,y in re.findall(r'X(-?\d+)Y(-?\d+)D03',text)]
assert len(regions)==6 and not any(target.covers(Point(p)) for p in flashes)
area=sum(p.area for p in regions)
assert abs(area-3.5069936632)<1e-4
drills=[]
for name in ['Drill_PTH_Through.DRL','Drill_NPTH_Through.DRL']:
    data=z.read(name).decode();assert 'METRIC,LZ,0000.00000' in data
    sizes={n:float(d) for n,d in re.findall(r'^T(\d+)C([\d.]+)$',data,re.M)}
    tool=None
    for line in data.splitlines():
        m=re.fullmatch(r'T(\d+)',line)
        if m:tool=m[1]
        for x,y in re.findall(r'X(-?\d+(?:\.\d+)?)Y(-?\d+(?:\.\d+)?)',line):
            assert tool in sizes
            drills.append({'file':name,'xy_mm':[float(x),float(y)],'diameter_mm':sizes[tool]})
land_bbox=box(10.29,58.79,13.71,62.20)
near=[d for d in drills if Point(d['xy_mm']).buffer(d['diameter_mm']/2).intersects(land_bbox)]
assert not near
mic=[d for d in drills if d['file']=='Drill_NPTH_Through.DRL' and abs(d['xy_mm'][0]-4.71032)<1e-5 and abs(d['xy_mm'][1]-68.50001)<1e-5]
assert len(mic)==1 and mic[0]['diameter_mm']==.4
counts={n:int(re.search(r'Copper Areas: (\d+)',z.read(n).decode())[1]) for n in ['Gerber_TopLayer.GTL','Gerber_BottomLayer.GBL']}
report={'input':str(archive.relative_to(P)),'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
 'scope':'Diagnostic export before U8 power routing; not released for fabrication',
 'U8_paste_window_count':len(regions),'U8_paste_area_mm2':area,'U8_paste_bounds_mm':[p.bounds for p in regions],
 'U8_through_holes_in_land_bbox':near,'microphone_existing_NPTH':mic[0],
 'copper_area_header_by_layer':counts,'limited_checks_passed':True,'manufacturing_release':False}
(P/'reports/U8制造文件探针核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
