"""Synthetic right-hand screening. No anthropometric percentile/comfort claims.
Fixed bones; finite joint grid; ellipse collision proxy; explicit residuals.
Run with system Python (numpy). Millimetres, unmirrored right-hand topology.
"""
from pathlib import Path
import json, math
import numpy as np
P=Path(__file__).resolve().parent
D=json.loads((P/'parameters.json').read_text())
SRC=json.loads((P/'inputs/source-rings.json').read_text())
YS=np.array(SRC['ys'])
RX=np.array([max(abs(p[0]) for p in r) for r in SRC['rings']])
ZMIN=np.array([min(p[2] for p in r) for r in SRC['rings']])
ZMAX=np.array([max(p[2] for p in r) for r in SRC['rings']])
for i,y in enumerate(YS):
    if str(y) in D['shoulder_sections']:
        RX[i],ZMAX[i],rear=D['shoulder_sections'][str(y)];ZMIN[i]=-rear

def section(y):
    rx=np.interp(y,YS,RX);zlo=np.interp(y,YS,ZMIN);zhi=np.interp(y,YS,ZMAX)
    w=np.interp(y,[0,32,48,74,86,120],[0,0,1,1,0,0])
    rx=rx-WAIST[0]*w;zhi=zhi-WAIST[1]*w
    return rx,(zlo+zhi)/2,(zhi-zlo)/2

WAIST=(0,0)
CONTACTS={}

def surface(y,z):
    key='%g,%g'%(y,z)
    if key in CONTACTS:
        c=CONTACTS[key];return np.array(c['point']),np.array(c['normal'])
    rx,cz,rz=section(y);cz*=1.06;rz*=1.06;a=max(.0001,1-((z-cz)/rz)**2)
    x=rx*math.sqrt(a)*1.04
    # Outward surface normal, ignoring longitudinal derivative (screening only).
    n=np.array([x/(rx*1.04)**2,0,(z-cz)/rz**2]);n/=np.linalg.norm(n)
    return np.array([x,y,z]),n

def clearances(points,radii,tilt=None):
    rx,cz,rz=section(points[...,1]);x=points[...,0];z=points[...,2]-cz
    rho=np.sqrt((x/rx)**2+(z/rz)**2)
    # Local first-order signed distance of an elliptic cross section.
    grad=np.sqrt((x/rx**2)**2+(z/rz**2)**2)/np.maximum(rho,1e-9)
    sd=(rho-1)/np.maximum(grad,1e-4)
    if tilt is not None:
        slope=-math.tan(math.radians(tilt))
        roof=(points[...,1]-109.45+.2*points[...,2]-slope*points[...,0])/math.sqrt(1.04+slope*slope)
        sd=np.maximum(sd,roof)
    sd=np.where((points[...,1]<0)|(points[...,1]>120),100,sd)
    return sd-radii

FINGERS={
 'index':{'base':[-24,90,-26],'lengths':[31,20,15],'radius':7.2},
 'middle':{'base':[-27,71,-26],'lengths':[33,21,16],'radius':7.5},
 'ring':{'base':[-25,52,-26],'lengths':[30,19,15],'radius':7.0},
 'pinky':{'base':[-19,35,-27],'lengths':[25,16,12],'radius':5.7}}
PIVOT=np.array([20,63,-31])
q=np.array(np.meshgrid(np.arange(30,101,5),np.arange(55,111,5),np.arange(15,76,5),[-10,-5,0,5,10],indexing='ij')).reshape(4,-1).T
theta=np.cumsum(np.deg2rad(q[:,:3]),axis=1)
abd=np.deg2rad(q[:,3])
U=np.stack([-np.cos(abd),np.sin(abd),np.zeros(len(abd))],axis=1)
W=np.array([0,0,1])
directions=np.cos(theta)[...,None]*U[:,None,:]+np.sin(theta)[...,None]*W
regular=np.sum(((q[:,:3]-[85,90,45])/[45,50,45])**2,axis=1)+.12*(q[:,3]/10)**2

def handbase(base,scale,grip):
    return PIVOT+(np.array(base)-PIVOT)*scale+np.array([0,grip,2])

def cloud(name,scale,grip):
    f=FINGERS[name];base=handbase(f['base'],scale,grip)
    lengths=np.array(f['lengths'])*scale
    joints=base+np.cumsum(directions*lengths[None,:,None],axis=1)
    joints=np.concatenate([np.broadcast_to(base,(len(q),1,3)),joints],axis=1)
    samples=[];radii=[]
    for b in range(3):
        for t in [.2,.5,.8,1.]:
            samples.append(joints[:,b]*(1-t)+joints[:,b+1]*t)
            radii.append(f['radius']*scale*(1.2-.2*(b+t)/3))
    clearance=clearances(np.stack(samples,axis=1),np.array(radii)[None,:])
    penetration=np.maximum(0,-np.min(clearance,axis=1))
    return joints,penetration

def choose_finger(name,scale,grip,y,z,C=None):
    if C is None:C=cloud(name,scale,grip)
    joints,penetration=C
    contact,n=surface(y,z);target=contact+n*FINGERS[name]['radius']*scale
    residual=np.linalg.norm(joints[:,-1]-target,axis=1)
    tangency=np.abs(np.sum(directions[:,-1]*n,axis=1))
    scores=(residual/2.5)**2+4*(penetration/2)**2+1.5*tangency**2+.3*regular
    i=int(np.argmin(scores))
    return {'score':float(scores[i]),'joints':joints[i].tolist(),'angles_deg':q[i].tolist(),
            'target':target.tolist(),'contact':contact.tolist(),'normal':n.tolist(),
            'tip_error_mm':float(residual[i]),'proxy_max_penetration_mm':float(penetration[i]),
            'distal_normal_dot':float(tangency[i]),'bone_lengths_mm':(np.array(FINGERS[name]['lengths'])*scale).tolist()}

KEY_CENTERS={'L':[-8.6261102737,7.6545247387],'R':[7.6674387129,-10.3804873218]}
def thumb_pose(scale,grip,tilt,key,opposition_y,opposition_z):
    slope=-math.tan(math.radians(tilt)) # positive => true right thumb (-X) side lowered
    n=np.array([-slope,1,.2]);n/=np.linalg.norm(n)
    x,z=KEY_CENTERS[key];contact=np.array([x,109.45-.2*z+slope*x,z])+n*1.25
    target=contact+n*8*scale
    cmc=handbase([24,83,-32],scale,grip)
    # CMC rotations articulate the fixed 26.7 mm metacarpal, never stretch it.
    ay,az=np.deg2rad([opposition_y,opposition_z])
    ry=np.array([[math.cos(ay),0,math.sin(ay)],[0,1,0],[-math.sin(ay),0,math.cos(ay)]])
    rz=np.array([[math.cos(az),-math.sin(az),0],[math.sin(az),math.cos(az),0],[0,0,1]])
    mcp=cmc+rz@ry@(np.array([18,17,10])*scale)
    l1,l2=np.array([28,20])*scale;d=target-mcp
    dp=d-n*np.dot(d,n);dplen=np.linalg.norm(dp)
    k=(np.dot(d,d)+l2*l2-l1*l1)/(2*l2)
    ratio=k/dplen
    if abs(ratio)>1:
        return {'score':100+(abs(ratio)-1)*1000,'feasible_tangent_IK':False,
                'reach_excess_mm':float(max(0,np.linalg.norm(d)-l1-l2)),
                'tangent_ratio':float(ratio),'contact':contact.tolist(),'normal':n.tolist()}
    a=dp/dplen;b=np.cross(n,a);poses=[]
    for sign in [-1,1]:
        u=a*ratio+sign*b*math.sqrt(1-ratio*ratio)
        pip=target-l2*u;v=(pip-mcp)/l1
        flex=math.degrees(math.acos(np.clip(np.dot(v,u),-1,1)))
        pts=np.array([mcp*(1-t)+pip*t for t in [.2,.5,.8]]+[pip*(1-t)+target*t for t in [.2,.5,.8,1.]])
        pen=float(max(0,-np.min(clearances(pts,np.linspace(8.8,8,7)*scale,tilt))))
        # Penalise bending back across the rear/side and high IP flex. No clinical ROM claims.
        score=4*(pen/2)**2+.8*((flex-35)/50)**2+.1*((opposition_y/15)**2+(opposition_z/15)**2)+.02*((pip[0]-25)/20)**2
        poses.append({'score':float(score+(50 if flex>85 else 0)),'feasible_tangent_IK':True,'within_assumed_IP_85deg':flex<=85,'joints':[cmc.tolist(),mcp.tolist(),pip.tolist(),target.tolist()],
                      'bone_lengths_mm':[float(np.linalg.norm(mcp-cmc)),float(l1),float(l2)],
                      'IP_flex_deg':flex,'proxy_max_penetration_mm':pen,'tip_error_mm':0.,
                      'contact':contact.tolist(),'normal':n.tolist(),'tangent_ratio':float(ratio),
                      'CMC_model_rotations_yz_deg':[opposition_y,opposition_z]})
    return min(poses,key=lambda x:x['score'])

def thumb(scale,grip,tilt,key):
    return min((thumb_pose(scale,grip,tilt,key,y,z) for y in [-30,-15,0,15,30] for z in [-30,-15,0,15,30]),key=lambda a:a['score'])

def rest_finger(name,scale,grip):
    c=cloud(name,scale,grip);base=handbase(FINGERS[name]['base'],scale,grip)
    poses=[]
    for y in [base[1]-4,base[1],base[1]+4]:
        rx,cz,rz=section(y)
        for angle in np.arange(25,126,10):
            t=math.radians(angle);contact=np.array([rx*math.cos(t),y,cz+rz*math.sin(t)])
            n=np.array([math.cos(t)/rx,0,math.sin(t)/rz]);n/=np.linalg.norm(n)
            target=contact+n*FINGERS[name]['radius']*scale
            joints,pen=c;res=np.linalg.norm(joints[:,-1]-target,axis=1)
            scores=(res/2.5)**2+4*(pen/2)**2+.3*regular
            i=int(np.argmin(scores))
            poses.append({'score':float(scores[i]),'joints':joints[i].tolist(),'angles_deg':q[i].tolist(),
                'contact':contact.tolist(),'normal':n.tolist(),'tip_error_mm':float(res[i]),
                'proxy_max_penetration_mm':float(pen[i]),'bone_lengths_mm':(np.array(FINGERS[name]['lengths'])*scale).tolist()})
    return min(poses,key=lambda x:x['score'])

scales=[.92,1.,1.08];grips=[-8,-4,0,4,8,12]
vys=[69,73,77,81,85];sys=[49,53,57,61,65];zs=[0,3,6,9,10,10.5,11]
positions=[(v,s,vz,sz) for v in vys for s in sys for vz in zs for sz in zs if 17<=v-s<=25]
rows=[]
for WAIST in [(2,3)]:
    finger_cache={}
    for scale in scales:
        for grip in grips:
            for name,ys in [('middle',vys),('ring',sys)]:
                c=cloud(name,scale,grip)
                for y in ys:
                    for z in zs:
                        rx,cz,rz=section(y)
                        if z>=(cz+rz)*1.06-.03:continue # never invent a surface beyond the actual section
                        finger_cache[scale,grip,name,y,z]=choose_finger(name,scale,grip,y,z,c)
    thumbcache={(scale,grip,tilt,key):thumb(scale,grip,tilt,key) for scale in scales for grip in grips for tilt in [8,12,16,20] for key in ['L','R']}
    for tilt in [8,12,16,20]:
        for vy,sy,vz,sz in positions:
            if (.92,grips[0],'middle',vy,vz) not in finger_cache or (.92,grips[0],'ring',sy,sz) not in finger_cache:continue
            byscale=[]
            for scale in scales:
                poses=[]
                for grip in grips:
                    m=finger_cache[scale,grip,'middle',vy,vz];r=finger_cache[scale,grip,'ring',sy,sz]
                    tl=thumbcache[scale,grip,tilt,'L'];tr=thumbcache[scale,grip,tilt,'R']
                    score=m['score']+r['score']+max(tl['score'],tr['score'])+.03*(grip/4)**2
                    poses.append({'score':score,'scale':scale,'grip_y_mm':grip,'middle':m,'ring':r,'thumb_L':tl,'thumb_R':tr})
                byscale.append(min(poses,key=lambda a:a['score']))
            score=sum(x['score'] for x in byscale)/3+.25*max(x['score'] for x in byscale)+.002*(tilt/4)**2+.03*WAIST[0]**2
            rows.append({'score':score,'waist_reduction_rx_front_mm':list(WAIST),'tilt_toward_plusX_deg':tilt,'V_y_mm':vy,'S_y_mm':sy,'V_z_mm':vz,'S_z_mm':sz,'poses':byscale})
    print('evaluated waist',WAIST,flush=True)
rows.sort(key=lambda a:a['score'])
best=rows[0]
first_stage=best
WAIST=tuple(best['waist_reduction_rx_front_mm'])
if (P/'actual-cad-contacts.json').exists():
    CONTACTS=json.loads((P/'actual-cad-contacts.json').read_text())
    refined=[];tilt=best['tilt_toward_plusX_deg']
    for vy,sy,vz,sz in positions:
        if '%g,%g'%(vy,vz) not in CONTACTS or '%g,%g'%(sy,sz) not in CONTACTS:continue
        byscale=[]
        for scale in scales:
            poses=[]
            for grip in grips:
                m=choose_finger('middle',scale,grip,vy,vz)
                r=choose_finger('ring',scale,grip,sy,sz)
                tl=thumb(scale,grip,tilt,'L');tr=thumb(scale,grip,tilt,'R')
                score=m['score']+r['score']+max(tl['score'],tr['score'])+.03*(grip/4)**2
                poses.append({'score':score,'scale':scale,'grip_y_mm':grip,'middle':m,'ring':r,'thumb_L':tl,'thumb_R':tr})
            byscale.append(min(poses,key=lambda a:a['score']))
        score=sum(x['score'] for x in byscale)/3+.25*max(x['score'] for x in byscale)+.002*(tilt/4)**2+.03*WAIST[0]**2
        refined.append({'score':score,'waist_reduction_rx_front_mm':list(WAIST),'tilt_toward_plusX_deg':tilt,'V_y_mm':vy,'S_y_mm':sy,'V_z_mm':vz,'S_z_mm':sz,'poses':byscale})
    refined.sort(key=lambda a:a['score']);best=refined[0]
for p in best['poses']:
    p['index']=rest_finger('index',p['scale'],p['grip_y_mm'])
    p['pinky']=rest_finger('pinky',p['scale'],p['grip_y_mm'])
    # Hand mesh transform, retaining source palm shape/chirality.
    p['palm_transform']={'pivot':PIVOT.tolist(),'scale':p['scale'],'translation':[0,p['grip_y_mm'],2]}
baseline={'status':'R3 withdrawn by user; scores not comparable after corrected anatomical frame/reference proportions'}
report={'status':'geometric screening only; no physical ergonomic validation','units':'mm',
 'right_hand_chirality':'canonical right palm +Z, distal +Y, thumb +X; rigid +90deg rotation about Z (det=+1); wrist enters from +X, index above middle/ring/pinky',
 'assumptions':{'hand_scale_factors':scales,'not_percentiles':True,'finger_bones_mm':FINGERS,
 'thumb_bones_mm':[28,20],'finger_joint_grid_deg':{'MCP':[30,100,5],'PIP':[55,110,5],'DIP':[15,75,5],'abduction':[-10,-5,0,5,10]},
 'joint_limits_are_model_assumptions_not_medical_ROM':True,'revision':'R4 after user rejected R3 chirality and long fingers','canonical_to_grip_rotation_det':1,'compact_middle_ring_total_mm':[70,64],'collision_model':'elliptic cross-section, first-order distance; not exact tissue collision/pressure',
 'score':'tip residual + proxy penetration + distal tangency + nominal pose preference; no comfort or fatigue model',
 'thumb_model':'CMC coordinate rotations +/-30 deg Y/Z sampled; assumed IP ceiling 85 deg; fixed metacarpal and 2 fixed phalanges; tangent endpoint IK; no forced bone stretching'},
 'candidates_evaluated':len(rows),'selected':best,'withdrawn_R3':baseline,
 'stage1_ellipse_selected':first_stage,'stage2_actual_cad_contact_refinement':bool(CONTACTS),
 'ranking':[dict((k,v) for k,v in r.items() if k!='poses') for r in rows[:30]],
 'unresolved':['user hand measurements','thumb CMC mobility sensitivity','exact soft tissue/contact pressure',
               'all finger posture/contact collisions','physical reach/force/long duration trial','MD key linkage at new cap locations']}
(P/'right-hand-fit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in best.items() if k!='poses'},ensure_ascii=False),flush=True)
for pose in best['poses']:
 print(pose['scale'],pose['grip_y_mm'],[(n,round(pose[n]['score'],2),round(pose[n].get('proxy_max_penetration_mm',999),2),round(pose[n].get('tip_error_mm',999),2)) for n in ['middle','ring','thumb_L','thumb_R','index','pinky']],flush=True)
