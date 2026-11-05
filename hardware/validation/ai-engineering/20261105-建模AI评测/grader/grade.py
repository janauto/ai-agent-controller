"""独立评分：FreeCAD 自带 Python 运行。
python grade.py <runs目录> <输出json>
对每个工具目录读取 STEP（无则 STL），与参考模型做对称差、装板干涉和探针检查。
"""
import sys, json, time
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part, Mesh
from pathlib import Path
V=A.Vector
G=Path(__file__).resolve().parent
RUNS=Path(sys.argv[1]); OUTF=Path(sys.argv[2])
REF={'T1_tray':'ref/T1_tray','T2_keycap':'ref/T2_keycap','T3_front':'ref/T3_front','T3_back':'ref/T3_back',
     'T4_tray':'ref_T4/T4_tray','T4_front':'ref_T4/T4_front','T4_back':'ref_T4/T4_back'}
TOL={'T1':0.005,'T2':0.02,'T3':None,'T4':0.005}
PCB_DXF=Part.read(str(G/'ref/PCB_dxf.step')); PCB_SHELL=Part.read(str(G/'ref/PCB_in_shell.step'))

def load(d, stem):
    for ext in ('.step','.stp','.STEP'):
        p=d/(stem+ext)
        if p.exists(): return Part.read(str(p)), p.name
    p=d/(stem+'.stl')
    if p.exists():
        m=Mesh.Mesh(str(p)); sh=Part.Shape(); sh.makeShapeFromMesh(m.Topology,0.05)
        try: sh=Part.makeSolid(Part.Shell(sh.Faces)) if not sh.Solids else sh
        except Exception: sh=Part.makeSolid(sh)
        return sh, p.name
    return None, None

def bb(s):
    try: b=s.optimalBoundingBox()
    except Exception: b=s.BoundBox
    return [round(v,3) for v in (b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax)]

def inside(s,pt):
    return any(so.isInside(V(*pt),1e-4,True) for so in s.Solids) if s.Solids else s.isInside(V(*pt),1e-4,True)

def grade_one(d, stem):
    r={'file':None}
    s,name=load(d,stem); r['file']=name
    if s is None: r['pass']=False; r['why']='缺文件'; return r
    ref=Part.read(str(G/(REF[stem]+'.step')))
    r.update(valid=s.isValid(), solids=len(s.Solids), volume=round(s.Volume,3), ref_volume=round(ref.Volume,3), bbox=bb(s), ref_bbox=bb(ref))
    try:
        sd=s.cut(ref).Volume+ref.cut(s).Volume; r['symdiff_frac']=round(sd/ref.Volume,5)
    except Exception as e: r['symdiff_frac']=None; r['symdiff_err']=str(e)[:200]
    pcb=PCB_DXF if stem.endswith('tray') else (PCB_SHELL if stem.startswith(('T3','T4_f','T4_b')) else None)
    if pcb is not None:
        try: r['pcb_interference_mm3']=round(s.common(pcb).Volume,4)
        except Exception as e: r['pcb_interference_mm3']=None; r['pcb_err']=str(e)[:200]
    if stem=='T1_tray':
        probes={'孔内应为空(5,14.5,-2.5)':((5,14.5,-2.5),False),'柱壁应为实(6.5,14.5,-2)':((6.5,14.5,-2),True),
                'USB口应为空(12,-1.1,-2)':((12,-1.1,-2),False),'口外墙应为实(4,-1.1,-2)':((4,-1.1,-2),True),
                '底板应为实(12,50,-5)':((12,50,-5),True),'板下应为空(12,50,-2)':((12,50,-2),False)}
        r['probes']={k:(inside(s,p)==want) for k,(p,want) in probes.items()}
    tol=TOL[stem[:2]]
    shell = stem.startswith(('T3','T4_f','T4_b'))
    if shell:
        # 放样插值各工具不同：按截面尺寸、壁厚、体积 ±8%、USB 口和分壳面判，不按对称差判
        wall = 1.6 if stem.startswith('T4') else 2.0
        SEC=[(0.01,46,40),(30,50,44),(74,30.8,25.3),(100,48,42),(115.99,40,30)]
        front = stem.endswith('front'); sec={}
        okc=True
        for y,w,dp in SEC:
            ws=s.slice(V(0,1,0),y)
            boxes=sorted([e.BoundBox for e in ws], key=lambda b:-(b.XLength))
            if not boxes: sec[str(y)]='无截面'; okc=False; continue
            o=boxes[0]; ow=o.XLength; oh=o.ZLength
            m={'outer_w':round(ow,3),'outer_halfdepth':round(oh,3)}
            good = abs(ow-w)<=0.3 and abs(oh-dp/2)<=0.3
            if y in (30,74):
                zz = 0.3 if front else -0.3
                lo, hi = 0.0, w/2 - wall/2
                if inside(s,(lo,y,zz)) or not inside(s,(hi,y,zz)): m['inner_w']=None; good=False
                else:
                    for _ in range(22):
                        mid=(lo+hi)/2
                        if inside(s,(mid,y,zz)): hi=mid
                        else: lo=mid
                    iw=2*hi; m['inner_w']=round(iw,3); good = good and abs(iw-(w-2*wall))<=0.3
            m['ok']=good; okc = okc and good; sec[str(y)]=m
        r['sections']=sec
        r['volume_frac']=round(s.Volume/ref.Volume-1,4)
        b=r['bbox']; r['split_ok']= (b[2]>=-0.02) if front else (b[5]<=0.02)
        zs = 0.5 if front else -0.5
        r['probes']={'USB口应为空':not inside(s,(0,1.0,zs)),'口外底壁应为实':inside(s,(8,1.0,zs))}
        ok = r['valid'] and r['solids']==1 and okc and abs(r['volume_frac'])<=0.08 and r['split_ok']
    else:
        ok = r['valid'] and r['solids']==1 and r.get('symdiff_frac') is not None and r['symdiff_frac']<=tol
    if 'pcb_interference_mm3' in r: ok = ok and r['pcb_interference_mm3'] is not None and r['pcb_interference_mm3']<0.05
    if 'probes' in r: ok = ok and all(r['probes'].values())
    r['tolerance']=tol; r['pass']=bool(ok); return r

res={}
for d in sorted(p for p in RUNS.iterdir() if p.is_dir()):
    t0=time.time(); g={}
    for stem in REF:
        try: g[stem]=grade_one(d,stem)
        except Exception as e: g[stem]={'pass':False,'why':'评分异常 '+str(e)[:200]}
    tasks={'T1':g['T1_tray']['pass'],'T2':g['T2_keycap']['pass'],'T3':g['T3_front']['pass'] and g['T3_back']['pass'],
           'T4':g['T4_tray']['pass'] and g['T4_front']['pass'] and g['T4_back']['pass']}
    runj=d/'run.json'
    res[d.name]={'tasks_pass':tasks,'score':sum(tasks.values()),'detail':g,
                 'run':json.loads(runj.read_text()) if runj.exists() else None,'grade_seconds':round(time.time()-t0,1)}
    print(d.name, tasks, flush=True)
OUTF.write_text(json.dumps(res,indent=1,ensure_ascii=False))
