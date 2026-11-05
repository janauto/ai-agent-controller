import sys, json, re
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as App, Import, Part
src, out = sys.argv[1], sys.argv[2]
doc = App.newDocument('probe')
Import.insert(src, doc.Name)
groups={}
for o in doc.Objects:
    if o.TypeId!='Part::Feature' or o.Shape.isNull() or not o.Shape.Solids: continue
    s=o.Shape.copy(); s.Placement=o.getGlobalPlacement()
    # find designator ancestor
    p=o; name=o.Label
    chain=[]
    q=o
    while q is not None:
        chain.append(q.Label)
        par=q.getParentGeoFeatureGroup() if hasattr(q,'getParentGeoFeatureGroup') else None
        q=par
    des=None
    for c in chain:
        m=re.match(r'^([A-Z]+\d+)~',c)
        if m: des=m.group(1); break
    if des is None: des=chain[-2] if len(chain)>1 else chain[0]
    groups.setdefault(des,[]).append(s)
rows=[]
for k,ss in groups.items():
    c=Part.makeCompound(ss); bb=c.BoundBox
    rows.append(dict(ref=k,n=len(ss),xmin=round(bb.XMin,3),xmax=round(bb.XMax,3),ymin=round(bb.YMin,3),ymax=round(bb.YMax,3),zmin=round(bb.ZMin,3),zmax=round(bb.ZMax,3)))
rows.sort(key=lambda r:r['ref'])
json.dump(rows, open(out,'w'), ensure_ascii=False, indent=1)
for r in rows: print(f"{r['ref'][:28]:28s} n{r['n']:3d} X{r['xmin']:7.2f}..{r['xmax']:6.2f} Y{r['ymin']:7.2f}..{r['ymax']:6.2f} Z{r['zmin']:6.2f}..{r['zmax']:6.2f}")
