"""Make an explicit uniform cross-section candidate and run the validated atlc.

This does not edit the PCB or certify its stackup, transitions, or impedance.
"""
import argparse,hashlib,json,math,pathlib,re,subprocess,time,tempfile
import numpy as np
from PIL import Image

P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--name',required=True)
ap.add_argument('--pitch',type=float,default=.01)
ap.add_argument('--width',type=float,default=.3)
ap.add_argument('--gap',type=float,default=.16)
ap.add_argument('--side-gap',type=float,default=.16)
ap.add_argument('--right-guard',type=float,default=.2)
ap.add_argument('--core',type=float,default=1.10)
ap.add_argument('--er',type=float,default=4.6)
ap.add_argument('--margin',type=float,default=2)
ap.add_argument('--without-back-ground',action='store_true')
a=ap.parse_args()
assert re.fullmatch(r'[a-zA-Z0-9_-]+',a.name)
out=P/'calculations/usb-impedance'/a.name;out.mkdir(parents=True,exist_ok=False)
left=(.3,.9);positive=(left[1]+a.side_gap,left[1]+a.side_gap+a.width)
negative=(positive[1]+a.gap,positive[1]+a.gap+a.width)
right=(negative[1]+a.side_gap,negative[1]+a.side_gap+a.right_guard)
t=.035;mask_base=.03048;mask_top=.01524
xmin=-a.margin;xmax=right[1]+a.margin;ymin=-a.core-t-a.margin;ymax=a.margin
nx=math.ceil((xmax-xmin)/a.pitch);ny=math.ceil((ymax-ymin)/a.pitch)
x=xmin+(np.arange(nx)+.5)*a.pitch;y=ymax-(np.arange(ny)+.5)*a.pitch
X,Y=np.meshgrid(x,y);img=np.full((ny,nx,3),255,dtype=np.uint8)
img[(X>=0)&(Y>=-a.core)&(Y<0)]=[119]*3
img[(X>=0)&(Y>=0)&(Y<mask_base)]=[136]*3
for bounds in [left,positive,negative,right]:
    img[(X>=bounds[0])&(X<bounds[1])&(Y>=0)&(Y<t+mask_top)]=[136]*3
rects=[('ground_left',left,0,t,[0,255,0]),('positive',positive,0,t,[255,0,0]),('negative',negative,0,t,[0,0,255]),('ground_right',right,0,t,[0,255,0]),('ground_back',(0,xmax),-a.core-t,-a.core,[0,255,0])]
if a.without_back_ground:rects=[r for r in rects if r[0]!='ground_back']
represented={}
for name,bounds,low,high,color in rects:
    selection=(X>=bounds[0])&(X<bounds[1])&(Y>=low)&(Y<high)
    assert selection.any();img[selection]=color
    yy,xx=np.where(selection);represented[name]={'width_mm':(xx.max()-xx.min()+1)*a.pitch,'height_mm':(yy.max()-yy.min()+1)*a.pitch}
img[0,:,:]=img[-1,:,:]=img[:,0,:]=img[:,-1,:]=[0,255,0]
bmp=out/'cross-section.bmp';Image.fromarray(img).save(bmp)
archived_exe=P/'tools/atlc-4.6.1/atlc'
exe_bytes=archived_exe.read_bytes();exe_hash=hashlib.sha256(exe_bytes).hexdigest()
runtime=pathlib.Path(tempfile.gettempdir())/'pack-v03-atlc-runtime'/exe_hash
runtime.mkdir(parents=True,exist_ok=True);exe=runtime/'atlc'
if not exe.exists():exe.write_bytes(exe_bytes);exe.chmod(0o755)
assert hashlib.sha256(exe.read_bytes()).hexdigest()==exe_hash
metadata={'assumptions':vars(a),'units':'mm','left_guard_x':left,'signal_x':[positive,negative],'right_guard_x':right,'copper_thickness':t,'mask_above_substrate':mask_base,'mask_above_copper':mask_top,'mask_er':3.8,'pixel_size':a.pitch,'rasterized_conductors':represented,'boundary':'Far enclosing grounded boundary; convergence must be checked by enlarging domain and refining pixels','status':'UNIFORM SECTION CANDIDATE ONLY; PCB routes, transitions, actual laminate and fabrication tolerance not verified','source_note':'FR4 and mask values are engineering assumptions guided by JLC published multilayer data, not confirmation of this two-layer stack','executable_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'input_sha256':hashlib.sha256(bmp.read_bytes()).hexdigest()}
(out/'input.json').write_text(json.dumps(metadata,indent=2))
cmd=[str(exe),'-s','-S','-c','.0001','-d',f'777777={a.er}','-d','888888=3.8',str(bmp)]
start=time.time();r=subprocess.run(cmd,capture_output=True,text=True,timeout=600)
(out/'atlc-output.txt').write_text(r.stdout+r.stderr)
matches=re.findall(r'Zdiff=\s*([0-9.]+)',r.stdout)
result={'returncode':r.returncode,'seconds':time.time()-start,'Zdiff_values_ohm':[float(v)for v in matches],'manufacturing_accepted':False}
(out/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result));print((r.stdout+r.stderr)[-2200:])
if r.returncode:raise SystemExit(r.returncode)
