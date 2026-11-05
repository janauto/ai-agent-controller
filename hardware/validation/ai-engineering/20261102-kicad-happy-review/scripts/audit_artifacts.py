"""Independently inspect unchanged Gerbers, custom paste and drill subsets."""
import collections, hashlib, json, sys
from pathlib import Path
from audit_native import ROOT, PREVIOUS, documents
sys.path.insert(0,str(PREVIOUS/'scripts'))
from parse_native_excellon import read_drills
from finish_silkscreen_cam import geometry, GerberFile
import check_geometry as g

F=PREVIOUS/'manufacturing/20261101-main-r7-r8-candidate/cam-gerber'
docs=documents(ROOT/'evidence/current-main.epro2')
rows=docs[('PCB','fee77b071a08564b')]
attrs=collections.defaultdict(dict)
for h,b in rows:
    if h['type']=='ATTR':attrs[b['parentId']][b['key']]=b.get('value')
components={attrs[h['id']]['Designator']:(h['id'],b)for h,b in rows if h['type']=='COMPONENT'}
paste={side:geometry(GerberFile.open(F/name))for side,name in [(1,'Gerber_TopPasteMaskLayer.GTP'),(2,'Gerber_BottomPasteMaskLayer.GBP')]}
checks=[]
for ref in ['R15','R16','R17','R18','R19','R20','U4','U8']:
    i,c=components[ref];fp=attrs[i]['Footprint']
    transform={'x':c['x'],'y':c['y'],'rotation':c['angle'],'layer':c['layerId']}
    for h,b in docs[('FOOTPRINT',fp)]:
        if h['type']!='FILL' or b.get('layerId')!=7:continue
        path=b['path']; assert len(path)==1
        expected=g.transform(g.pathshape(path[0]),transform)
        ratio=expected.intersection(paste[c['layerId']]).area/expected.area
        checks.append({'ref':ref,'primitive':h['id'],'coverage':ratio,'pass':ratio>.999})
drills={n:read_drills(F/n)for n in ['Drill_NPTH_Through.DRL','Drill_PTH_Through.DRL','Drill_PTH_Through_Via.DRL']}
sig=lambda x:json.dumps(x,sort_keys=True)
via={sig(x)for x in drills['Drill_PTH_Through_Via.DRL']}
pth={sig(x)for x in drills['Drill_PTH_Through.DRL']}
assert via<=pth
unique={sig(x)for values in drills.values()for x in values}
outline=geometry(GerberFile.open(F/'Gerber_BoardOutlineLayer.GKO'))
out={'scope':'Custom paste polygons and explicit Excellon features; not full assembly qualification',
     'files_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in F.iterdir()if p.is_file()},
     'paste_checks':checks,'paste_pass':all(x['pass']for x in checks),
     'drill_feature_counts':{k:len(v)for k,v in drills.items()},
     'auxiliary_vias_already_in_primary_pth':len(via),'unique_drill_features':len(unique),
     'unique_drill_kinds':dict(collections.Counter(json.loads(x)['kind']for x in unique)),
     'outline_gerber_bounds_mm':list(outline.bounds),
     'upstream_false_positive_notes':['GR-004 flash-only paste ratio omits polygon regions and includes copper vias/PTH.',
        'Upstream total_holes=350 includes 170 duplicate auxiliary vias. Actual distinct features: 176 round + 4 slots.',
        'Upstream board_dimensions is empty and Edge.Cuts extents are zero: do not accept its aligned=true as contour verification.']}
(ROOT/'analysis/artifact-audit.json').write_text(json.dumps(out,indent=2))
print(json.dumps({k:v for k,v in out.items()if k not in ['files_sha256','paste_checks']},indent=2))
assert out['paste_pass']
