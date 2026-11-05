"""Build manufacturer land plans; stencil decisions are explicitly identified."""
import json, pathlib
from shapely.geometry import box
P=pathlib.Path(__file__).resolve().parents[1]
def rounded(cx,cy,w,h,r):
    shape=box(cx-w/2+r,cy-h/2+r,cx+w/2-r,cy+h/2-r).buffer(r,12)
    xy=list(shape.exterior.coords)
    path=[xy[0][0]/.0254,xy[0][1]/.0254,'L']
    for x,y in xy[1:]:path.extend([x/.0254,y/.0254])
    return path,shape.area
plans={}
for ref in ['U4','U5','U6']:
    copied=json.loads((P/f'snapshots/copy-{ref.lower()}-recommended-footprint.json').read_text())['result']
    plans[ref]={'ref':ref,'uuid':copied['uuid'],'libraryUuid':copied['libraryUuid'],'pads':{},'paste_polygons':[],'paste_area_mm2':0,'restore':'18-IMU-ground-final.epro2'}
p=plans['U4'];p.update(source='ADI 90-0031 Rev C, T1633+4; four EP paste windows are an engineering choice',expected_old_paste_fills=17,stencil_thickness_mm=.1)
for n in range(1,18):
    if n<=4:x,y,angle=(n-2.5)*.5,-1.425,0
    elif n<=8:x,y,angle=1.425,(n-6.5)*.5,90
    elif n<=12:x,y,angle=(10.5-n)*.5,1.425,0
    elif n<=16:x,y,angle=-1.425,(14.5-n)*.5,90
    else:x,y,angle=0,0,0
    p['pads'][str(n)]={'x':x,'y':y,'angle':angle,'type':'RECT','width':1.23 if n==17 else .3,'height':1.23 if n==17 else .8,'radius':0,'mask':.05,'paste':-1000 if n==17 else 0}
for x in [-.31,.31]:
    for y in [-.31,.31]:
        poly,area=rounded(x,y,.5,.5,.025);p['paste_polygons'].append(poly);p['paste_area_mm2']+=area
p['ep_paste_fraction']=p['paste_area_mm2']/(1.23**2)
p=plans['U5'];p.update(source='TI BQ25180YBGR Rev C pages 52-54, YBG0008-C01 4229296/A 12/2022',expected_old_paste_fills=0,stencil_thickness_mm=.1,body_mm=[1.61,1.06],mask_choice='0.03 mm radial expansion: 0.29 mm opening and 0.11 mm nominal mask web; fab registration still requires review')
for i,row in enumerate('ABCD'):
    for col,y in [('1',-.2),('2',.2)]:
        x=(i-1.5)*.4;p['pads'][row+col]={'x':x,'y':y,'angle':0,'type':'ELLIPSE','width':.23,'height':.23,'radius':0,'mask':.03,'paste':-1000}
        poly,area=rounded(x,y,.25,.25,.05);p['paste_polygons'].append(poly);p['paste_area_mm2']+=area
p=plans['U6'];p.update(source='TI DRV2605LDGSR page 70, DGS0010A 4221984/A 05/2015',expected_old_paste_fills=0,stencil_thickness_mm=.1)
for n in range(1,11):
    x,y=((n-3)*.5,-2.2)if n<=5 else((8-n)*.5,2.2)
    p['pads'][str(n)]={'x':x,'y':y,'angle':0,'type':'RECT','width':.3,'height':1.45,'radius':.05,'mask':.05,'paste':0}
template=(P/'scripts/edit-recommended-footprint.template.js').read_text()
for ref,p in plans.items():
    (P/f'snapshots/{ref.lower()}-recommended-footprint-plan.json').write_text(json.dumps(p,indent=2))
    (P/f'scripts/edit-private-{ref.lower()}-recommended.js').write_text('const plan='+json.dumps(p)+';\n'+template)
print({r:{'uuid':p['uuid'],'pads':len(p['pads']),'paste_windows':len(p['paste_polygons'])}for r,p in plans.items()})
