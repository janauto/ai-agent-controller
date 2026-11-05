import json,pathlib,sys,hashlib
from shapely.geometry import Polygon,box
P=pathlib.Path.cwd()/'hardware/validation/ai-engineering/20261029-pcb-layout-v03'
def poly(a):
 if isinstance(a[0],list):
  assert len(a)==1;a=a[0]
 a=[x*.0254 for x in a if isinstance(x,(float,int))];return Polygon(zip(a[::2],a[1::2]))
d=json.loads((P/'sources/footprint-U8-R1.json').read_text());records=d['records']
assert d['header']['uuid']=='e25c6ee053043d71'
pads={p['num']:p for h,p in records if h['type']=='PAD'};assert len(pads)==11
for n,p in pads.items():
 assert p['layerId']==1 and p['hole'] is None
 if n=='11':continue
 q=p['defaultPad'];assert q['padType']=='RECT' and abs(q['width']*.0254-.6)<.0001 and abs(q['height']*.0254-.24)<.0001
 assert abs(abs(p['centerX'])*.0254-1.4)<.0001
 assert abs(p['centerY']*.0254-((1-(int(n)-1)*.5)if int(n)<=5 else(-1+(int(n)-6)*.5)))<.0001
c=poly(pads['11']['defaultPad']['path']);assert c.is_valid and abs(c.area-4.46)<.0001
f=[p for h,p in records if h['type']=='FILL' and p['layerId']==7];assert len(f)==6
print('fill fields',f[0].keys())
windows=[poly(x['path']) for x in f]
assert all(c.buffer(.0001).covers(x) for x in windows)
assert pads['11']['topPasteExpansion']==-1000
coverage=sum(x.area for x in windows)/c.area;assert .78<coverage<.80
report={'input':'sources/footprint-U8-R1.json','package':'TI DRC0010J 4218878/B','lead_pads':10,'lead_land_mm':[.6,.24],'lead_pitch_mm':.5,'lead_row_centres_mm':[-1.4,1.4],'ep_copper_area_mm2':c.area,'paste_windows':6,'paste_area_mm2':sum(x.area for x in windows),'paste_fraction':coverage,'through_holes':0,'original_ep_full_paste_suppressed':True,'pass':True,'scope':'Native library geometry only; stencil fabrication and physical soldering remain untested'}
(P/'reports/U8封装核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report)
